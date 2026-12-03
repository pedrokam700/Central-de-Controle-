"""Read and verify each native 3028 grid at the requested line and period."""
from collections import Counter
from datetime import datetime
import json
from zoneinfo import ZoneInfo

from operational_calendar import DEFAULT_TIMEZONE


class Transient3028Error(ValueError):
    """A scoped read can be attempted once more without changing its filters."""


def running_3028_identity(agent_module, entry_files):
    """Record the 3028 code executing at boot, separately from the package label."""
    import hashlib
    import os
    from pathlib import Path
    import re
    import sys
    import uuid
    from datetime import timezone
    from types import CodeType
    import ames_3028_live as source

    root = Path(agent_module.BASE_DIR).parent
    functions = (collect_3028_period, agent_module.ingest_3028_live, source._ames_window)
    code_hashes = {}
    manifest_sha = None
    try:
        manifest = json.loads((root / "CANDIDATE_MANIFEST.json").read_bytes())
        package = json.loads((root / "PACKAGE_IDENTITY.json").read_bytes())
        if not isinstance(manifest, dict) or not isinstance(package, dict) or not isinstance(manifest.get("files"), dict):
            raise ValueError("missing package identity")
        declared = manifest.get("sha")
        if not isinstance(declared, str) or not re.fullmatch(r"[a-f0-9]{40}", declared) or package.get("sha") != declared:
            raise ValueError("package identity mismatch")
        for path in map(Path, entry_files):
            resolved = path.resolve()
            if hashlib.sha256(resolved.read_bytes()).hexdigest() != manifest["files"].get(resolved.relative_to(root).as_posix()):
                raise ValueError("entrypoint hash mismatch")
        for function in functions:
            code = function.__code__
            path = Path(code.co_filename).resolve()
            raw = path.read_bytes()
            compiled = compile(raw, code.co_filename, "exec", dont_inherit=True, optimize=sys.flags.optimize)
            if not any(isinstance(item, CodeType) and item == code for item in compiled.co_consts):
                raise ValueError("running code differs from source")
            digest = hashlib.sha256(raw).hexdigest()
            code_hashes[path.name] = digest
            if digest != manifest["files"].get(path.relative_to(root).as_posix()):
                raise ValueError("collector source hash mismatch")
        manifest_sha = declared
    except (OSError, ValueError, TypeError, KeyError, SyntaxError):
        pass
    return {"pid": os.getpid(), "instance_id": uuid.uuid4().hex,
            "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "build_sha": manifest_sha, "verified_source_hashes": code_hashes if manifest_sha else {},
            "loaded_query_sha256": hashlib.sha256(QUERY_LINE_JS.encode()).hexdigest()}


def preserve_3028_comment(record):
    """Recover explicit 3028 raw-field aliases without inventing comments.

    The frozen MES collector already emits repairComment. Some ExtJS pages
    expose the same field using spaced/underscored or different casing.
    Do not substitute comments from a repair, another PCBA or another source.
    """
    if not isinstance(record, dict) or record.get('repair_comment'):
        return record
    raw = record.get('raw')
    if not isinstance(raw, dict):
        return record
    for key, value in raw.items():
        token = ''.join(c for c in str(key).casefold() if c.isalnum())
        if token == 'repaircomment' and value is not None and str(value).strip():
            return {**record, 'repair_comment': str(value).strip()}
    return record


def _work_page(browser, host):
    """Choose one same-host 3028 tab and keep it throughout the batch."""
    from urllib.parse import urlsplit
    target = urlsplit(host if "://" in host else "//" + host)
    pages = []
    for context in browser.contexts:
        for page in context.pages:
            url = urlsplit(page.url)
            if (url.scheme in ("http", "https") and url.hostname == target.hostname
                    and (target.port is None or url.port == target.port)
                    and "asymes" in url.path.split("/")):
                pages.append(page)
    if not pages:
        raise RuntimeError("Nenhuma sessão A-MES aberta no Chrome dedicado para o posto configurado.")

    def foreground(page):
        try:
            return page.evaluate("document.visibilityState === 'visible'")
        except Exception:
            return False

    views = [p for p in pages if "vwfpyinquireview" in urlsplit(p.url).fragment.lower()]
    candidates = views or pages
    page = next((p for p in candidates if foreground(p)), candidates[0])
    if not views:
        page.goto(page.url.split("#", 1)[0] + "#UAWIP.form.VwFpyInquireView",
                  wait_until="domcontentloaded", timeout=20000)
    return page


