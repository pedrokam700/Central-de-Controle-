from __future__ import annotations

from mes_scheduler import MES, session_object

from operator_evidence import operator_evidence

import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


def _has_partial_3074_page(value):
    """Propagate collector pagination proof through the existing result tree."""
    if not isinstance(value, dict):
        return False
    coverage = value.get("coverage")
    if isinstance(coverage, dict) and coverage.get("status") == "incomplete_page":
        return True
    for key in ("base_query", "query", "trace_3074"):
        if _has_partial_3074_page(value.get(key)):
            return True
    return any(_has_partial_3074_page(child)
               for key in ("items", "defect_traces", "results", "component_usage")
               for child in (value.get(key) or []))


def enrich_deferred_3074_candidates(result, tela3074, *, query_memo=None,
                                    pause_s=0, max_extra_per_pcba=8,
                                    checkpoint_path=None, line_callback=None):
    """Read-only second pass for deferred 3074 histories, without changing the frozen flow.

    Only unproven candidates are queried. Historical PCBAs belong to a
    separate investigation dataset, never confirmed second-use counters.
    Updates old COMPLETE checkpoints in-place using the frozen atomic writer.
    """
    memo = query_memo if query_memo is not None else {}
    attempted = 0
    amended = []
    for item in (result or {}).get("items") or []:
        pcba = str(item.get("pcba_sn") or "")
        queries_for_pcba = 0
        for defect in item.get("defect_traces") or []:
            trace = defect.get("trace_3074") or {}
            existing = trace.get("candidate_material_history") or []
            deferred = {str(row.get("item_sn") or "") for row in existing
                        if row.get("status") == "CANDIDATE_QUERY_DEFERRED" and row.get("item_sn")}
            if not deferred:
                continue
            temporal = trace.get("temporal_filter") or {}
            scope = {name: [row for row in (temporal.get(name) or [])
                            if str(row.get("item_sn") or "") in deferred]
                     for name in ("time_unknown", "boundary_ambiguous")}
            available = max(0, max_extra_per_pcba - queries_for_pcba)
            if not scope["time_unknown"] and not scope["boundary_ambiguous"]:
                continue
            if line_callback and available:
                line_callback(f"3074 investigando Material SNs sem vinculo temporal ({pcba}; limite {available})")
            module = importlib.import_module("core.varredura_3074")
            audited = module.auditar_materiais_temporais_incertos(
                tela3074, scope, (defect.get("defect") or {}).get("defect_time"),
                memo, pause_s=pause_s, max_queries=available)
            updates = {str(row.get("item_sn")): row for row in audited}
            count = sum(1 for row in audited if row.get("status") != "CANDIDATE_QUERY_DEFERRED")
            queries_for_pcba += count
            attempted += count
            trace["candidate_material_history"] = [updates.get(str(row.get("item_sn")), row) for row in existing]
            amended.append((pcba, str(defect.get("defect_key") or ""), trace["candidate_material_history"]))
    result["candidate_reverse_audit"] = {"probed": attempted, "amended_defects": len(amended),
                                         "max_extra_per_pcba": max_extra_per_pcba,
                                         "confirmed_reuse_added": 0}
    if amended and checkpoint_path:
        path = Path(checkpoint_path)
        # Exact fingerprint: never modify a checkpoint for a different import.
        if path.is_file():
            checkpoint = json.loads(path.read_text(encoding="utf-8"))
            if checkpoint.get("source_sha256") != result.get("source_sha256") or checkpoint.get("version") != "0.8.1":
                raise RuntimeError("3074 candidate checkpoint fingerprint differs; no write performed")
            for pcba, key, candidates in amended:
                stored = ((checkpoint.get("pcbas") or {}).get(pcba) or {}).get("defect_traces") or {}
                if key not in stored:
                    raise RuntimeError("3074 candidate checkpoint occurrence differs; no write performed")
                stored[key].setdefault("trace_3074", {})["candidate_material_history"] = candidates
            importlib.import_module("core.fluxo_3028_3074")._atomic_json(path, checkpoint)
    return result



def summarize_3074_capture(result):
    """Distinguish extraction coverage from unproven component reuse.

    CLEAN's collector returns counts/items but no top-level source_status on
    complete runs. Missing status must not be reinterpreted as not_run. On the
    other hand, a completed job is NOT complete evidence when a PCBA failed or
    an ExtJS store only returned the first page. Preserve all raw rows.
    """
    items=(result or {}).get('items') or []
    expected=(result or {}).get('requested_pcba_count')
    processed=(result or {}).get('processed_pcba_count')
    errors=(result or {}).get('pcba_error_count')
    partial_pages=[]; pcba_errors=[]; missing=[]; page_proofs=[]
    def walk_pages(value,loc):
        if not isinstance(value,dict):return
        # Base-PCBA pages use base_coverage; component pages use coverage.
        # An unknown total cannot certify full extraction either.
        for key in ('coverage','base_coverage'):
            c=value.get(key)
            if isinstance(c,dict):page_proofs.append(loc)
            if isinstance(c,dict) and (c.get('status')=='incomplete_page' or
                    type(c.get('reported_total')) is not int or c.get('returned')!=c.get('reported_total')):
                partial_pages.append({'pcba_index':loc,'reason':str(c.get('reason') or 'pagination_unverified'),
                    'returned':c.get('returned'),'reported_total':c.get('reported_total')})
        for k in ('base_query','query','trace_3074'):
            walk_pages(value.get(k),loc)
        for k in ('items','defect_traces','results','component_usage'):
            for child in value.get(k) or []:walk_pages(child,loc)
    for i,item in enumerate(items):
        if not isinstance(item,dict):
            missing.append(i+1);continue
        status=str(item.get('status') or '').upper()
        if status=='ERROR':pcba_errors.append(i+1)
        elif status!='COMPLETE':missing.append(i+1)
        walk_pages(item,i+1)
        if status=='COMPLETE' and i+1 not in page_proofs:
            partial_pages.append({'pcba_index':i+1,'reason':'pagination_evidence_missing'})
    counts_valid=(type(expected) is int and expected>0 and type(processed) is int
                  and type(errors) is int and len(items)==expected)
    complete=(counts_valid and processed==expected and errors==0 and
              not pcba_errors and not missing and not partial_pages)
    failure=(counts_valid and errors==expected and processed==0)
    reasons=[]
    if not counts_valid:reasons.append('totals_not_verified')
    if pcba_errors or errors:reasons.append('pcba_errors')
    if missing:reasons.append('pcba_not_complete')
    if partial_pages:reasons.append('extjs_pagination_incomplete')
    if counts_valid and processed!=expected:reasons.append('pcba_count_mismatch')
    return {'source_status':'ERROR' if failure else 'COMPLETE' if complete else 'PARTIAL',
        'coverage_diagnostic':{'requested_pcbas':expected,'processed_pcbas':processed,
          'pcba_errors':errors,'failed_indexes':pcba_errors[:20],
          'non_complete_indexes':missing[:20],
          'partial_page_count':len(partial_pages),'partial_pages':partial_pages[:20],
          'reasons':reasons,'source_complete':complete,
          'reuse_proven':None}}

def discover_engine(config: Dict[str, Any], agent_dir: Path) -> Optional[Path]:
    candidates = []
    env = os.environ.get("AMES_ENGINE_DIR")
    if env:
        candidates.append(Path(env))
    if config.get("engine_dir"):
        candidates.append(Path(config["engine_dir"]))
    candidates.extend([
        agent_dir.parent / "factory-engine",
        agent_dir.parent / "AMES_Automacao_V0_16_PADRAO_VALIDADO",
        agent_dir.parent.parent / "AMES_Automacao_V0_16_PADRAO_VALIDADO",
        Path.cwd() / "AMES_Automacao_V0_16_PADRAO_VALIDADO",
        Path.cwd(),
    ])
    for p in candidates:
        try:
            p = p.resolve()
        except Exception:
            continue
        if (p / "main.py").exists() and (p / "ames" / "browser.py").exists():
            return p
    return None


def load_engine(engine_dir: Path):
    engine_dir = Path(engine_dir).resolve()
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))
    browser_mod = importlib.import_module("ames.browser")
    tela_2114_mod = importlib.import_module("ames.tela_2114")
    return browser_mod.AmesBrowser, tela_2114_mod.Tela2114


def repair_state(row: Dict[str, Any]) -> str:
    status = str(row.get("Repair Status") or "").strip().upper()
    dtype = str(row.get("Defect Type") or "").strip()
    norm = dtype.replace(" ", "").replace("-", "_").lower()
    if status == "N" and not dtype:
        return "AGUARDANDO_ANALISE_AUXILIAR"
    if norm in ("mainboard", "main_board") and status == "N":
        return "AGUARDANDO_REPARO_PLACA"
    if norm in ("mainboard", "main_board") and status == "Y":
        return "REPARO_PLACA_CONCLUIDO"
    if norm in ("phone_disassembly", "phonedisassembly") and status == "Y":
        return "PHONE_DISASSEMBLY_CONCLUIDO"
    if status == "Y":
        return f"FINALIZADO_{dtype or 'OUTRO'}"
    return f"OUTRO_{dtype or 'SEM_TIPO'}_{status or 'SEM_STATUS'}"


def choose_current_history(rows: List[Dict[str, Any]], defect_code: str | None, defect_desc: str | None):
    def seq(r):
        try:
            return int(str(r.get("Defect Hist Seq") or "-1").strip())
        except ValueError:
            return -1
    code = str(defect_code or "").strip()
    desc = str(defect_desc or "").strip().lower()
    same = [r for r in rows if code and str(r.get("Defect Code") or "").strip() == code]
    if not same and desc:
        same = [r for r in rows if str(r.get("Defect Description") or "").strip().lower() == desc]
    pool = same or rows
    return max(pool, key=seq) if pool else None


def refresh_2114(engine_dir: Path, pcbas: Iterable[str]) -> Dict[str, Any]:
    AmesBrowser, Tela2114 = load_engine(engine_dir)
    browser = session_object(AmesBrowser(engine_dir)).connect()
    out = []
    try:
        tela = session_object(Tela2114(browser._target, engine_dir))
        shift = tela.turno_atual()
        for sn in pcbas:
            try:
                result = tela.consultar(sn)
                out.append({"pcba_sn": sn, "status": "COMPLETE", "result": result, "error": None})
            except Exception as exc:
                out.append({"pcba_sn": sn, "status": "ERROR", "result": None,
                            "error": f"{type(exc).__name__}: {exc}"})
        return {"shift": shift, "pcbas": out}
    finally:
        browser.disconnect()


def run_full_v016(engine_dir: Path, export_path: str | Path, line_callback=None) -> Dict[str, Any]:
    """Same V0.16 flows/checkpoints/report, in-process so every MES call uses MES.

    Running the old CLI as a child bypassed the agent coordinator. Parsing,
    checkpointing, transformation and Excel remain outside the gate.
    """
    from datetime import datetime
    from uuid import uuid4
    engine_dir = Path(engine_dir).resolve()
    export_path = Path(export_path).resolve()
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))
    parser = importlib.import_module("ames.tela_3028")
    flow = importlib.import_module("core.fluxo_3028_3074")
    history_flow = importlib.import_module("core.fluxo_2114")
    browser_module = importlib.import_module("ames.browser")
    material_module = importlib.import_module("ames.tela_3074")
    history_module = importlib.import_module("ames.tela_2114")
    report = importlib.import_module("reports.relatorio_v016")
    parsed = parser.ler_export_detalhado_3028(export_path)
    fingerprint = flow.fingerprint_file(export_path)[:12]
    output = engine_dir / "output"
    output.mkdir(parents=True, exist_ok=True)
    settings = json.loads((engine_dir / "config" / "settings.json").read_text(encoding="utf-8"))
    times = settings.get("mes_time", {})
    browser = session_object(browser_module.AmesBrowser(engine_dir)).connect()
    try:
        material = session_object(material_module.Tela3074(browser._target, engine_dir))
        history = session_object(history_module.Tela2114(browser._target, engine_dir))
        material._page()
        if not history.turno_atual():
            raise RuntimeError("A 2114 está aberta, mas o Shift não foi selecionado.")
        if line_callback: line_callback("3074 FASE 1")
        result_3074 = flow.executar_fluxo(export_path, parsed, material, max_pcbas=0,
            progress_pcba=lambda i,total,sn,failures,status: line_callback(f"3074 [{i}/{total}] {sn} {status}") if line_callback else None,
            progress_component=lambda pi,pt,di,dt,ci,ct,sn,time,item,source: line_callback(f"3074 [{pi}/{pt}] {sn} componente {ci}/{ct}") if line_callback else None,
            checkpoint_path=output / f"V010_3074_CHECKPOINT_{fingerprint}.json",
            defect_local_offset_hours=float(times.get("defect_local_utc_offset_hours", -3)),
            grid_naive_offset_hours=float(times.get("grid_naive_utc_offset_hours", 0)))
        if _has_partial_3074_page(result_3074):
            result_3074["source_status"] = "PARTIAL"
        if line_callback: line_callback("2114 FASE 2114")
        result_2114 = history_flow.executar_fluxo_2114(result_3074, history,
            source_sha256=result_3074.get("source_sha256", fingerprint),
            checkpoint_path=output / f"V011_2114_CHECKPOINT_{fingerprint}.json",
            seed_checkpoint_path=output / f"V010_2114_CHECKPOINT_{fingerprint}.json",
            progress=lambda i,total,sn,status,state: line_callback(f"2114 [{i}/{total}] {sn} {status}") if line_callback else None,
            pause_s=0.25, include_current=True)
    finally:
        browser.disconnect()
    payload = {"version":"0.16", "generated_at":datetime.now().isoformat(timespec="seconds"),
        "source_3028":str(export_path), "trace_3074":result_3074, "trace_2114":result_2114}
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid4().hex[:8]
    target = output / f"3028_3074_2114_V016_{stamp}.json"
    material_module.salvar_json(payload, target)
    warnings = []
    try:
        report.gerar_excel_integrado(result_3074, result_2114, output / f"3028_3074_2114_ANALISE_V016_{stamp}.xlsx")
    except Exception as exc:
        warnings.append("JSON OK, mas Excel falhou: " + str(exc))
    return {"payload":payload, "json_path":str(target), "stdout_tail":warnings}


def bind_3074_target_page(view, verified_page):
    """Bind a validated Home page to a raw collector or SessionObject wrapper.

    Some isolated source tests provide a navigation fake with no actual page.
    Only a verified non-null page overrides the collector's existing routing.
    """
    if verified_page is not None:
        target = getattr(view, '_target', view)
        target.target_page = verified_page


def seed_verified_3074_checkpoint(flow, path, source_path, parser_result, records, saved_items):
    """Resume completed PCBAs across changed partial-retry batch fingerprints.

    CLEAN's native checkpoint resumes an IDENTICAL batch. A selective retry
    changes the fingerprint and previously lost that cache. Seed its new batch
    only with independently paged, complete observations whose exact 3028
    defect keys still match the current selected scope. No MES calls here.
    """
    from partial_retry import _bad_page, _has_page_proof

    if not saved_items:
        return 0
    groups = flow.agrupar_falhas_por_pcba(records)
    digest = flow.fingerprint_file(source_path)
    checkpoint = None
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding='utf-8'))
            if loaded.get('version') == '0.8.1' and loaded.get('source_sha256') == digest:
                checkpoint = loaded
        except (ValueError, OSError, TypeError):
            pass
    if checkpoint is None:
        checkpoint = flow._new_checkpoint(source_path, parser_result, list(groups), digest)
    seeded = 0
    for sn, item in saved_items.items():
        if sn not in groups or not isinstance(item, dict) or item.get('status') != 'COMPLETE':
            continue
        if _bad_page(item) or not _has_page_proof(item):
            continue
        existing = (checkpoint.get('pcbas') or {}).get(sn) or {}
        if existing.get('status') == 'COMPLETE':
            continue
        expected = [flow._defect_key(r, n) for n, r in enumerate(groups[sn], 1)]
        traces = item.get('defect_traces') or []
        if (len(traces) != len(expected) or
                {str(t.get('defect_key') or '') for t in traces if isinstance(t, dict)} != set(expected) or
                any(t.get('status') != 'COMPLETE' for t in traces)):
            continue
        base = item.get('base_query')
        if not isinstance(base, dict) or (base.get('query_sn') and base['query_sn'] != sn):
            continue
        checkpoint.setdefault('pcbas', {})[sn] = {
            'pcba_sn':sn,'status':'COMPLETE','error':None,
            'current_defects':groups[sn], 'base_query':base,
            'defect_traces':{str(t['defect_key']):t for t in traces},
        }
        seeded += 1
    if seeded:
        flow._atomic_json(path, checkpoint)
    return seeded


def run_deep_v016_records(engine_dir: Path, records: List[Dict[str, Any]], source_key: str, work_dir: str | Path, line_callback=None, event_callback=None, max_pcbas=0, shared_query_memo=None, performance="balanced", seed_3074_items=None, seed_2114_items=None) -> Dict[str, Any]:
    """Run the validated V0.16 3074 -> 2114 pipeline from records already collected by live 3028.

    This avoids requiring a manual 3028 Excel export.  The tiny JSON source file is
    only a deterministic fingerprint/checkpoint anchor; it is not a MES export and
    is never shown to the operator.  All 3074/2114 business logic remains the
    validated V0.16 implementation.
    """
    import hashlib
    from datetime import datetime

    engine_dir = Path(engine_dir).resolve()
    work_dir = Path(work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))

    browser_mod = importlib.import_module("ames.browser")
    tela3074_mod = importlib.import_module("ames.tela_3074")
    tela2114_mod = importlib.import_module("ames.tela_2114")
    navigation_mod = importlib.import_module("ames.navigation")
    fluxo3074_mod = importlib.import_module("core.fluxo_3028_3074")
    fluxo2114_mod = importlib.import_module("core.fluxo_2114")

    normalized = [dict(r) for r in (records or []) if str((r or {}).get("pcba_sn") or "").strip()]
    shared_query_memo = shared_query_memo if shared_query_memo is not None else {}
    perf = str(performance or "balanced").lower()
    pause_3074 = 0.0 if perf == "fast" else (0.12 if perf == "safe" else 0.03)
    pause_2114 = 0.0 if perf == "fast" else (0.12 if perf == "safe" else 0.03)
    if not normalized:
        return {
            "version": "0.16-live",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "source_3028": "LIVE_3028",
            "trace_3074": {"version":"0.8.1","items":[],"processed_pcba_count":0,"pcba_error_count":0,"records_count":0,"unique_pcba_count":0},
            "trace_2114": {"version":"0.16","pcbas":[],"processed_pcba_count":0,"pcba_error_count":0,"pcba_no_data_count":0,"contexts":[],"current_contexts":[]},
        }

    canonical = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",",":"), default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    safe_key = "".join(ch for ch in str(source_key or "live") if ch.isalnum() or ch in "-_")[:48] or "live"
    source_path = work_dir / f"LIVE_3028_{safe_key}_{digest[:12]}.json"
    source_path.write_text(canonical, encoding="utf-8")

    parser_result = {
        "source": str(source_path),
        "records_count": len(normalized),
        "unique_pcba_count": len({str(r.get("pcba_sn") or "").strip() for r in normalized}),
        "unique_pcbas": list(dict.fromkeys(str(r.get("pcba_sn") or "").strip() for r in normalized)),
        "records": normalized,
    }
    scoped_digest = hashlib.sha256(f"{source_key}\0{digest}".encode("utf-8")).hexdigest()[:20]
    checkpoint_3074 = work_dir / f"V020_3074_CHECKPOINT_{scoped_digest}.json"
    checkpoint_2114 = work_dir / f"V020_2114_CHECKPOINT_{scoped_digest}.json"

    seeded_count = seed_verified_3074_checkpoint(
        fluxo3074_mod, checkpoint_3074, source_path, parser_result,
        normalized, seed_3074_items or {})
    if seeded_count and line_callback:
        line_callback(f"3074 recuperação local: {seeded_count} PCBAs completas reutilizadas sem consulta MES")

    settings = {}
    settings_path = engine_dir / "config" / "settings.json"
    try:
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
    except Exception:
        settings = {}
    time_cfg = settings.get("mes_time", {}) or {}
    defect_offset = float(time_cfg.get("defect_local_utc_offset_hours", -3))
    grid_offset = float(time_cfg.get("grid_naive_utc_offset_hours", 0))

    browser = session_object(browser_mod.AmesBrowser(engine_dir)).connect()
    try:
        navigator = session_object(navigation_mod.AmesNavigation(browser._target))
        if line_callback:
            line_callback("3074 preparando view A-MES")
        page3074 = navigator.ensure_3074()
        # Do not navigate/open OPC 2114 before the potentially long 3074
        # source pass. The MES session may replace that tab during material
        # tracing; an early 2114 failure must never discard independent 3074.
        raw3074 = tela3074_mod.Tela3074(browser._target, engine_dir)
        # SessionObject does not delegate __setattr__; bind Home on the real
        # collector BEFORE wrapping to avoid silently using the OPC/2114 tab.
        raw3074.target_page = page3074
        tela3074 = session_object(raw3074)
        raw2114 = tela2114_mod.Tela2114(browser._target, engine_dir)
        tela2114 = session_object(raw2114)
        # Only verify 3074 now. The independent OPC source is opened after
        # its material observations are checkpointed.
        tela3074._page()

        def pcba_progress(i, total, sn, failures, status):
            if line_callback:
                line_callback(f"3074 [{i}/{total}] {sn} {status}")
            if event_callback:
                event_callback({"stage":"3074","kind":"pcba","current":i,"total":total,"sn":sn,"failures":failures,"status":status})

        def component_progress(pi, pt, di, dt, ci, ct, sn, defect_time, item, source):
            if line_callback and (ci == 1 or ci == ct):
                line_callback(f"3074 [{pi}/{pt}] {sn} falha {di}/{dt} componente {ci}/{ct}")
            if event_callback:
                event_callback({"stage":"3074","kind":"component","current":pi,"total":pt,"sn":sn,"defect_index":di,"defect_total":dt,"component_index":ci,"component_total":ct,"item_sn":str((item or {}).get("item_sn") or ""),"item_type":str((item or {}).get("item_type") or ""),"source":source})

        def pcba_result_progress(i, total, item):
            if event_callback:
                event_callback({"stage":"3074","kind":"pcba_result","current":i,"total":total,"sn":str((item or {}).get("pcba_sn") or ""),"status":str((item or {}).get("status") or ""),"item":item})

        result_3074 = fluxo3074_mod.executar_fluxo(
            source_path, parser_result, tela3074, max_pcbas=max(0, int(max_pcbas or 0)),
            progress_pcba=pcba_progress, progress_component=component_progress, progress_result=pcba_result_progress,
            checkpoint_path=checkpoint_3074, query_memo=shared_query_memo, pause_s=pause_3074,
            defect_local_offset_hours=defect_offset, grid_naive_offset_hours=grid_offset,
        )
        # Keep CLEAN V3's 3028->3074 flow byte-for-byte. Its default defers
        # uncertain reverse searches; fill only those candidates in a bounded
        # read-only pass before the separate 2114 collection begins.
        result_3074 = enrich_deferred_3074_candidates(
            result_3074, tela3074, query_memo=shared_query_memo,
            pause_s=pause_3074, checkpoint_path=checkpoint_3074,
            line_callback=line_callback)
        # Only certify source coverage when all requested PCBAs were completed
        # and all ExtJS pages are proven. Raw rows and reuse logic are unchanged.
        result_3074.update(summarize_3074_capture(result_3074))
        if event_callback:
            done_3074 = int(result_3074.get("requested_pcba_count") or parser_result.get("unique_pcba_count") or 0)
            event_callback({"stage":"3074","kind":"result","current":done_3074,"total":done_3074,"status":str(result_3074.get("source_status") or result_3074.get("status") or "done"),"result":result_3074})

        def hist_progress(i, total, pcba, status, state):
            if line_callback:
                line_callback(f"2114 [{i}/{total}] {pcba} {status}")
            if event_callback:
                event_callback({"stage":"2114","kind":"pcba","current":i,"total":total,"pcba":pcba,"status":status,"state":state if status in {"COMPLETE","ERROR"} else None})

        # Late, bounded OPC navigation. Failure here is represented as
        # 2114 PARTIAL by turno_atual()/executar_fluxo_2114, not a fatal
        # exception that loses the already collected 3074 source.
        if line_callback:
            line_callback("2114 preparando OPC / view após 3074")
        try:
            raw2114.target_page = navigator.ensure_2114(timeout_s=12.0)
        except Exception as exc:
            if line_callback:
                line_callback(f"2114 OPC indisponível: {type(exc).__name__}: {str(exc)[:160]}")
        result_2114 = fluxo2114_mod.executar_fluxo_2114(
            result_3074, tela2114, source_sha256=result_3074.get("source_sha256", digest),
            checkpoint_path=checkpoint_2114, progress=hist_progress, pause_s=pause_2114,
            include_current=True, seed_result={'pcbas':list((seed_2114_items or {}).values())},
            refresh_completed_batch=not bool(seed_2114_items),
        )
        if event_callback:
            done_2114 = int(result_2114.get("requested_pcba_count") or len(result_2114.get("pcbas") or []))
            event_callback({"stage":"2114","kind":"result","current":done_2114,"total":done_2114,"status":str(result_2114.get("status") or "done"),"result":result_2114})
        return {
            "version": "0.16-live",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "source_3028": "LIVE_3028",
            "source_fingerprint": digest,
            "shift_2114": result_2114.get("shift"),
            "trace_3074": result_3074,
            "trace_2114": result_2114,
        }
    finally:
        browser.disconnect()