_STORE_COMPONENTS = r"""
const ids={summary:'grdListByConds',classification:'grdListByConds2',grouped:'grdSum',detail:'grdListDetail'};
const all=window.Ext?.ComponentManager?.all;
const registered=all?.items || all?.getArray?.() || [];
const items=registered.length?registered:(window.Ext?.ComponentQuery?.query('*') || []);
function component(id){
  const matches=items.filter(c=>c?.itemId===id&&!c.destroyed);
  if(matches.length===1)return matches[0];
  const visible=matches.filter(c=>c.isVisible?.(true));
  return visible.length===1?visible[0]:null;
}
const proxyOf=s=>s.getProxy?.() || s.proxy;
const storeOf=c=>c?.getStore?.() || c?.store;
"""

_READY = "() => {" + _STORE_COMPONENTS + r"""
  const stores=Object.values(ids).map(id=>storeOf(component(id)));
  return new Set(stores).size===stores.length && stores.every(s=>s && !s.isLoading?.());
}
"""

_CURRENT_LINE = "() => {" + _STORE_COMPONENTS + r"""
  const fields=['cdvLineIdNew','cdvLineId'].map(component).filter(Boolean);
  const values=new Set(fields.map(f=>String(f.getRawValue?.() || f.getValue?.() || '').trim()).filter(Boolean));
  return values.size===1?[...values][0]:'';
}
"""