def classify_individual_sn_target(query: str, rows_3074: list, has_2114_history: bool) -> dict:
    """Infer only a source-proven PCBA/material target; mixed grids stay unknown.

    The scanned SN need not appear in the 3074 Barcode column. A PCBA
    returns component barcodes; a material returns PCBA barcodes. 2114 history
    remains strongest evidence of a board. Never infer from SN prefixes.
    """
    if has_2114_history:
        return {"type": "PCBA", "basis": "2114_HISTORY"}
    query = str(query or "").strip().upper()
    kinds = []
    for row in rows_3074 or []:
        if not isinstance(row, dict):
            return {"type": "SN_INDETERMINADO", "basis": "3074_INVALID_ROW"}
        barcode = str(row.get("Barcode") or "").strip().upper()
        raw_kind = str(row.get("Sn Type") or "").strip().casefold().replace(" ", "")
        if not barcode or not raw_kind:
            return {"type": "SN_INDETERMINADO", "basis": "3074_MISSING_BARCODE_OR_KIND"}
        is_board = "pcba" in raw_kind
        if barcode == query and is_board:
            return {"type": "PCBA", "basis": "3074_EXPLICIT_PCBA_ROW"}
        kinds.append(is_board)
    if not kinds:
        return {"type": "SN_INDETERMINADO", "basis": "NO_TYPE_EVIDENCE"}
    if all(kinds):
        return {"type": "MATERIAL_SN", "basis": "3074_ONLY_RELATED_PCBAS"}
    if not any(kinds):
        return {"type": "PCBA", "basis": "3074_ONLY_LINKED_COMPONENTS"}
    return {"type": "SN_INDETERMINADO", "basis": "3074_MIXED_ROW_TYPES"}


def component_history_progress(state):
    source = state.get("source_3074") or {}
    boards = state.get("boards") or []
    collected = {sn for sn in boards if (state["histories"].get(sn) or {}).get("coverage") == "complete"}
    return {
        "discovery": source.get("status", "pending"),
        "identified": len(boards) if source.get("status") != "unavailable" and source else None,
        "completed": len(collected),
        "pending": [sn for sn in boards if sn not in collected],
        "repairs_pending": [sn for sn in boards if (state["repairs"].get(sn) or {}).get("status") == "pending"],
    }


def collect_component_history(engine_dir, state, checkpoint):
    """Read only the scanned 3074 target and the 2114s justified by that response."""
    engine_dir = Path(engine_dir).resolve()
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))
    temporal = importlib.import_module("core.temporal_3074")
    query = state["sn"]
    progress = component_history_progress(state)
    if progress["discovery"] in ("complete", "different_target") and not progress["pending"]:
        return
    browser_mod = importlib.import_module("ames.browser")
    navigation_mod = importlib.import_module("ames.navigation")
    tela3074_mod = importlib.import_module("ames.tela_3074")
    tela2114_mod = importlib.import_module("ames.tela_2114")
    browser = session_object(browser_mod.AmesBrowser(engine_dir)).connect()
    try:
        nav = session_object(navigation_mod.AmesNavigation(browser._target))
        if progress["discovery"] not in ("complete", "different_target"):
            previous = state.get("source_3074")
            try:
                view = session_object(tela3074_mod.Tela3074(browser._target, engine_dir))
                bind_3074_target_page(view, nav.ensure_3074())
                response = view.consultar(query)
                rows = response.get("rows")
                exact = str(response.get("query_sn") or "").strip().upper() == query.upper()
                partial = _has_partial_3074_page(response) or (response.get("pagination") or {}).get("status") == "partial"
                if not exact or not isinstance(rows, list) or (not rows and response.get("no_data") is not True):
                    raise ValueError("3074_SCOPE_UNCONFIRMED")
                if rows and response.get("no_data") is True:
                    raise ValueError("3074_CONTRADICTORY")
                target = classify_individual_sn_target(query, rows, False)
                if rows and target["type"] != "MATERIAL_SN":
                    if previous and previous.get("rows"):
                        previous["error"] = "3074_TARGET_CONTRADICTION"
                    else:
                        state["source_3074"] = {"status": "different_target", "basis": target["basis"]}
                        state["boards"] = []
                else:
                    # A later incomplete page cannot replace previously observed evidence.
                    if not previous or not partial or not previous.get("rows"):
                        state["source_3074"] = {"status": "partial" if partial else "complete",
                                               "rows": rows, "basis": target["basis"]}
                    cycles = temporal.ciclos_fisicos_do_material(state["source_3074"]["rows"], require_clock=True)
                    state["boards"] = list(dict.fromkeys(c["pcba_sn"] for c in cycles))
            except Exception as exc:
                if not previous or not previous.get("rows"):
                    state["source_3074"] = {"status": "unavailable", "error": type(exc).__name__}
            checkpoint("3074")

        pending = component_history_progress(state)["pending"]
        if pending:
            view2114 = session_object(tela2114_mod.Tela2114(browser._target, engine_dir))
            for board in pending:
                try:
                    nav.ensure_2114()
                    result = view2114.consultar(board, complete_history=True)
                    rows = result.get("rows")
                    if (temporal.normalizar_sn(result.get("query_sn")) != board or not isinstance(rows, list)
                            or any(temporal.normalizar_sn(row.get("Lot Id")) != board for row in rows)
                            or not rows and result.get("no_data") is not True
                            or rows and result.get("no_data") is True):
                        raise ValueError("2114_SCOPE_UNCONFIRMED")
                    status = ("complete" if result.get("coverage") == "complete" and
                              result.get("native_total") == len(rows) else "partial")
                    current = state["histories"].get(board) or {}
                    if status == "complete" or len(rows) >= len(current.get("rows") or []):
                        state["histories"][board] = {"coverage": status, "rows": rows, "model": result.get("model")}
                except Exception as exc:
                    old = state["histories"].setdefault(board, {"coverage": "unavailable", "rows": []})
                    old["error"] = type(exc).__name__
                checkpoint("2114")
    finally:
        browser.disconnect()