# Use the same blank prodModel parameter as the previous independent read.
# ExtJS's native proxies keep their own endpoint, reader and pagination.
QUERY_LINE_JS = "async cfg => {" + _STORE_COMPONENTS + r"""
  const components=Object.fromEntries(Object.entries(ids).map(([name,id])=>[name,component(id)]));
  const stores=Object.fromEntries(Object.entries(components).map(([name,c])=>[name,storeOf(c)]));
  const entries=Object.entries(stores);
  if(entries.some(([,s])=>!s || !proxyOf(s) || s.isLoading?.()) ||
     new Set(Object.values(stores)).size!==entries.length)
    throw Error('3028: grades ausentes, ambíguas ou ocupadas');

  const base={area:'TA',productionType:'LC',...cfg,procstep:'1'};
  const linePeriod={...cfg,prodModel:'',procstep:1,orderId:'',workShift:'ALL'};
  const filters={summary:base,classification:base,grouped:linePeriod,detail:linePeriod};
  const saved=entries.map(([,s])=>[s,{...(proxyOf(s).extraParams||{})},s.currentPage||1]);
  const scopeKeys=['lineId','dateFrom','dateTo','startTimeZone','endTimeZone'];
  const scopeToken=p=>JSON.stringify(scopeKeys.map(k=>String(p[k]?.trim?.() ?? p[k] ?? '')));
  const restorable=saved.every(([,p])=>
    /^TAN1010[123]$/.test(String(p.lineId))&&
    ['dateFrom','dateTo'].every(k=>/^\d{8}$/.test(String(p[k])))&&
    ['startTimeZone','endTimeZone'].every(k=>p[k]!==''&&p[k]!=null&&/^(?:[01]?\d|2[0-3])$/.test(String(p[k])))&&
    scopeToken(p)===scopeToken(saved[0][1]));
  const timers={requests:0,restore_requests:0,forward_ms:0,recheck_ms:0,restore_ms:0};
  const setParams=(s,p)=>{
    const proxy=proxyOf(s);
    if(proxy.setExtraParams)proxy.setExtraParams({...p});else proxy.extraParams={...p};
  };

  function readPage(s,page,params,label){
    setParams(s,params);
    timers.requests++;
    if(label==='restauração')timers.restore_requests++;
    return new Promise((resolve,reject)=>{
      const fail=reason=>reject(Error('3028: '+label+' página '+page+' · '+reason));
      const timeout=setTimeout(()=>fail('tempo esgotado'),20000);
      try{
        s.loadPage(page,{params:{...params},callback(rows,op,success){
          clearTimeout(timeout);
          try{
            if(!success || !Array.isArray(rows))return fail('resposta indisponível');
            const actualPage=Number(op?.getPage?.() ?? op?.page ?? s.currentPage);
            if(actualPage!==page || Number(s.currentPage)!==page)return fail('página divergente');
            const request=op?.getRequest?.() || op?.request;
            const requestParams=request?.getParams?.() || request?.params;
            const operationParams=op?.getParams?.() || op?.params;
            // A later store mutation cannot serve as evidence for this response.
            // Check the actual request when Ext exposes it and reject contradictions
            // in the operation as well. Older Ext exposes only its paging args.
            const proxy=proxyOf(s);
            const applied=proxy.extraParams||{};
            const pageKey=proxy.pageParam ?? 'page';
            if(pageKey && [requestParams,operationParams].some(p=>p&&Object.hasOwn(p,pageKey)&&Number(p[pageKey])!==page))
              return fail('página divergente na requisição');
            const same=(key,a,b)=>/TimeZone$/.test(key)&&a!==''&&a!=null?Number(a)===Number(b):String(a)===String(b);
            if(Object.entries(params).some(([k,v])=>!same(k,applied[k],v)||
              [requestParams,operationParams].some(p=>p&&Object.hasOwn(p,k)&&!same(k,p[k],v))))
              return fail('escopo da consulta divergiu');
            const required=Object.keys(params);
            const proves=p=>p&&required.every(key=>Object.hasOwn(p,key));
            const scopeProof=proves(requestParams)?'request':proves(operationParams)?'operation':null;
            if(!scopeProof)return fail('escopo ausente na resposta da operação');
            const result=op?.getResultSet?.() || op?.resultSet;
            const reported=result?.getTotal?.() ?? result?.total;
            const total=s.getTotalCount?.();
            if(!Number.isSafeInteger(total)||total<0||reported==null||Number(reported)!==total)
              return fail('total da resposta não confirmado');
            const decoded=rows.map(row=>row?.getData?.() || row?.data);
            if(decoded.some(row=>!row||typeof row!=='object'||Array.isArray(row)))return fail('registro de grade inválido');
            const records=decoded.map(row=>JSON.parse(JSON.stringify(row)));
            resolve({records,total,scopeProof});
          }catch(e){fail('resposta inválida');}
        }});
      }catch(e){clearTimeout(timeout);fail('falha no carregamento');}
    });
  }

  async function captureGrid(name){
    const store=stores[name],scope=filters[name];
    const first=await readPage(store,1,scope,name);
    const nativeSize=store.getPageSize?.() || store.pageSize;
    // Some grids return a complete response despite a nominal page size.
    const size=first.records.length===first.total ? Math.max(first.total,nativeSize||1) : nativeSize;
    if(!Number.isSafeInteger(size)||size<1)throw Error('3028: '+name+' sem tamanho de página');
    const pages=Math.max(1,Math.ceil(first.total/size)),batches=[first];
    for(let page=2;page<=pages;page++){
      const batch=await readPage(store,page,scope,name);
      if(batch.total!==first.total)throw Error('3028: '+name+' total alterado durante a paginação');
      batches.push(batch);
    }
    return {total:first.total,pageSize:size,batches};
  }
  async function confirmGrid(name,pages){
    const batches=new Array(pages);
    for(let page=pages;page>=1;page--)batches[page-1]=await readPage(stores[name],page,filters[name],name);
    return batches;
  }

  function lineColumns(c){
    const columns=c.getColumnManager?.()?.getColumns?.() || c.columns || [];
    const result={};
    for(const [field,labels,keys] of [['line',['lineid'],['lineId','lineIdNew']],
          ['model',['prodmodel','productmodel'],['prodModel','productModel']]]){
      const candidates=new Set(Array.from(columns).filter(col=>!col.hidden&&labels.includes(
        String(col.text||'').replace(/<[^>]*>/g,'').toLowerCase().replace(/[^a-z]/g,'')))
        .map(col=>col.dataIndex).filter(k=>keys.includes(k)));
      if(candidates.size===1)result[field]=[...candidates][0];
    }
    return result;
  }

  // Assemble one complete population per grade. Repeat in reverse order to
  // catch drift without relying on the summary selection or a model fallback.
  try{
    const first={},recheck={};
    let started=performance.now();
    for(const [name] of entries)first[name]=await captureGrid(name);
    timers.forward_ms=Math.round(performance.now()-started);
    started=performance.now();
    for(const [name] of [...entries].reverse())recheck[name]=await confirmGrid(name,first[name].batches.length);
    timers.recheck_ms=Math.round(performance.now()-started);
    return {lineId:cfg.lineId,baseParams:base,filters,timers,
      scope_columns:Object.fromEntries(Object.entries(components).map(([name,c])=>[name,lineColumns(c)])),
      first,recheck};
  } finally {
    // Reload only a coherent, explicitly scoped previous view. Empty or
    // mixed residual filters must never generate a factory-wide read.
    const started=performance.now();
    for(const [s,params,page] of saved){
      if(restorable&&!s.isLoading?.()){
        try{await readPage(s,page,params,'restauração');}catch(e){setParams(s,params);}
      }else setParams(s,params);
    }
    timers.restore_ms=Math.round(performance.now()-started);
  }
}
"""


# The grouped grid can display editable narrative with each aggregate bucket.
# Only a complete, single-response grouped population can tolerate those edits.
# Keep all other fields and compare bucket multiplicity/quantities independently.
_GROUP_NARRATIVE = frozenset(("repairComment", "repair_comment", "Repair Comment"))
_DIAGNOSTIC_FIELDS = _GROUP_NARRATIVE | frozenset((
    "defectCode", "qty", "lotId", "lineId", "lineIdNew", "prodModel", "productModel",
    "defectTime", "timeZone", "defectOper", "totalDefectQty", "fpy", "checkFpy",
))


def _row_multiset(rows, *, omit=frozenset()):
    return Counter(json.dumps({k: v for k, v in row.items() if k not in omit},
                              sort_keys=True, separators=(",", ":")) for row in rows)


def _difference_fields(rows, other):
    # Compute only on a changed response. Compare per-field multisets to
    # distinguish field drift from reassigned values with the same counts.
    missing = object()
    changed = []
    known = set().union(*(row.keys() for row in (*rows, *other)))
    for key in sorted(known):
        values = lambda records: Counter(
            json.dumps([key in row, row.get(key)], sort_keys=True, separators=(",", ":")) for row in records)
        if values(rows) != values(other):
            changed.append(key if key in _DIAGNOSTIC_FIELDS else missing)
    labels = [name for name in changed if name is not missing]
    if any(name is missing for name in changed):
        labels.append("outros_campos")
    return labels or ["associação_entre_campos"]