def build_component_history(state):
    from collections import Counter, defaultdict
    from core import temporal_3074 as temporal
    from core.failure_taxonomy import compare, describe
    from repair_association import classify_3012_for_occurrence

    source = state.get("source_3074") or {}
    cycles = temporal.ciclos_fisicos_do_material(source.get("rows"), require_clock=True)
    timed = [c for c in cycles if c.get("bind_time_utc") and not c.get("interval_unverified")]
    latest = None
    for idx, cycle in enumerate(timed, 1):
        cycle["use_number"] = idx
        if latest and (not latest.get("unbind_time_utc") or cycle["bind_time_utc"] < latest["unbind_time_utc"]):
            latest["overlap"] = cycle["overlap"] = True
        if latest is None or latest.get("unbind_time_utc") and (
                not cycle.get("unbind_time_utc") or cycle["unbind_time_utc"] > latest["unbind_time_utc"]):
            latest = cycle
    reads = state["histories"]
    histories = {board: reads[board]["rows"] for board in state["boards"] if board in reads}
    links = temporal.falhas_durante_vinculos_do_material(cycles, histories, detailed=True)
    progress = component_history_progress(state)
    rows_by_cycle = {id(c): [] for c in cycles}
    by_mode = {}
    confirmed = set()
    unknown = set()
    identities = {board: Counter((str(h.get("Defect Code") or "").strip().upper(),
                                   temporal.defect_time_to_utc(h.get("Defect Time"))) for h in rows)
                  for board, rows in histories.items()}
    repair_index = defaultdict(list)
    for board, evidence in state["repairs"].items():
        for row in evidence["rows"]:
            instant = temporal._material_clock(row.get("defect_time"), temporal.defect_time_to_utc)
            if instant:
                repair_index[(board, str(row.get("defect_code") or "").strip().upper(), instant)].append(row)
    for group, rows in links.items():
        for event in rows:
            cycle, h, board = event["cycle"], event["history"], event["pcba_sn"]
            relation = {"proven": "during", "candidates": "unknown"}.get(group, event.get("temporal_relation"))
            if relation == "during" and (cycle.get("overlap") or cycle.get("status_conflict")):
                relation = "unknown"
            code, desc = h.get("Defect Code"), h.get("Defect Description")
            instant = event["defect_time_utc"]
            entry = {"temporal_relation": relation, "defect_code": code, "defect_desc": desc,
                     "defect_time": instant, "station": h.get("Defect Oper"), "hist_seq": h.get("Defect Hist Seq"),
                     "repairs": []}
            identity = (str(code or "").strip().upper(), temporal.defect_time_to_utc(instant))
            if identity[0] and instant and identities[board][identity] == 1:
                exact = {"pcba_sn": board, "defect_code": code, "defect_time": instant}
                for row in repair_index.get((board, *identity), []):
                    match = classify_3012_for_occurrence(exact, row)
                    if match["association"] == "exact_identity_candidate":
                        entry["repairs"].append({k: row.get(k) for k in (
                            "pcba_sn", "repair_user", "repair_user_name", "repair_comment", "repair_time", "raw")})
            rows_by_cycle[id(cycle)].append(entry)
            if relation == "during":
                confirmed.add((board, event["occurrence_index"]))
                mode = describe(code, desc)
                if mode["code"] and not mode["negative"] and not mode["ambiguous"]:
                    by_mode.setdefault(mode["code"], []).append((board, entry))
            elif relation == "unknown":
                unknown.add((board, event["occurrence_index"]))

    recurrences = []
    for mode, related in by_mode.items():
        boards = list(dict.fromkeys(board for board, _ in related))
        first = related[0][1]
        if len(boards) > 1 and all(compare(first["defect_code"], first["defect_desc"],
                entry["defect_code"], entry["defect_desc"])["classification"] == "EXACT" for _, entry in related):
            recurrences.append({"mode": mode, "pcba_count": len(boards)})
            for _, entry in related:
                entry["recurrence"] = mode

    for cycle in cycles:
        read = reads.get(cycle["pcba_sn"]) or {}
        cycle["history_coverage"] = read.get("coverage", "pending")
        cycle["board_model_2114"] = read.get("model")
        cycle["failures"] = sorted(rows_by_cycle[id(cycle)], key=lambda h: (not h["defect_time"], h["defect_time"] or ""))

    open_ = [c for c in cycles if c["iss_status_now"] == "Y"]
    active = open_[0]["pcba_sn"] if len(open_) == 1 and open_[0].get("use_number") and not any(
        open_[0].get(k) for k in ("unbind_time_utc", "overlap", "status_conflict")) else None
    closed = bool(cycles) and all(c["iss_status_now"] == "N" and not c.get("status_conflict") for c in cycles)
    complete = progress["discovery"] == "complete" and not progress["pending"]
    material_type = {str(r.get(k)).strip() for r in source.get("rows") or []
                     for k in ("Material Type", "Material Desc") if r.get(k)}
    return {"query_material_sn": state["sn"], "material_type": next(iter(material_type)) if len(material_type) == 1 else None,
            "observed_cycles": cycles, "known_use_count": len(timed) if timed or (complete and not cycles) else None,
            "during_count": len(confirmed) if confirmed or (complete and not unknown) else None,
            "unknown_count": len(unknown - confirmed),
            "recurrences": recurrences, "active_pcba": active if complete or progress["discovery"] == "complete" else None,
            "current_binding": ("bound" if active else "unbound" if closed else "unknown")
                if progress["discovery"] == "complete" else "unknown",
            "coverage": "complete" if complete else "partial", "progress": progress}


def attach_independent_mounting_evidence(views, selection_state, selected_usage,
                                         selected_reused, failure_usage, failure_reused):
    """Project 3074 clocks without changing existing 2114/3012 alert evidence.

    The legacy lookup falls back to the last failure when no current Y is
    verified. That fallback must not become a current mounting KPI.
    Missing or incomplete material coverage remains unknown, never zero.
    """
    if views is None:
        return None
    current_is_proven = selection_state in (
        'current_new_cycle', 'current_same_cycle', 'current_cycle_unanchored')
    views['current']['component_usage'] = list(selected_usage) if current_is_proven else []
    views['current']['reused_components'] = list(selected_reused) if current_is_proven else []
    views['last_failure']['component_usage'] = list(failure_usage)
    views['last_failure']['reused_components'] = list(failure_reused)
    for scope in ('current', 'last_failure'):
        view = views[scope]
        items = view['component_usage']
        complete = bool(items) and all(item.get('is_reused') is not None for item in items)
        view['reused_count'] = len(view['reused_components']) if complete else None
        view['incomplete_count'] = sum(item.get('is_reused') is None for item in items)
    return views


def select_unexamined_3074_materials(raw_components, examined, limit=8):
    """Bounded, audit-only probes, including historical N and replaced LCDs.

    Never changes the primary mounting nor asserts that a historical material
    belonged to a 2114 failure. The original MES ordering is preserved within
    each priority: displays first, other components next.
    """
    examined = {str(v).strip().upper() for v in (examined or [])}
    seen, ranked = set(), []
    for item in raw_components or []:
        sn = str(item.get('item_sn') or '').strip()
        if not sn or sn.upper() in examined or sn.upper() in seen:
            continue
        seen.add(sn.upper())
        kind = str(item.get('item_type') or '').upper()
        rank = 0 if ('LCD' in kind or 'DISPLAY' in kind or 'SCREEN' in kind) else 1
        ranked.append((rank, len(ranked), item))
    ranked.sort(key=lambda entry: (entry[0], entry[1]))
    return [entry[2] for entry in ranked[:max(0, int(limit))]], len(ranked)


def run_individual_lookup(engine_dir: Path, sn: str, include_3022: bool = True, line_callback=None) -> Dict[str, Any]:
    """Read one scanned SN/PCBA across 3074 + 2114 and, when possible, 3022.

    This is an on-demand diagnostic view. It does not mutate A-MES records and it
    does not require a 3028 export. If 3022 is not readable yet, 3074/2114 data is
    still returned together with an explicit warning.
    """
    from datetime import datetime
    engine_dir = Path(engine_dir).resolve()
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))

    browser_mod = importlib.import_module("ames.browser")
    navigation_mod = importlib.import_module("ames.navigation")
    tela3074_mod = importlib.import_module("ames.tela_3074")
    tela2114_mod = importlib.import_module("ames.tela_2114")
    tela3022_mod = importlib.import_module("ames.tela_3022")
    correlacao_mod = importlib.import_module("core.correlacao_falhas")
    temporal3074 = importlib.import_module("core.temporal_3074")

    query = str(sn or "").strip()
    if not query:
        raise ValueError("SN vazio")

    browser = session_object(browser_mod.AmesBrowser(engine_dir)).connect()
    warnings = []
    try:
        nav = session_object(navigation_mod.AmesNavigation(browser._target))
        if line_callback: line_callback("3074", 12, "Abrindo AWIP3074")
        tela3074 = None
        r3074 = None
        source3074_error = None
        source3074_stage = "navigation"
        try:
            page3074 = nav.ensure_3074()
            source3074_stage = "query"
            tela3074 = session_object(tela3074_mod.Tela3074(browser._target, engine_dir))
            # Pin the navigation-verified 3074 Home page, never OPC/2114.
            bind_3074_target_page(tela3074, page3074)
            r3074 = tela3074.consultar(query)
            if not isinstance(r3074, dict) or not isinstance(r3074.get("rows"), list):
                raise RuntimeError("3074_GRID_NOT_CONFIRMED")
            if not r3074["rows"] and r3074.get("no_data") is not True and not _has_partial_3074_page(r3074):
                raise RuntimeError("3074_ZERO_NOT_CONFIRMED")
            if r3074["rows"] and r3074.get("no_data") is True:
                raise RuntimeError("3074_GRID_CONTRADICTORY")
        except Exception as exc:
            # A failed AWIP3074 must not abort the independent 2114/3022
            # investigation or invent a zero-material result.
            detail = str(exc).lower()
            if "timeout" in detail or "timed out" in detail or "dentro de" in detail:
                source3074_error = "3074_TIMEOUT"
            elif "grid" in detail or "grade" in detail or "store" in detail or "not_confirmed" in detail:
                source3074_error = "3074_GRID_NOT_CONFIRMED"
            elif source3074_stage == "navigation":
                source3074_error = "3074_NAVIGATION_FAILED"
            else:
                source3074_error = "3074_QUERY_FAILED"
            warnings.append(f"3074 indisponível ({source3074_stage}, {source3074_error}); 2114/3022 continuam independentes.")
            r3074 = None
        rows3074 = (r3074 or {}).get("rows") or []

        # A 3074 pode ser consultada tanto por PCBA quanto por Material SN.
        # The raw grid is an audit trail across multiple mounting cycles, not
        # the bill of materials of any one defect occurrence.
        raw_components = tela3074_mod.componentes_serializados(rows3074, pcba_consultada=query)
        components = []
        material_scope = {"status": "not_collected" if source3074_error else "no_defect_anchor", "basis": None,
                          "scanned_components": 0,
                          "historical_components_ignored": len(raw_components)}
        historical_pcbas = tela3074_mod.pcbas_historicas(rows3074)

        # Material SN queries are deferred until a failure instant is known.
        # Never traverse every historical item of a previously assembled PCBA.
        component_usage = []

        pcba_candidates = []
        seen = set()
        # Always try the scanned SN in 2114; material SN simply returns no-data.
        # Determine whether the SN is a PCBA *before* looking up any other
        # PCBA. Old 3074 rows must not trigger broad 2114 collection.
        for x in [query]:
            x = str(x or "").strip()
            if x and x not in seen:
                seen.add(x); pcba_candidates.append(x)

        if line_callback: line_callback("2114", 35, "Abrindo OPC / AWIP2114")
        tela2114 = session_object(tela2114_mod.Tela2114(browser._target, engine_dir))
        shift = None
        histories = []
        for i, pcba in enumerate(pcba_candidates, start=1):
            try:
                if line_callback:
                    line_callback("2114", min(72, 35 + int(37*i/max(1,len(pcba_candidates)))), f"Histórico {i}/{len(pcba_candidates)} · {pcba}")
                nav.ensure_2114()
                rr = tela2114.consultar(pcba)
                shift = rr.get("shift") or shift
                histories.append({"pcba_sn": pcba, "status": "COMPLETE", "result": rr, "error": None})
            except Exception as exc:
                histories.append({"pcba_sn": pcba, "status": "ERROR", "result": None, "error": f"{type(exc).__name__}: {exc}"})

        # 2114 history proves PCBA; without 2114, rows must support exactly one
        # interpretation. A mixed 3074 grid must NOT reclassify a PCBA as a
        # material (nor a material as a board) merely because it contains PCBAs.
        query_hist = next((h for h in histories if h["pcba_sn"] == query and h.get("result")
                           and not h["result"].get("no_data") and h["result"].get("rows")), None)
        target_classification = classify_individual_sn_target(query, rows3074, bool(query_hist))
        detected_type = target_classification["type"]
        material_cycles = []
        related_pcbas_total = len(historical_pcbas)
        if detected_type == "PCBA" and r3074 is not None:
            # Old PCBA-type rows on this PCBA's own 3074 page may belong to
            # unrelated mounting cycles. Only prior PCBAs found by querying
            # the selected materials can extend the investigation.
            historical_pcbas = []
        elif detected_type == "MATERIAL_SN" and r3074 is not None:
            material_cycles = temporal3074.ciclos_fisicos_do_material(rows3074)
            # Bounded, most recent related boards first. No implicit traversal
            # of every PCBA ever present in the material's history.
            ordered = sorted((c for c in material_cycles if c.get("bind_time_utc")),
                             key=lambda c: c["bind_time_utc"], reverse=True)
            ranked = list(dict.fromkeys(c["pcba_sn"] for c in ordered))
            ranked.extend(p for p in historical_pcbas if p not in ranked)
            related_pcbas_total = len(ranked)
            historical_pcbas = ranked[:25]
            if related_pcbas_total > 25:
                warnings.append(f"Material SN: {related_pcbas_total-25} PCBAs fora do limite de 25; investigação incremental necessária.")

        process = []
        if include_3022:
            targets3022 = [query] if detected_type == "PCBA" else list(historical_pcbas)
            if targets3022:
                try:
                    if line_callback: line_callback("3022", 78, "Abrindo AWIP3022 · View Lot History")
                    nav.ensure_3022()
                    tela3022 = session_object(tela3022_mod.Tela3022(browser._target, engine_dir))
                    for i, pcba in enumerate(targets3022[:25], start=1):
                        try:
                            rr = tela3022.consultar(pcba)
                            process.append({"pcba_sn": pcba, "status": "COMPLETE", "result": rr, "error": None})
                        except Exception as exc:
                            process.append({"pcba_sn": pcba, "status": "ERROR", "result": None, "error": f"{type(exc).__name__}: {exc}"})
                    if process and not any(p.get("status") == "COMPLETE" for p in process):
                        warnings.append("3022 abriu, mas ainda não retornou dados legíveis neste teste.")
                except Exception as exc:
                    warnings.append(f"3022 indisponível nesta execução: {type(exc).__name__}: {exc}")

        current_pcba_rows = []
        for h in histories:
            if h.get("pcba_sn") == query and h.get("status") == "COMPLETE":
                current_pcba_rows = list(((h.get("result") or {}).get("rows") or []))
                break
        sel = correlacao_mod.selecionar_ocorrencia_atual("", "", current_pcba_rows)
        current_failure_2114 = sel.get("current_history")
        # Latest 2114 is an investigation anchor, NOT proof that it is the
        # same 3028 occurrence requested by an operator. Deep-trace has the
        # exact 3028 timestamp and remains authoritative for failure KPIs.
        anchor_time = (current_failure_2114 or {}).get("Defect Time")
        mounting_views = None
        failure_components = []
        if detected_type == "PCBA" and r3074 is not None:
            selection = temporal3074.montagem_principal_da_consulta(rows3074, query, anchor_time)
            mounting_views = temporal3074.montagens_atual_e_ultima_falha(rows3074, query, anchor_time)
            # Preserve N/unbound 3074 history as audit evidence even when
            # neither a current Y nor a 2114 time anchor can be proven.
            # This never contributes to either mounting's reuse KPI.
            mounting_views['history_audit'] = selection.get('history') or []
            failure_components = mounting_views["last_failure"]["components"]
            components = [
                {"item_sn": c["item_sn"], "item_type": c["item_type"],
                 "row": c.get("row"), "bind_time_utc": c.get("bind_time_utc"),
                 "unbind_time_utc": c.get("unbind_time_utc"),
                 "iss_status_now": c.get("iss_status_now"),
                 "binding_operation": c.get("binding_operation")}
                for c in selection["components"]
            ]
            is_new_cycle = selection["state"] == "current_new_cycle"
            current_without_2114_anchor = selection["state"] == "current_cycle_unanchored"
            material_scope = {
                "status": "current_mounting_new_cycle" if is_new_cycle else (
                    "current_mounting_unanchored" if current_without_2114_anchor else (
                    "selected_at_latest_2114_candidate" if selection["state"] in
                    ("last_failure_assembly", "current_same_cycle") else "indeterminate")),
                "cycle_state": selection["state"],
                "basis": selection["reference"],
                "defect_time": anchor_time,
                "defect_code": (current_failure_2114 or {}).get("Defect Code"),
                "defect_time_utc": selection["failure_time_utc"],
                "scanned_components": len(components),
                "historical_components_ignored": len(raw_components)-len(components),
                "selection_summary": selection.get("temporal_summary", {}),
                "temporal_unknown": len(selection["candidates"]),
            }
            candidate_components = selection["candidates"]
        else:
            candidate_components = []
            is_new_cycle = False
            current_without_2114_anchor = False
            if detected_type == "MATERIAL_SN" and r3074 is not None:
                warnings.append("3074: consulta Material SN requer histórico de vínculos independente da 2114 da própria SN.")
        component_query_cache = {}
        for idx, comp in enumerate(components, start=1):
            item_sn = str(comp.get("item_sn") or "").strip()
            if not item_sn:
                continue
            try:
                # The immediately preceding 2114/3022 work may leave the OPC
                # or process tab active. Resolve the actual 3074 view again
                # before reading each Material SN; otherwise _page() can pick
                # a view without input[name=sn] and silently lose reuse.
                bind_3074_target_page(tela3074, nav.ensure_3074())
                if line_callback:
                    line_callback("3074", min(72, 35 + int(25 * idx / max(1, len(components)))),
                                  f"Material da montagem {idx}/{len(components)} · {item_sn}")
                item_query = tela3074.consultar(item_sn)
                component_query_cache[item_sn] = item_query
                # Only associations begun before this selected occurrence
                # belong to its reuse investigation. Later PCBAs stay audit-only.
                if is_new_cycle or current_without_2114_anchor:
                    whole = temporal3074.historico_completo_pcbas_do_item(item_query.get("rows") or [])
                    scoped = {
                        "associations_until_defect": whole["associations"],
                        "previous_pcbas": [v for v in whole["associations"] if v["pcba_sn"] != query],
                        "current_pcba_confirmed": query in whole["active_now_pcbas"],
                    }
                else:
                    scoped = temporal3074.pcbas_do_item_ate_a_falha(
                        item_query.get("rows") or [], anchor_time, current_pcba_sn=query,
                    )
                previous = [r["pcba_sn"] for r in scoped["previous_pcbas"]]
                incomplete_history = _has_partial_3074_page(item_query)
                reuse_proven = scoped["current_pcba_confirmed"] and (bool(previous) or not incomplete_history)
                component_usage.append({
                    "item_sn": item_sn, "item_type": comp.get("item_type") or "",
                    "known_pcbas": [r["pcba_sn"] for r in scoped["associations_until_defect"]],
                    "known_use_count": len(scoped["associations_until_defect"]) if scoped["current_pcba_confirmed"] else None,
                    "reuse_count": len(previous) if reuse_proven else None,
                    "is_reused": bool(previous) if reuse_proven else None,
                    "previous_pcbas": previous if scoped["current_pcba_confirmed"] else [],
                    "current_pcba_confirmed": scoped["current_pcba_confirmed"],
                    "binding_operation": comp.get("binding_operation"),
                    "bind_time_utc": comp.get("bind_time_utc"),
                    "unbind_time_utc": comp.get("unbind_time_utc"),
                    "query": item_query,
                })
                if scoped["current_pcba_confirmed"]:
                    for pc in previous:
                        if pc not in historical_pcbas:
                            historical_pcbas.append(pc)
            except Exception as exc:
                component_usage.append({
                    "item_sn": item_sn, "item_type": comp.get("item_type") or "",
                    "known_pcbas": [], "known_use_count": None,
                    "reuse_count": None, "is_reused": None, "previous_pcbas": [],
                    "error": f"{type(exc).__name__}: {exc}",
                })
                warnings.append(f"3074 material {item_sn}: {type(exc).__name__}: {exc}")
        # Investigate the 2114 failure mounting independently from today's Y
        # mounting. A replaced LCD (N now) may have belonged to the failed
        # assembly, even if its replacement has not failed. Never add these
        # historical counts to the current assembly KPI.
        failure_component_usage = []
        for comp in failure_components:
            item_sn = str(comp.get('item_sn') or '').strip()
            if not item_sn:
                continue
            try:
                if item_sn in component_query_cache:
                    item_query = component_query_cache[item_sn]
                else:
                    bind_3074_target_page(tela3074, nav.ensure_3074())
                    item_query = tela3074.consultar(item_sn)
                    component_query_cache[item_sn] = item_query
                scoped = temporal3074.pcbas_do_item_ate_a_falha(
                    item_query.get('rows') or [], anchor_time, current_pcba_sn=query)
                previous = [r['pcba_sn'] for r in scoped['previous_pcbas']]
                verified = scoped['current_pcba_confirmed'] and not _has_partial_3074_page(item_query)
                failure_component_usage.append({
                    'item_sn': item_sn, 'item_type': comp.get('item_type') or '',
                    'known_use_count': len(scoped['associations_until_defect']) if verified else None,
                    'reuse_count': len(previous) if verified else None,
                    'is_reused': bool(previous) if verified else None,
                    'previous_pcbas': previous if verified else [],
                    'current_pcba_confirmed': scoped['current_pcba_confirmed'],
                    'bind_time_utc': comp.get('bind_time_utc'),
                    'unbind_time_utc': comp.get('unbind_time_utc'),
                    'query': item_query,
                })
                if verified:
                    for pc in previous:
                        if pc not in historical_pcbas:
                            historical_pcbas.append(pc)
            except Exception as exc:
                failure_component_usage.append({
                    'item_sn': item_sn, 'item_type': comp.get('item_type') or '',
                    'known_use_count': None, 'reuse_count': None,
                    'is_reused': None, 'previous_pcbas': [],
                    'error': f'{type(exc).__name__}: {exc}',
                })
                warnings.append(f'3074 material na ultima falha {item_sn}: {type(exc).__name__}: {exc}')
        # Material SNs with historical N/ambiguous bindings must not disappear
        # merely because latest 2114 has no Defect Time or the PCBA has no Y.
        # Probe a bounded subset in its OWN audit category; never claim a
        # historical component caused the last failure.
        if mounting_views is not None:
            # Always examine every distinct component in the *last recorded
            # PCBA batch* first. The old global cap of eight was excluding
            # valid parts from the operator's last-assembly investigation.
            # Keep a separate small audit budget for older, unrelated cycles.
            recorded = mounting_views.get('last_recorded') or {}
            individual = mounting_views.get('last_individual_links') or {}
            # Some 3074 PCBA queries contain only component rows, with NO
            # self-PCBA Batch Id.  Keep the latest individually observed links
            # as a separate historical reference; never promote them into a
            # proven current mounting or a proven full PCBA bill of materials.
            latest = (recorded if recorded.get('status') == 'historical_batch_observed'
                      else individual if selection['state'] not in (
                          'current_new_cycle', 'current_same_cycle', 'current_cycle_unanchored')
                          and individual.get('status') == 'last_individual_links_observed'
                      else recorded)
            latest_items = latest.get('components') or []
            audited_latest, _ = select_unexamined_3074_materials(
                latest_items, [], limit=len(latest_items))
            older_audit, audit_total = select_unexamined_3074_materials(
                raw_components, [*component_query_cache.keys(),
                                 *(x.get('item_sn') for x in audited_latest)], limit=8)
            audit_candidates = [*audited_latest, *older_audit]
            audit_total += len(audited_latest)
            audit_results = []
            for index, comp in enumerate(audit_candidates, 1):
                material_sn = str(comp.get('item_sn') or '').strip()
                result = {
                    'item_sn': material_sn,
                    'item_type': str(comp.get('item_type') or ''),
                    'scope': '3074_HISTORY_NOT_ASSIGNED_TO_FAILURE',
                    'status': 'UNVERIFIED',
                    'is_reused': None,
                    'known_pcbas': [],
                    'other_pcbas': [],
                    'known_use_count_min': None,
                }
                try:
                    if line_callback:
                        line_callback('3074', min(74, 55 + int(15*index/max(1, len(audit_candidates)))),
                                      f'Historico 3074 {index}/{len(audit_candidates)} · {material_sn}')
                    if material_sn in component_query_cache:
                        item_query = component_query_cache[material_sn]
                    else:
                        bind_3074_target_page(tela3074, nav.ensure_3074())
                        item_query = tela3074.consultar(material_sn)
                        component_query_cache[material_sn] = item_query
                    timeline = temporal3074.historico_completo_pcbas_do_item(
                        item_query.get('rows') or [])
                    all_links = timeline.get('associations') or []
                    known = list(dict.fromkeys(
                        str(row.get('pcba_sn') or '').strip()
                        for row in all_links if row.get('pcba_sn')))
                    current_link = query in known
                    others = [pcba for pcba in known if pcba != query]
                    partial = _has_partial_3074_page(item_query)
                    result.update(
                        known_pcbas=known, other_pcbas=others,
                        known_use_count_min=len(known),
                        source_partial=partial,
                        current_pcba_link_proven=current_link,
                    )
                    if current_link and others:
                        result.update(status='REUSE_PROVEN_OTHER_PCBA',
                                      is_reused=True)
                        # Bound any historical 2114 context to PCBAs proven by
                        # THIS material query. Never traverse an unrelated PCBA
                        # merely because it appeared on the board's raw grid.
                        for previous in others:
                            if previous not in historical_pcbas and len(historical_pcbas) < 25:
                                historical_pcbas.append(previous)
                            elif previous not in historical_pcbas:
                                result['history_2114_coverage'] = 'partial_limit_25'
                    elif current_link and not partial:
                        result.update(status='NO_OTHER_PCBA_IN_COMPLETE_COVERAGE',
                                      is_reused=False)
                    else:
                        result['status'] = ('PARTIAL_MATERIAL_QUERY' if partial
                                            else 'CURRENT_PCBA_NOT_CONFIRMED')
                except Exception as exc:
                    result['status'] = 'MATERIAL_QUERY_ERROR'
                    result['error_kind'] = type(exc).__name__
                    warnings.append(
                        f'3074 historical Material SN {material_sn}: {type(exc).__name__}')
                audit_results.append(result)
            mounting_views['historical_material_reuse'] = audit_results
            mounting_views['historical_probe_total'] = audit_total
            mounting_views['historical_probe_remaining'] = max(
                0, audit_total-len(audit_results))
            latest_ids = {str(x.get('item_sn') or '').strip().upper()
                          for x in latest_items}
            latest_usage = [x for x in audit_results
                            if str(x.get('item_sn') or '').strip().upper() in latest_ids]
            latest['component_usage'] = latest_usage
            latest['reused_components'] = [x for x in latest_usage
                                           if x.get('is_reused') is True]
            latest['incomplete_count'] = len(latest_ids)-sum(
                x.get('is_reused') is not None for x in latest_usage)
            latest['reused_count'] = (len(latest['reused_components'])
                                      if latest_ids and latest['incomplete_count'] == 0
                                      else None)

        # First query 2114 once per PCBA: current board and historical boards
        # reached through ONLY the selected material subset.
        for pc in historical_pcbas:
            if pc in seen or not pc:
                continue
            seen.add(pc)
            try:
                # Switch back to OPC: the previous material query used Home/3074.
                nav.ensure_2114()
                rr = tela2114.consultar(pc)
                histories.append({"pcba_sn": pc, "status": "COMPLETE", "result": rr, "error": None})
            except Exception as exc:
                histories.append({"pcba_sn": pc, "status": "ERROR", "result": None,
                                  "error": f"{type(exc).__name__}: {exc}"})
        all_hist_rows = []
        for h in histories:
            rr = h.get("result") or {}
            for row in rr.get("rows") or []:
                item = dict(row); item["PCBA Consultada"] = h.get("pcba_sn")
                all_hist_rows.append(item)
        repair_n = sum(1 for r in all_hist_rows if str(r.get("Repair Status") or "").strip().upper() == "N")
        repair_y = sum(1 for r in all_hist_rows if str(r.get("Repair Status") or "").strip().upper() == "Y")

        # Structure current vs previous PCBA failures and relate historical PCBAs
        # from reused components to the current failure. The relation is evidence
        # only (same code/family/different), never an automatic root cause.
        previous_failures_2114 = list(sel.get("prior_histories") or [])
        for hist in previous_failures_2114:
            hist["relation"] = correlacao_mod.comparar_falhas((current_failure_2114 or {}).get("Defect Code", ""), (current_failure_2114 or {}).get("Defect Description", ""), hist.get("Defect Code", ""), hist.get("Defect Description", "")).get("relation") if current_failure_2114 else "SEM_FALHA_ATUAL"
        history_by_pcba = {}
        for h in histories:
            if h.get("status") == "COMPLETE":
                history_by_pcba[h.get("pcba_sn")] = list(((h.get("result") or {}).get("rows") or []))
        # Attach facts about the previous PCBAs of audited historical
        # components WITHOUT merging them into the mounting-specific alert
        # model. Missing 2114 time cannot establish causality or exact order.
        if mounting_views is not None:
            for audit in mounting_views.get('historical_material_reuse') or []:
                candidate_rows = []
                for previous in audit.get('other_pcbas') or []:
                    source_rows = history_by_pcba.get(previous)
                    if source_rows is None:
                        candidate_rows.append({
                            'pcba_sn': previous, 'status': 'NOT_COLLECTED',
                            'failures': [],
                        })
                        continue
                    failures = []
                    for record in source_rows:
                        comparison = correlacao_mod.comparar_falhas(
                            (current_failure_2114 or {}).get('Defect Code', ''),
                            (current_failure_2114 or {}).get('Defect Description', ''),
                            record.get('Defect Code', ''),
                            record.get('Defect Description', ''))
                        failures.append({
                            'defect_code': record.get('Defect Code'),
                            'defect_desc': record.get('Defect Description'),
                            'defect_time': record.get('Defect Time'),
                            'hist_seq': record.get('Defect Hist Seq'),
                            'defect_type': record.get('Defect Type'),
                            'repair_status': record.get('Repair Status'),
                            'relation_to_board_reference': comparison.get('relation'),
                            # This is only a comparison of known records,
                            # not proof of the material's presence at failure.
                            'proof_level': 'SOURCE_COMPARISON_NO_TEMPORAL_ATTRIBUTION',
                        })
                    candidate_rows.append({
                        'pcba_sn': previous, 'status': 'COMPLETE',
                        'failures': failures,
                    })
                audit['previous_pcba_failures_2114'] = candidate_rows

        material_investigation = None
        if detected_type == "MATERIAL_SN":
            temporal = temporal3074.falhas_durante_vinculos_do_material(
                [c for c in material_cycles if c["pcba_sn"] in historical_pcbas], history_by_pcba)
            recurrence = []
            confirmed = temporal["proven"]
            for index, newer in enumerate(confirmed):
                for older in confirmed[:index]:
                    if older["pcba_sn"] == newer["pcba_sn"]:
                        continue
                    rel = correlacao_mod.comparar_falhas(
                        newer["history"].get("Defect Code", ""), newer["history"].get("Defect Description", ""),
                        older["history"].get("Defect Code", ""), older["history"].get("Defect Description", ""))
                    if rel.get("relation") in ("MESMA_FALHA", "FALHA_SIMILAR"):
                        recurrence.append({"relation": rel["relation"], "reason": rel.get("reason"),
                                           "severity": "high" if rel["relation"] == "MESMA_FALHA" else "medium",
                                           "earlier": older, "later": newer,
                                           "message": "recorrência compatível associada ao material; causalidade não comprovada"})
            material_investigation = {
                "query_material_sn": query,
                "source_view": "3074",
                "observed_cycles": material_cycles,
                "known_use_count": sum(1 for c in material_cycles if c["bind_time_utc"]),
                "distinct_pcba_count": related_pcbas_total,
                "investigated_pcba_count": len(historical_pcbas),
                "omitted_pcba_count": related_pcbas_total-len(historical_pcbas),
                "active_pcbas": list(dict.fromkeys(c["pcba_sn"] for c in material_cycles
                    if c["iss_status_now"] == "Y" and c["bind_time_utc"] and not c["unbind_time_utc"])),
                "failure_links": temporal,
                "recurrences": recurrence,
                "coverage": "partial" if _has_partial_3074_page(r3074) or related_pcbas_total > len(historical_pcbas) or
                    temporal["candidates"] or any(h.get("status") != "COMPLETE" for h in histories[1:]) else "observed",
            }
        reused_components = []
        for comp in component_usage:
            if not comp.get("is_reused"):
                continue
            evidence = []
            strongest = "SEM_HISTORICO"
            for old_pcba in comp.get("previous_pcbas") or []:
                old_rows = history_by_pcba.get(old_pcba) or []
                rels = []
                for hist in old_rows:
                    if current_failure_2114 and not is_new_cycle and not current_without_2114_anchor:
                        cmp = correlacao_mod.comparar_falhas(
                            current_failure_2114.get("Defect Code", ""), current_failure_2114.get("Defect Description", ""),
                            hist.get("Defect Code", ""), hist.get("Defect Description", ""))
                        rel = cmp.get("relation") or "FALHA_DIFERENTE"
                        reason = cmp.get("reason") or ""
                    else:
                        rel, reason = "SEM_FALHA_ATUAL", "Falha atual da PCBA não confirmada na 2114"
                    rels.append(rel)
                    evidence.append({"pcba_sn":old_pcba,"relation":rel,"reason":reason,"history":hist})
                if "MESMA_FALHA" in rels:
                    strongest = "MESMA_FALHA"
                elif strongest != "MESMA_FALHA" and "FALHA_SIMILAR" in rels:
                    strongest = "FALHA_SIMILAR"
                elif strongest not in ("MESMA_FALHA","FALHA_SIMILAR") and rels:
                    strongest = "FALHA_DIFERENTE"
            reused_components.append({
                "item_sn":comp.get("item_sn"),"item_type":comp.get("item_type"),
                "known_use_count":comp.get("known_use_count"),"reuse_count":comp.get("reuse_count"),
                "previous_pcbas":comp.get("previous_pcbas") or [],"relation_to_current_failure":"SEM_FALHA_ATUAL" if is_new_cycle or current_without_2114_anchor else strongest,
                "previous_pcba_evidence":evidence,"error":comp.get("error"),
            })
        failure_reused_components = []
        for comp in failure_component_usage:
            if comp.get('is_reused') is not True:
                continue
            proof = []
            for old_pcba in comp['previous_pcbas']:
                for hist in history_by_pcba.get(old_pcba) or []:
                    comparison = correlacao_mod.comparar_falhas(
                        (current_failure_2114 or {}).get('Defect Code', ''),
                        (current_failure_2114 or {}).get('Defect Description', ''),
                        hist.get('Defect Code', ''), hist.get('Defect Description', ''))
                    proof.append({'pcba_sn': old_pcba, 'history': hist,
                                  'relation': comparison.get('relation') or 'SEM_HISTORICO'})
            failure_reused_components.append({
                'item_sn': comp['item_sn'], 'item_type': comp['item_type'],
                'known_use_count': comp['known_use_count'],
                'reuse_count': comp['reuse_count'],
                'previous_pcbas': comp['previous_pcbas'],
                'previous_pcba_evidence': proof,
            })
        mounting_views = attach_independent_mounting_evidence(
            mounting_views,
            selection['state'] if mounting_views is not None else None,
            component_usage, reused_components,
            failure_component_usage, failure_reused_components)

        process_rows = []
        process_focus_rows = []
        process_post_test_rows = []
        process_passages = []
        process_focus_meta = []
        for p in process:
            rr = p.get("result") or {}
            for row in rr.get("rows") or []:
                item = dict(row); item["PCBA Consultada"] = p.get("pcba_sn")
                process_rows.append(item)
            for row in rr.get("focus_rows") or []:
                item = dict(row); item["PCBA Consultada"] = p.get("pcba_sn")
                process_focus_rows.append(item)
            for row in rr.get("post_test_rows") or []:
                item = dict(row); item["PCBA Consultada"] = p.get("pcba_sn")
                process_post_test_rows.append(item)
            for row in rr.get("process_passages") or []:
                item = dict(row); item["pcba_sn"] = p.get("pcba_sn"); item.update(operator_evidence(row.get("raw") or {}))
                process_passages.append(item)
            if rr.get("process_focus"):
                process_focus_meta.append({"pcba_sn": p.get("pcba_sn"), **dict(rr.get("process_focus") or {})})

        # Corroborate the 3074 binding operation with a completed 3022
        # Working Oper between the mounting and the anchored failure.
        # Never assume Current Oper is a completed station.
        for comp in component_usage:
            comp["station_3022_evidence"] = temporal3074.corroborar_posto_3022(
                comp, process_passages, query, anchor_time,
            ) if material_scope["status"] == "selected_at_latest_2114_candidate" else {
                "status": "unavailable", "reason": "no_verified_failure_anchor"
            }

        model = ""
        line = ""
        for h in histories:
            rr = h.get("result") or {}
            if rr.get("model"): model = rr.get("model"); break
        for r in rows3074:
            if not line and r.get("Line Id"): line = r.get("Line Id")
            if not model and r.get("Product Model"): model = r.get("Product Model")

        return {
            "version": "0.5.23-individual",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "query_sn": query, "sn": query,
            "detected_type": detected_type,
            "detected_type_basis": target_classification["basis"],
            "line": line,
            "product_model": model,
            "shift_2114": shift,
            "summary": {
                "3074_rows": len(rows3074) if r3074 is not None else None,
                "serialized_components": len(components) if r3074 is not None else None,
                "raw_historical_component_candidates": len(raw_components) if r3074 is not None else None,
                "related_pcbas": len(historical_pcbas),
                "related_pcbas_total": related_pcbas_total,
                "reused_components": len(reused_components) if r3074 is not None else None,
                "pcba_previous_failures": len(previous_failures_2114),
                "2114_histories": len(all_hist_rows),
                "repair_n": repair_n,
                "repair_y": repair_y,
                "3022_events": len(process_rows) if any(p["status"] == "COMPLETE" for p in process) else None,
                "3022_focus_events": len(process_focus_rows),
                "3022_post_test_events": len(process_post_test_rows),
                "3022_process_passages": len(process_passages),
            },
            "trace_3074": {
                # Query success is independent of whether temporal forensics
                # could classify a reused material. Without this, a successful
                # grid with zero proven reuse was displayed as "not collected".
                "status": "error" if source3074_error else ("partial" if _has_partial_3074_page(r3074) or
                    any(c.get('error') or c.get('is_reused') is None or _has_partial_3074_page(c.get('query'))
                        for c in component_usage + failure_component_usage) else "complete"),
                "error": source3074_error,
                "query_stage": source3074_stage if source3074_error else None,
                "query_row_count": len(rows3074) if r3074 is not None else None,
                "query_no_data_confirmed": r3074.get("no_data") is True if r3074 else False,
                "query": r3074,
                "components": components,
                "candidate_components": candidate_components,
                "material_selection": material_scope,
                "component_usage": component_usage,
                "reused_components": reused_components,
                "mounting_views": mounting_views,
                "related_pcbas": historical_pcbas,
            },
            "material_investigation": material_investigation,
            "trace_2114": {
                "status": ("partial" if any(h["status"] != "COMPLETE" for h in histories)
                           and any(h["status"] == "COMPLETE" for h in histories)
                           else "error" if any(h["status"] != "COMPLETE" for h in histories)
                           else "complete" if histories else "not_collected"),
                "pcbas": histories, "rows": all_hist_rows,
                "current_failure": current_failure_2114,
                "previous_failures": previous_failures_2114 if any(h["pcba_sn"] == query and h["status"] == "COMPLETE" for h in histories) else None,
            },
            "trace_3022": {
                "pcbas": process,
                "rows": process_rows,
                "focus_rows": process_focus_rows,
                "post_test_rows": process_post_test_rows,
                "process_passages": process_passages if any(p["status"] == "COMPLETE" for p in process) else None,
                "operator_evidence": [{**operator_evidence(row), "pcba_sn": row.get("PCBA Consultada")} for row in process_rows if operator_evidence(row)["operator_fields"]],
                "focus_meta": process_focus_meta,
                "default_scope": "MONTAGEM_TESTE_ATE_A5700",
            },
            "warnings": warnings,
        }
    finally:
        browser.disconnect()