def _verified_grid(name, result, recheck):
    total, size, batches = result["total"], result["pageSize"], result["batches"]
    if len(batches) != max(1, (total + size - 1) // size) or len(batches) != len(recheck):
        raise ValueError(f"{name}: número de páginas não confirmado")
    records, receipts, seen = [], [], set()
    tolerable = _GROUP_NARRATIVE if name == "grouped" and len(batches) == 1 else frozenset()
    for page, (first, second) in enumerate(zip(batches, recheck), 1):
        count = min(size, max(0, total - (page - 1) * size))
        if any(batch.get("scopeProof") not in ("request", "operation") for batch in (first, second)):
            raise ValueError(f"{name}: requisição da página {page} sem escopo comprovado")
        if any(batch["total"] != total or len(batch["records"]) != count for batch in (first, second)):
            raise ValueError(f"{name}: total ou página {page} incompletos")
        rows, other = first["records"], second["records"]
        identity = _row_multiset(rows)
        changed = []
        if identity != _row_multiset(other):
            changed = _difference_fields(rows, other)
            if not tolerable or _row_multiset(rows, omit=tolerable) != _row_multiset(other, omit=tolerable):
                suffix = ", ".join(changed)
                raise Transient3028Error(f"{name}: conteúdo divergente na releitura da página {page} · campos: {suffix}")
            # Retain all values from one response. No update or union between
            # the witnesses can move a row into another bucket/page.
        signature = frozenset(identity.items())
        if signature in seen:
            raise ValueError(f"{name}: paginação repetida sem identidade independente")
        seen.add(signature)
        records.extend(rows)
        receipts.append({"page":page, "count":count, "success":True,
                         "scope_proof":[first["scopeProof"], second["scopeProof"]],
                         "changed_mutable_fields":changed})
    return {"records":records, "total":total, "pages":len(batches), "pageSize":size, "pageResults":receipts}


def _field(row, preferred, keys):
    for key in dict.fromkeys((preferred, *keys)):
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _grouped_codes(rows):
    codes = Counter()
    for row in rows:
        try:
            qty = int(str(row["qty"]))
            if qty < 0:
                raise ValueError
        except (KeyError, ValueError) as exc:
            raise ValueError("agrupamento: quantidade nativa inválida") from exc
        codes[str(row.get("defectCode") or "").strip()] += qty
    return codes


def _corroborated_defect_time(row, timezone):
    value = row.get("defectTime")
    if not isinstance(value, str):
        return None
    try:
        instant = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    if instant.utcoffset() is None:
        return None
    local = instant.astimezone(timezone)
    # Native Time Zone is the hour bucket, not an offset. Require agreement
    # with it before rejecting a row on the basis of the exported timestamp.
    if str(row.get("timeZone")).strip() in (str(local.hour), f"{local.hour:02d}"):
        return local.replace(tzinfo=None)
    return None


def _checked_capture(capture, line, requested):
    if capture["lineId"] != line:
        raise ValueError("grade devolvida para outra linha")
    start = datetime.strptime(requested["dateFrom"] + requested["startTimeZone"], "%Y%m%d%H")
    end = datetime.strptime(requested["dateTo"] + requested["endTimeZone"], "%Y%m%d%H")
    timezone = ZoneInfo(DEFAULT_TIMEZONE)
    grids = {}
    for name in ("summary","classification","grouped","detail"):
        if name not in capture["first"] or name not in capture["recheck"] or name not in capture["filters"]:
            raise ValueError(f"{name}: resposta ausente")
        result = capture["first"][name]
        filters = capture["filters"][name]
        if any(filters.get(k) != v for k, v in requested.items()) or (
                name in ("grouped", "detail") and filters.get("prodModel") != ""):
            raise ValueError(f"{name}: escopo integral da linha e período não confirmado")
        grid = _verified_grid(name, result, capture["recheck"][name])
        columns = capture["scope_columns"].get(name, {})
        corroborated = 0
        for i, row in enumerate(grid["records"], 1):
            found = _field(row, columns.get("line"), ("lineIdNew","lineId"))
            if (found and found.casefold() != line.casefold()) or (name == "detail" and not found):
                raise ValueError(f"{name}: linha da ocorrência {i} não corresponde à consulta")
            if name == "detail":
                if not str(row.get("lotId") or "").strip():
                    raise ValueError(f"detalhe: ocorrência {i} sem identificador de PCBA")
                instant = _corroborated_defect_time(row, timezone)
                if instant is not None:
                    # Exact native endpoint inclusion is not established.
                    # Accept equality and reject only an explicit contradiction.
                    if not start <= instant <= end:
                        raise ValueError(f"detalhe: horário da falha da ocorrência {i} fora da janela nativa")
                    corroborated += 1
        if name == "detail":
            grid["time_evidence"] = dict(corroborated=corroborated, unconfirmed=grid["total"]-corroborated)
        grids[name] = grid
    return dict(lineId=line, baseParams=capture["baseParams"], filters=capture["filters"],
                scope_columns=capture["scope_columns"], timers=capture.get("timers", {}), **grids)


def collect_3028_period(*, cdp_url, ames_host, lines, start_at, end_at):
    from playwright.sync_api import Error as BrowserError, sync_playwright
    import ames_3028_live as source

    window = source._ames_window(start_at, end_at)
    scope = {k:window[k] for k in ("dateFrom","dateTo","startTimeZone","endTimeZone")}
    metrics, records, captures, validations = [], [], [], []
    with source.MES_LOCK, sync_playwright() as pw:
        page = _work_page(pw.chromium.connect_over_cdp(cdp_url), ames_host)
        page.wait_for_function(_READY, timeout=20000)
        if not lines:
            current = page.evaluate(_CURRENT_LINE)
            if not current:
                raise RuntimeError("Nenhuma linha configurada. Use 'Configurar posto' e informe as linhas A-MES.")
            lines = [current]
        for line in lines:
            page.wait_for_function(_READY, timeout=20000)
            requested = {**scope, "lineId":line}
            try:
                captured = _checked_capture(page.evaluate(QUERY_LINE_JS, requested), line, requested)
                line_metrics = [source._summary_to_metric(r, line) for r in captured["summary"]["records"]]
                columns = captured["scope_columns"]["detail"]
                details = [source._detail_to_record(r, line) for r in captured["detail"]["records"]]
                for metric in line_metrics:
                    metric["line"] = line
                for record in details:
                    record["line"] = line
                    record["product_model"] = _field(record["raw"], columns.get("model"), ("productModel","prodModel"))
                by_code = _grouped_codes(captured["grouped"]["records"])
                group_count = sum(by_code.values())
                units = (sum(m["total_defect_qty"] for m in line_metrics)
                         if line_metrics and all(m["total_defect_qty"] is not None for m in line_metrics) else None)
                # A blank-filter response with no occurrences despite defects
                # reported for that window cannot establish absence.
                if not details and (group_count > 0 or units is not None and units > 0):
                    raise ValueError("detalhe vazio com falhas registradas em outra grade")
            except BrowserError as exc:
                if "3028: " not in str(exc):
                    raise
                reason = str(exc).split("3028: ", 1)[1].splitlines()[0]
                kind = (Transient3028Error if reason.endswith((" · tempo esgotado", " · resposta indisponível", " total alterado durante a paginação"))
                        else ValueError)
                raise kind(f"3028 {line}: {reason}") from exc
            except ValueError as exc:
                raise type(exc)(f"3028 {line}: {exc}") from exc

            metrics.extend(line_metrics)
            records.extend(details)
            captures.append(captured)
            validations.append(dict(line=line, native_grouped_total=group_count, grouped_total=group_count,
                native_detail_occurrences=len(details), detail_occurrences=len(details), summary_defective_units=units,
                summary_quantity=line_metrics[0]["quantity"] if len(line_metrics)==1 else None,
                detail_time_evidence=captured["detail"]["time_evidence"],
                timings=captured["timers"],
                group_narrative_drift=captured["grouped"]["pageResults"][0]["changed_mutable_fields"],
                grid_pages={name: captured[name]["pages"] for name in ("summary", "classification", "grouped", "detail")},
                unique_pcbas=len({r["pcba_sn"] for r in details}),
                extra_defect_occurrences=len(details)-units if units is not None and units <= len(details) else None,
                grouped_matches_detail=group_count == len(details),
                grouped_matches_by_code=by_code == Counter(r["defect_code"] for r in details),
                verification_method="line_period_native_grids", ok=True,
                models=[m["product_model"] for m in line_metrics],
                detail_models=sorted({r["product_model"] for r in details if r["product_model"]}),
                verified_windows=1))
    return dict(source="AWIP3028_DIRECT_EXTJS", captured_at=datetime.now().isoformat(timespec="seconds"),
                requested_lines=lines, lines=lines, window=window, line_metrics=metrics, records=records,
                records_count=len(records), captures=captures, validations=validations)