def regenerate_v016_excel(engine_dir: Path, integrated_payload: Dict[str, Any], work_dir: str | Path) -> str:
    """Generate the approved V0.16 workbook from an integrated payload without MES access."""
    import subprocess
    import tempfile
    import time

    engine_dir = Path(engine_dir).resolve()
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir = engine_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    before = {p.resolve() for p in output_dir.glob("3028_3074_2114_ANALISE_V016_*.xlsx")}
    started = time.time()
    tmp = work_dir / f"integrated_for_export_{int(started)}.json"
    tmp.write_text(json.dumps(integrated_payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    try:
        proc = subprocess.run(
            [sys.executable, str(engine_dir / "main.py"), "report-v016-json", str(tmp)],
            cwd=str(engine_dir), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            raise RuntimeError((proc.stdout or "") + "\n" + (proc.stderr or ""))
        candidates = []
        for p in output_dir.glob("3028_3074_2114_ANALISE_V016_*.xlsx"):
            if p.resolve() not in before and p.stat().st_mtime >= started - 2:
                candidates.append(p)
        if not candidates:
            matches = sorted(output_dir.glob("3028_3074_2114_ANALISE_V016_*.xlsx"), key=lambda x: x.stat().st_mtime, reverse=True)
            if matches and matches[0].stat().st_mtime >= started - 2:
                candidates = [matches[0]]
        if not candidates:
            raise RuntimeError("Relatorio V0.16 nao foi localizado apos regeneracao")
        return str(max(candidates, key=lambda x: x.stat().st_mtime))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _insight_json_safe(value):
    """Convert validated V0.16 analysis objects into API-safe JSON without losing evidence rows."""
    if isinstance(value, dict):
        return {str(k): _insight_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_insight_json_safe(v) for v in value]
    if isinstance(value, set):
        return sorted(_insight_json_safe(v) for v in value)
    return value


def build_trace_insights(engine_dir: Path, integrated_payload: Dict[str, Any], line: str | None = None) -> Dict[str, Any]:
    """Build dashboard + drill-downs by reusing the approved V0.16 correlation logic.

    No new MES interpretation is invented here.  The same _build_views and
    _build_indicators_v016 used by the approved Excel are the source of truth.
    """
    engine_dir = Path(engine_dir).resolve()
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))
    rel15 = importlib.import_module("reports.relatorio_v015")
    rel16 = importlib.import_module("reports.relatorio_v016")
    trace_3074 = (integrated_payload or {}).get("trace_3074") or {}
    trace_2114 = (integrated_payload or {}).get("trace_2114") or {}
    views = rel15._build_views(trace_3074, trace_2114)

    target = str(line or "").strip()
    if target:
        fv = {}
        for key, val in views.items():
            if isinstance(val, list) and key in {"analise_rows","materiais","reusos","hist_pcba_rows","hist_material_rows","material_summary_rows"}:
                fv[key] = [r for r in val if str((r or {}).get("Linha") or "").strip() == target]
            else:
                fv[key] = val
        views = fv

    ind = rel16._build_indicators_v016(views)
    pcba_rows = list(ind.get("pcba_rows") or [])
    material_rows = list(views.get("material_summary_rows") or [])
    hist_material_rows = list(views.get("hist_material_rows") or [])
    hist_pcba_rows = list(views.get("hist_pcba_rows") or [])

    # Explain recurring 0/0/unknown board KPIs without guessing a physical
    # mounting from component links. An extraction can be page-complete while
    # the grid contains no own-PCBA mounting or an unmatchable defect clock.
    raw_items=[item for item in trace_3074.get('items') or [] if isinstance(item,dict)]
    if target:
        raw_items=[item for item in raw_items if any(
            str((trace.get('defect') or {}).get('line') or
                (trace.get('defect') or {}).get('line_id') or '')==target
            for trace in item.get('defect_traces') or [])]
    own_rows_by_pcba={}
    for item in raw_items:
        board=str(item.get('pcba_sn') or '').strip()
        own_rows_by_pcba[board]=[row for row in ((item.get('base_query') or {}).get('rows') or [])
            if isinstance(row,dict) and str(row.get('Barcode') or '').strip()==board and
            (str(row.get('Aut Cmf1') or '').strip().upper()=='PCBA' or
             'pcba' in str(row.get('Sn Type') or '').lower())]
    classified=sum(bool(int(row.get('_pcba_use_index') or 0)) for row in pcba_rows)
    proof_diagnostics={
        'raw_pcbas_observed':len(own_rows_by_pcba),
        'raw_pcbas_with_self_rows':sum(bool(rows) for rows in own_rows_by_pcba.values()),
        'raw_pcbas_missing_self_rows':sum(not rows for rows in own_rows_by_pcba.values()),
        'pcba_occurrences_analysed':len(pcba_rows),
        'pcba_occurrences_classified':classified,
        'pcba_occurrences_without_temporal_use_proof':len(pcba_rows)-classified,
    }

    def iv(v):
        try: return int(v or 0)
        except Exception: return 0
    def pcba_row(r):
        return {k:r.get(k) for k in [
            "Linha","Modelo","PCBA","Defect Time","Defect Code","Defect Desc",
            "Uso da PCBA na falha","Usos conhecidos da PCBA","Reusos anteriores da PCBA",
            "Falhas registradas 2114","Falhas anteriores 2114","Mesma falha anterior",
            "Mesma família anterior","Falhas diferentes anteriores","Situação da PCBA",
            "Repair Status atual","Defect Type atual","Situação reparo atual","Hist Seq atual",
            "Materiais na falha","Materiais 2º+ uso","_pcba_use_index"
        ]}
    def mat_row(r):
        out={k:r.get(k) for k in [
            "Linha","Modelo","PCBA atual","Defect Time atual","Defect Code atual","Defect Desc atual",
            "Tipo material","Material SN","Uso material na falha","Reusos anteriores material",
            "Usos conhecidos material","Reusos conhecidos material","PCBAs desvinculadas únicas",
            "PCBAs com mesma falha","PCBAs com mesma família","PCBAs com falha diferente",
            "PCBAs sem histórico de falha","Falhas 2114 nas desvinculadas","Evidência histórica"
        ]}
        summaries=list(r.get("_pcba_summaries") or [])
        out["PCBAs desvinculadas"]=" | ".join(str(x.get("pcba") or "") for x in summaries if x.get("pcba"))
        out["PCBAs desvinculadas com mesma falha"]=" | ".join(str(x.get("pcba") or "") for x in summaries if x.get("relation")=="MESMA_FALHA" and x.get("pcba"))
        out["PCBAs desvinculadas com mesma família"]=" | ".join(str(x.get("pcba") or "") for x in summaries if x.get("relation")=="FALHA_SIMILAR" and x.get("pcba"))
        return out
    def corr_row(r):
        return {k:r.get(k) for k in [
            "Linha","Modelo","PCBA atual","Defect Time atual","Defect Code atual","Defect Desc atual",
            "Tipo material","Material SN","Uso material na falha","PCBA desvinculada","Estado vínculo atual",
            "Ordem de uso anterior","Falhas 2114 desta PCBA","Classificação desta PCBA",
            "Hist Seq","Defect Code antigo","Defect Description antigo","Defect Oper antigo",
            "Repair Status antigo","Defect Type antigo","Situação reparo antiga","Família falha antiga",
            "Relação desta ocorrência","Motivo da relação"
        ]}

    # Read-only evidence behind TIPOS_COMPONENTE, including non-reused items.
    # Keep physical rows; the UI deduplicates SN + type, never kit/part number.
    component_items = []
    for r in views.get("materiais", []):
        component_items.append({
            "Linha": r.get("Linha"), "Modelo": r.get("Modelo"),
            "PCBA atual": r.get("PCBA da falha"), "Material SN": r.get("Material SN"),
            "Tipo material": rel16._material_name(r.get("Tipo material")),
            "Defect Code atual": r.get("Defect Code"), "Defect Time atual": r.get("Defect Time"),
            "Reusos anteriores material": r.get("Reusos anteriores a falha"),
            "PCBAs desvinculadas": r.get("PCBAs antigas"),
        })

    # De-duplicate material summary rows by current context + Material SN.
    material_unique=[]; seen=set()
    for r in material_rows:
        key=(r.get("Linha"),r.get("PCBA atual"),r.get("Defect Code atual"),r.get("Defect Time atual"),r.get("Material SN"))
        if key in seen: continue
        seen.add(key); material_unique.append(r)

    pcba_second=[r for r in pcba_rows if iv(r.get("_pcba_use_index"))==2]
    pcba_multi=[r for r in pcba_rows if iv(r.get("_pcba_use_index"))>=3]
    pcba_prior=[r for r in pcba_rows if iv(r.get("_pcba_use_index"))>=2 and iv(r.get("Falhas anteriores 2114"))>0]
    pcba_same=[r for r in pcba_rows if iv(r.get("Mesma falha anterior"))>0]
    pcba_family=[r for r in pcba_rows if iv(r.get("Mesma família anterior"))>0]
    pcba_second_same=[r for r in pcba_second if iv(r.get("Mesma falha anterior"))>0]
    pcba_second_family=[r for r in pcba_second if iv(r.get("Mesma família anterior"))>0]

    mat_second=[r for r in material_unique if iv(r.get("Reusos anteriores material"))==1]
    mat_multi=[r for r in material_unique if iv(r.get("Reusos anteriores material"))>=2]
    mat_old=[r for r in material_unique if iv(r.get("Falhas 2114 nas desvinculadas"))>0]
    mat_same=[r for r in material_unique if iv(r.get("PCBAs com mesma falha"))>0]
    mat_family=[r for r in material_unique if iv(r.get("PCBAs com mesma família"))>0]
    corr_same=[r for r in hist_material_rows if str(r.get("Classificação desta PCBA") or "") == "MESMA FALHA"]
    corr_family=[r for r in hist_material_rows if str(r.get("Classificação desta PCBA") or "") == "MESMA FAMÍLIA"]

    # Rates are derived only from the validated V0.16 counts above.  They are
    # line-scoped and meant for prioritization, never for mixing operational KPIs.
    pmap=dict(ind.get("pcba_kpis") or [])
    mmap=dict(ind.get("material_kpis") or [])
    omap=dict(ind.get("overview_kpis") or [])
    def pct(num, den):
        try:
            return round((float(num or 0) / float(den or 0)) * 100.0, 1) if float(den or 0) else 0.0
        except Exception:
            return 0.0
    reused_pcba=iv(pmap.get("PCBA em 2º uso"))+iv(pmap.get("PCBA em 3º+ uso"))
    unique_pcba=iv(omap.get("PCBAs únicas com falha"))
    reused_mat=iv(mmap.get("Materiais únicos 2º+ uso"))
    total_mat=iv(omap.get("Materiais únicos presentes"))
    rate_kpis=[
        ("% PCBAs atuais em 2º+ uso", pct(reused_pcba, unique_pcba)),
        ("% PCBAs reutilizadas com falha anterior", pct(pmap.get("PCBAs 2º+ uso com falha anterior"), reused_pcba)),
        ("% PCBAs em 2º uso que repetiram mesma falha", pct(len(pcba_second_same), len(pcba_second))),
        ("% materiais presentes que são 2º+ uso", pct(reused_mat, total_mat)),
        ("% materiais reutilizados com falha anterior", pct(mmap.get("Reuso COM falha em PCBA desvinculada"), reused_mat)),
        ("% materiais reutilizados com mesma falha", pct(mmap.get("Reuso com a MESMA falha"), reused_mat)),
        ("% materiais reutilizados com mesma família", pct(mmap.get("Reuso com falha da MESMA família"), reused_mat)),
    ]

    return _insight_json_safe({
        "schema":"ames-insights-v1",
        "proof_diagnostics":proof_diagnostics,
        "classifier_version":importlib.import_module("core.failure_taxonomy").configuration()["version"],
        "line":target or None,
        "overview_kpis":ind.get("overview_kpis") or [],
        "pcba_kpis":list(ind.get("pcba_kpis") or []) + [
            ("PCBAs em 2º uso com mesma falha anterior", len(pcba_second_same)),
            ("PCBAs em 2º uso com mesma família anterior", len(pcba_second_family)),
        ],
        "material_kpis":ind.get("material_kpis") or [],
        "correlation_kpis":ind.get("correlation_kpis") or [],
        "rate_kpis":rate_kpis,
        "component_types":ind.get("component_types") or [],
        "current_repair_states":ind.get("current_repair_states") or [],
        "families":ind.get("families") or [],
        "defect_types":ind.get("defect_types") or [],
        "drilldowns":{
            "pcba_second_use":[pcba_row(r) for r in pcba_second],
            "pcba_3plus_use":[pcba_row(r) for r in pcba_multi],
            "pcba_reused_with_prior_failure":[pcba_row(r) for r in pcba_prior],
            "pcba_same_failure":[pcba_row(r) for r in pcba_same],
            "pcba_same_family":[pcba_row(r) for r in pcba_family],
            "pcba_second_use_same_failure":[pcba_row(r) for r in pcba_second_same],
            "pcba_second_use_same_family":[pcba_row(r) for r in pcba_second_family],
            "material_second_use":[mat_row(r) for r in mat_second],
            "material_3plus_use":[mat_row(r) for r in mat_multi],
            "material_with_old_failure":[mat_row(r) for r in mat_old],
            "material_same_failure":[mat_row(r) for r in mat_same],
            "material_same_family":[mat_row(r) for r in mat_family],
            "correlation_same_failure":[corr_row(r) for r in corr_same],
            "correlation_same_family":[corr_row(r) for r in corr_family],
            "pcba_analysis":[pcba_row(r) for r in pcba_rows],
            "material_analysis":[mat_row(r) for r in material_unique],
            "component_type_items":component_items,
            "material_history":[corr_row(r) for r in hist_material_rows],
            "pcba_history":hist_pcba_rows,
        }
    })
