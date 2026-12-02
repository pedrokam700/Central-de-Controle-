"""Canonical entrypoint with the proven R11 3022 batch contract enabled.

This file deliberately wraps agent.py instead of rewriting the validated 3028
collector/scheduler. R12 factory validation remains mandatory before promotion.
"""
from __future__ import annotations

import argparse
import json
import source_capture
import time
from urllib.parse import urlparse

import agent as a
import canonical
import process_r11
import preflight
import network_watch
import partial_retry
import trace_auto_resume
from engine_bridge import summarize_3074_capture

process_r11.patch_store(a.STORE)

NETWORK_GUARDIAN = network_watch.NetworkGuardian(
    host=a.CONFIG.get("ames_host", "172.29.185.215"),
    port=int(a.CONFIG.get("ames_port", 80)),
    expected_ssid=a.CONFIG.get("ames_wifi_profile", "TAXXX_5G"),
    log_path=a.DATA_DIR / "network_health.jsonl",
)


def _process_support():
    return process_r11.engine_support(a.ENGINE_DIR or a.discover_engine(a.CONFIG,a.BASE_DIR))


def _source_stage(value):
    raw=str(value or "").strip().lower()
    if raw in {"complete","completed","done","ok","collected"}:return "done"
    if raw in {"partial","partially_complete"}:return "partial"
    if raw in {"error","failed","unavailable","timeout","timed_out"}:return "error"
    if raw in {"not_run","not_collected","pending",""}:return "not_run"
    # Unknown source statuses are not a certificate of complete extraction.
    return "partial"

def _aggregate_stage(results, source):
    states=[]
    for item in (results or {}).values():
        if item.get("skipped"):continue
        payload=item.get(source) or {}
        # 3074 is certified by summarize_3074_capture(source_status).
        # Its raw result intentionally has no top-level "status". Ignoring
        # source_status mislabeled EVERY successful 3074 job as "not_run" and
        # caused the aggregate to stay PARTIAL even with proven full paging.
        if source in {"3074","2114"}:
            raw=payload.get("source_status") or payload.get("status")
        else:
            raw=payload.get("status") or payload.get("source_status")
        state='preserved' if source in (item.get('preserved_sources') or []) else _source_stage(raw)
        states.append(state)
    if not states:return "not_run"
    if all(x=="preserved" for x in states):return "preserved"
    if all(x=="error" for x in states):return "error"
    if any(x in {"error","partial","not_run"} for x in states):return "partial"
    return "done"


def _trace_recovery(results, expected, cfg, stages):
    targets = cfg.get('snapshot_targets') or {}
    pending = {}
    fields = {'3022': ('requested', 'processed'), '3012': ('target_count', 'completed')}
    for source in expected:
        if stages.get(source) in ('done', 'preserved'):
            continue
        counts = []
        for line in targets:
            item = results.get(line) or {}
            if item.get('skipped') or source in (item.get('preserved_sources') or []):
                continue
            payload = item.get(source) or {}
            state = _source_stage(payload.get('source_status') or payload.get('status'))
            if state == 'done':
                continue
            keys = fields.get(source, ('requested_pcba_count', 'processed_pcba_count'))
            wanted, completed = (payload.get(k) for k in keys)
            counts.append(wanted - completed if type(wanted) is int and type(completed) is int
                          and wanted > completed >= 0 else None)
        pending[source] = sum(counts) if counts and all(v is not None for v in counts) else None
    return {'pending': pending, 'snapshot_targets': targets,
            'scope': {key: cfg.get(key) for key in ('lines','trace_mode','include_3012',
                       'defect_codes','max_failures','max_pcbas')}}


def _trace_snapshot_ids(cfg, require_current=False):
    """Resolve only explicit local revisions, before admission and again in queue.

    Never replace a requested period with the newest snapshot of a line. The
    original export already exists in mes_revisions and remains immutable.
    """
    lines=cfg.get('lines');targets=cfg.get('snapshot_targets')
    if not isinstance(lines,list) or not lines or any(line not in canonical.LINES for line in lines):
        raise ValueError('Explicit trace lines required')
    if not isinstance(targets,dict) or set(targets)!=set(lines):
        raise ValueError('Exact snapshot targets required; refresh Central/agent')
    ids={}
    with a.STORE.connect() as con:
        con.execute('BEGIN')
        source=con.execute("SELECT value FROM schema_meta WHERE key='ames_source_id'").fetchone()[0]
        for line in lines:
            t=targets[line]
            if not isinstance(t,dict) or t.get('source_id')!=source:
                raise ValueError('Trace source mismatch')
            sid=t.get('snapshot_id');revision=t.get('snapshot_revision')
            if not str(sid).isdigit() or int(sid)<1 or type(revision) is not int or revision<1:
                raise ValueError('Invalid trace snapshot/revision')
            row=con.execute('SELECT * FROM mes_revisions WHERE snapshot_id=? AND line=? AND revision=?',(int(sid),line,revision)).fetchone()
            if not row:raise ValueError('Trace revision unavailable')
            payload=json.loads(row['payload']);period=payload.get('summary',{}).get('period',{})
            if not period.get('start_at') or not period.get('end_at') or period!=t.get('period') or payload['content_hash']!=t.get('content_hash'):
                raise ValueError('Trace period/content mismatch')
            current=con.execute('''SELECT s.status,COALESCE(c.epoch,0) AS epoch FROM snapshots s
                LEFT JOIN mes_source_clock c ON c.snapshot_id=s.id WHERE s.id=? AND
                (EXISTS(SELECT 1 FROM line_metrics m WHERE m.snapshot_id=s.id AND m.line=?) OR
                 EXISTS(SELECT 1 FROM defect_observations d WHERE d.snapshot_id=s.id AND d.line=?))''',(int(sid),line,line)).fetchone()
            if not current or current['status']!='complete':raise ValueError('Trace snapshot/line unavailable')
            if require_current:
                latest=con.execute('SELECT MAX(revision) FROM mes_revisions WHERE snapshot_id=? AND line=?',(int(sid),line)).fetchone()[0]
                if latest!=revision or current['epoch']!=row['epoch']:
                    raise ValueError('Trace revision changed; reload the selected period')
            ids[line]=int(sid)
    return ids


def _rebase_trace_targets_at_execution(cfg, attempts=3):
    """Resolve an operator-selected 3028 snapshot *at MES job execution*.

    Admission and queue execution can be separated by SQLite writes from an
    earlier trace/repair. A browser-only refresh cannot close this interval.
    A changed revision is acceptable ONLY on the same workstation, line,
    3028 snapshot and operational period. Never retarget to a newer snapshot.
    The current-epoch validation is repeated a bounded number of times when
    a background evidence write races the canonical export. No MES access.
    """
    # Revalidate the admitted immutable revision before allowing a newer one.
    _trace_snapshot_ids(cfg)
    original=cfg.get('snapshot_targets') or {}
    lines=cfg.get('lines') or []
    last_error=None
    for _ in range(attempts):
        targets={}
        for line in lines:
            expected=original.get(line)
            if not isinstance(expected,dict):
                raise ValueError('Explicit trace snapshot target required')
            sid=int(expected.get('snapshot_id') or 0)
            if sid<=0:raise ValueError('Invalid trace snapshot ID')
            latest=canonical.export_revision(a.STORE,sid,line,a.trace_insights)
            period=latest.get('summary',{}).get('period')
            if (latest.get('source_id')!=expected.get('source_id') or
                latest.get('line_id')!=line or
                str(latest.get('snapshot_id'))!=str(sid) or
                period!=expected.get('period')):
                raise ValueError('Trace target identity changed; not retargeting')
            new_revision=latest.get('snapshot_revision')
            if type(new_revision) is not int or new_revision<int(expected.get('snapshot_revision') or 0):
                raise ValueError('Invalid or downgraded trace revision')
            targets[line]={**expected,'snapshot_revision':new_revision,
                           'content_hash':latest.get('content_hash')}
        candidate={**cfg,'snapshot_targets':targets}
        try:
            _trace_snapshot_ids(candidate,require_current=True)
        except ValueError as exc:
            if str(exc)!='Trace revision changed; reload the selected period':
                raise
            last_error=exc
            continue
        cfg['snapshot_targets']=targets
        return {line:int(targets[line]['snapshot_id']) for line in lines}
    raise last_error or ValueError('Trace revision could not be stabilized')


def _trace_overall_progress(mode, line_index, line_total, stage, stage_fraction=0, *, include_3012=True):
    """Monotonic *estimated work* progress across lines and source stages.

    Per-view requests have different costs, so this is an execution indicator,
    never proof of source coverage or a prediction of remaining time.
    """
    weights = {
        'full': {'3074': (0, .38), '2114': (.38, .67), '3022': (.67, .82), '3012': (.82, 1)},
        'reuse_only': {'3074': (0, .43), '2114': (.43, .76), '3012': (.76, 1)},
        'process_only': {'3022': (0, 1)},
        'history_only': {'3012': (0, 1)},
    }
    if not include_3012:
        # Do not reserve the final 18-24% for a source excluded from this run.
        weights['full'] = {'3074': (0, .46), '2114': (.46, .81), '3022': (.81, 1)}
        weights['reuse_only'] = {'3074': (0, .57), '2114': (.57, 1)}
    start, finish = weights.get(mode, {}).get(stage, (0, 0))
    fraction = min(1, max(0, float(stage_fraction or 0)))
    complete = (max(1, line_index) - 1 + start + (finish - start) * fraction) / max(1, line_total)
    return min(99, max(4, round(4 + 95 * complete)))


def _local_integrated_for_scope(snapshot_id, line, records):
    """Read previously collected MES evidence from this SAME line and scope.

    A snapshot can have multiple 3074 batches, including a different physical
    line. Looking only at the latest integrated_v016 may silently return the
    other line; discarding a previous batch on a narrower retry loses good
    evidence. The existing read-only reconciliation checks exact 3028 facts.
    """
    versions = a.STORE.snapshot_payload_history(snapshot_id, 'integrated_v016')
    if not versions or len(versions) > 512:
        return None
    from integrated_snapshot_history import recover_snapshot_line
    saved = [a.STORE.get_snapshot_payload_revision(
        snapshot_id, 'integrated_v016', int(row['revision'])) for row in versions]
    recovered, _ = recover_snapshot_line(saved, line, records)
    return recovered


def _run_deep_trace_job(job_id, cfg):
    mode=str(cfg.get("trace_mode") or "full").strip().lower()
    include_3012=(mode=='history_only' or
                  (mode in {'full','reuse_only'} and cfg.get('include_3012') is True))
    repair_partials=bool(cfg.get('repair_partials'))
    if mode not in {"full","process_only","reuse_only","history_only"}:
        raise ValueError("trace_mode invalido")
    support=_process_support()
    if mode in {"full","process_only"} and not support.get("ready"):
        raise RuntimeError("3022 em lote indisponivel neste motor: "+str(support))
    job=a._job_update(job_id,status="running",stage="3012" if mode=="history_only" else ("3022" if mode=="process_only" else "3074"),progress=4,started_at=a.utc_now(),
                      message="Preparando coleta seletiva",stage_progress={},live_events=[],partial_refresh=0,
                      scope={"trace_mode":mode,"include_3012":include_3012,
                             "repair_partials":repair_partials,"resumed_from_job":cfg.get('resumed_from_job')})
    a._persist_job(job)
    expected={'full':('3074','2114','3022'),'reuse_only':('3074','2114'),
              'process_only':('3022',),'history_only':()}[mode]
    if include_3012:expected=(*expected,'3012')
    ids={};results={};active=[]
    try:
        ids=_rebase_trace_targets_at_execution(cfg)
        job=a._job_update(job_id,scope={**job['scope'],'snapshot_ids':ids,
                      'lines':list(cfg.get('lines') or [])})
        a._persist_job(job)
        engine=a.ENGINE_DIR or a.discover_engine(a.CONFIG,a.BASE_DIR)
        if not engine and mode!="history_only":raise RuntimeError("Motor V0.16 nao encontrado")
        lines=a.normalize_lines(cfg.get("lines") or a.CONFIG.get("configured_lines") or [])
        codes=[str(x).strip() for x in (cfg.get("defect_codes") or []) if str(x).strip()]
        max_failures=max(0,int(cfg.get("max_failures") or 0));max_pcbas=max(0,int(cfg.get("max_pcbas") or 0))
        performance=str(cfg.get("performance") or a.CONFIG.get("performance") or "balanced").lower()
        active=[ln for ln in lines if ids.get(ln)];results={};shared_query_memo={};total=max(1,len(active))
        for idx,line in enumerate(active,1):
            sid=ids[line]
            records=a.STORE.base_rows(sid,line=line,limit=100000)
            records=a._select_trace_records(records,defect_codes=codes,max_failures=max_failures,max_pcbas=max_pcbas)
            if not records:
                results[line]={"snapshot_id":sid,"skipped":True,"reason":"Nenhuma falha no escopo selecionado"};continue
            unique=len({str(r.get("pcba_sn") or "").strip() for r in records if str(r.get("pcba_sn") or "").strip()})
            line_result={"snapshot_id":sid,"scope":{"records":len(records),"unique_pcbas":unique,"defect_codes":codes,"max_failures":max_failures,"max_pcbas":max_pcbas,"trace_mode":mode}}
            repair_plan=None
            seed_3074_items={}
            seed_3022_items={}
            seed_2114_items={}
            line_result['preserved_sources']=[]
            results[line]=line_result
            if repair_partials:
                scope_sns=list(dict.fromkeys(str(r.get('pcba_sn') or '').strip() for r in records))
                observed=partial_retry.load_captures(a.STORE,sid,line,target=cfg['snapshot_targets'][line])
                repair_plan=partial_retry.pending_pcbas(scope_sns,observed)
                seed_3074_items=partial_retry.verified_3074_items(observed,set(scope_sns))
                seed_3022_items=partial_retry.verified_3022_items(observed,set(scope_sns))
                seed_2114_items=partial_retry.verified_2114_items(observed)
                line_result['retry_plan']=repair_plan
                pending=repair_plan['pending']
                retry3074=set(pending['3074'])|set(pending['2114'])
                # A crash in the 3022 MES phase can leave confirmed raw rows
                # not yet correlated into SQLite. Replay their local phase
                # without re-querying the A-MES screen.
                locally_processed=partial_retry.locally_processed_3022(observed,seed_3022_items,records)
                retry3022=set(pending['3022'])|(set(seed_3022_items)-locally_processed)
                if '3022' in expected and not retry3022:
                    line_result['preserved_sources'].append('3022')
                records_reuse=[r for r in records if str(r.get('pcba_sn') or '').strip() in retry3074]
                records_process=[r for r in records if str(r.get('pcba_sn') or '').strip() in retry3022]
                job=a._job_update(job_id,message=f'{line}: recuperação parcial · 3074/2114 {len(retry3074)} PCBAs · 3022 {len(retry3022)} PCBAs · 3012 somente lacunas')
                a._persist_job(job)
            else:
                records_reuse=records_process=records
            previous_integrated=(_local_integrated_for_scope(sid,line,records)
                                 if repair_partials and mode in {'full','reuse_only','history_only'} else None)
            if repair_partials and not records_reuse:
                # Reuse the previously saved source for gap-only 3012 reads.
                # The independent 3022 retry must not replace 3074/2114.
                payload=previous_integrated
                if mode in {'full','reuse_only'}:
                    if payload:
                        for source in ('3074','2114'):
                            line_result[source]=payload.get('trace_'+source) or {}
                            if _source_stage(line_result[source].get('source_status') or line_result[source].get('status'))=='done':
                                line_result['preserved_sources'].append(source)
                    if not {'3074','2114'}.issubset(line_result['preserved_sources']):
                        line_result['preserved_sources']=[source for source in line_result['preserved_sources'] if source=='3022']
                        records_reuse=records
            last_persist=[0.0]
            partial_journal=source_capture.BoundedPartialJournal(
                a.STORE,target=cfg['snapshot_targets'][line],line=line,job_id=job_id)
            durable_journal=source_capture.DurablePCBAJournal(
                a.STORE,target=cfg['snapshot_targets'][line],line=line,job_id=job_id)
            def event(ev,_line=line,_idx=idx,_sid=sid):
                nonlocal job
                did_ingest=False;stage=str((ev or {}).get("stage") or "");kind=str((ev or {}).get("kind") or "")
                if stage=="3074" and kind=="pcba_result" and (ev or {}).get("item"):
                    try:a.STORE.ingest_material_reuse(_sid,{"items":[(ev or {}).get("item")]});did_ingest=True
                    except Exception:pass
                if stage=="3074" and kind=="result" and (ev or {}).get("result"):
                    try:a.STORE.ingest_material_reuse(_sid,(ev or {}).get("result") or {});did_ingest=True
                    except Exception:pass
                if stage=="2114" and kind=="pcba" and str((ev or {}).get("status"))=="COMPLETE":
                    state=(ev or {}).get("state") or {}
                    if state.get("result"):
                        try:a._attach_2114_to_current(_sid,{"pcbas":[{"pcba_sn":(ev or {}).get("pcba"),"status":"COMPLETE","result":state.get("result"),"error":None}]});did_ingest=True
                        except Exception:pass
                # Progress journaling is sparse and bounded. The MES collector
                # must continue if local storage has a transient error; report
                # the error rather than silently treating coverage as complete.
                try:
                    partial_journal.observe(ev)
                except Exception as journal_error:
                    print('[PARTIAL SOURCE JOURNAL]',type(journal_error).__name__,str(journal_error)[:180])
                try:
                    durable_journal.observe(ev)
                except Exception as journal_error:
                    print('[DURABLE PCBA JOURNAL]',type(journal_error).__name__,str(journal_error)[:180])
                # 3022 raw rows belong in the local SQLite source capture,
                # never in the public live job/console status payload.
                public_ev={k:v for k,v in (ev or {}).items() if k!='result'}
                job=a._job_live_event(job_id,public_ev,_line,_idx,total,_sid)
                if stage in {"3074","2114"}:
                    cur=int((ev or {}).get("current") or 0)
                    count=max(0,int((ev or {}).get("total") or 0))
                    if count:
                        job=a._job_update(job_id,progress=_trace_overall_progress(
                            mode,_idx,total,stage,cur/count,include_3012=include_3012))
                if stage=="3022":
                    cur=int((ev or {}).get("current") or 0);count=max(0,int((ev or {}).get("total") or 0))
                    pct=round(cur*100/count,1) if count else 0.0
                    sp=dict(job.get("stage_progress") or {})
                    phase=str((ev or {}).get("phase") or "mes")
                    qms=(ev or {}).get("query_ms")
                    detail=str((ev or {}).get("pcba") or "")
                    if qms is not None:detail += f" · {qms} ms"
                    sp["3022"]={"current":cur,"total":count,"percent":pct,"line_percent":pct,"line":_line,"line_index":_idx,"line_total":total,"detail":detail,"status":(ev or {}).get("status"),"phase":phase,"query_ms":qms}
                    job=a._job_update(job_id,stage="3022",stage_progress=sp,
                                      progress=_trace_overall_progress(mode,_idx,total,"3022",cur/count if count else 0,include_3012=include_3012),
                                      message=f"{_line}: 3022 · {phase} · {cur}/{count}")
                if did_ingest:job=a._job_update(job_id,partial_refresh=int(job.get("partial_refresh") or 0)+1)
                now=time.monotonic()
                if did_ingest or now-last_persist[0]>=1.0:a._persist_job(job);last_persist[0]=now
            def text(message,_line=line):
                nonlocal job
                msg=str(message)
                stage="2114" if msg.startswith("2114") else ("3022" if msg.startswith("3022") else "3074")
                job=a._job_update(job_id,stage=stage,message=f"{_line}: {msg}");a._persist_job(job)

            if mode in {"full","reuse_only"} and records_reuse:
                base_progress=_trace_overall_progress(mode,idx,total,"3074",include_3012=include_3012)
                job=a._job_update(job_id,stage="3074",progress=base_progress,message=f"{line}: 3074/2114 · {unique} PCBAs / {len(records)} ocorrencias")
                a._persist_job(job)
                # One trace execution owns the shared A-MES session across the
                # complete 3074→2114 interaction. Other MES jobs queue instead of
                # navigating another view while 2114 is still active.
                with a.MES.critical():
                    payload=a.run_deep_v016_records(engine,records_reuse,source_key=f"{cfg['snapshot_targets'][line]['source_id']}_{sid}_{line}",work_dir=a.DATA_DIR/"checkpoints",
                                                    line_callback=text,event_callback=event,max_pcbas=max_pcbas,
                                                    shared_query_memo=shared_query_memo,performance=performance,
                                                    seed_3074_items=seed_3074_items,seed_2114_items=seed_2114_items)
                if repair_partials:
                    if previous_integrated:
                        payload=partial_retry.merge_integrated(
                            previous_integrated,payload,summarize_3074_capture)
                enrich=a.enrich_snapshot_from_integrated(sid,payload)
                # Persist each source separately, even if a later stage fails.
                # This is a local-only raw journal tied to the ORIGINAL selected
                # snapshot/revision/period; jobs for other days cannot replace it.
                for source in ('3074','2114'):
                    raw=payload.get('trace_'+source)
                    if raw is not None:
                        source_capture.capture_source(a.STORE,target=cfg['snapshot_targets'][line],
                            line=line,job_id=job_id,view=source,result=raw,
                            status=(_source_stage(raw.get('source_status') or raw.get('status')) if isinstance(raw,dict) and _source_stage(raw.get('source_status') or raw.get('status')) in ('done','partial','error') else 'partial'))
                line_result.update({"enrichment":enrich,"3074":payload.get("trace_3074",{}),"2114":payload.get("trace_2114",{})})
                job=a._job_update(job_id,partial_refresh=int(job.get("partial_refresh") or 0)+1);a._persist_job(job)

            if mode in {"full","process_only"} and records_process:
                job=a._job_update(job_id,stage="3022",progress=_trace_overall_progress(mode,idx,total,"3022",include_3012=include_3012),
                                  message=f"{line}: 3022 · {unique} PCBAs")
                a._persist_job(job)
                p=process_r11.collect_and_persist(a.STORE,engine,records_process,snapshot_id=sid,line=line,max_pcbas=max_pcbas,
                                                  performance=performance,line_callback=lambda msg:text("3022 "+msg),event_callback=event,
                                                  seed_3022_items=seed_3022_items)
                line_result["3022"]=p
                if p is not None:
                    source_capture.capture_source(a.STORE,target=cfg['snapshot_targets'][line],
                        line=line,job_id=job_id,view='3022',result=p,status=(_source_stage(p.get('source_status') or p.get('status')) if isinstance(p,dict) and _source_stage(p.get('source_status') or p.get('status')) in ('done','partial','error') else 'partial'))
                job=a._job_update(job_id,partial_refresh=int(job.get("partial_refresh") or 0)+1);a._persist_job(job)

            if mode=="history_only":
                # The operator can fill missing historical hours using the
                # already-persisted 3074/2114 evidence: no repeat collection.
                payload=(previous_integrated if repair_partials else
                         _local_integrated_for_scope(sid,line,records))
                if not payload or not (payload.get("trace_3074") or payload.get("trace_2114")):
                    raise RuntimeError("Esta revisão ainda não possui 3074/2114 coletadas; execute Reuso primeiro")

            if include_3012:
                # 2114 histories commonly have no Defect Time. Query the mapped
                # Home 3012 screen for historical PCBAs *observed in this
                # exact 3074/2114 trace*, plus current 3028 PCBAs.
                # This independent, checkpointed stage uses existing per-SN cache
                # and never re-runs 3028, 3074 or 2114.
                import trace_3012_enrichment
                def progress_3012(current, count, sn, _line=line):
                    nonlocal job
                    sp=dict(job.get("stage_progress") or {})
                    stage_percent=round(current*100/count,1) if count else 0
                    sp["3012"]={"line":_line,"current":current,"total":count,
                                "percent":stage_percent,"line_percent":stage_percent,
                                "detail":sn}
                    job=a._job_update(job_id,stage="3012",
                                      progress=_trace_overall_progress(mode,idx,total,"3012",current/count if count else 0,include_3012=include_3012),
                                      message=f"{_line}: 3012 atual e histórica · {current}/{count}",stage_progress=sp)
                    a._persist_job(job)
                try:
                    collected_3012=trace_3012_enrichment.collect_historical_3012(
                        a,payload,records,job_id=job_id,line=line,progress=progress_3012)
                except Exception as exc:
                    collected_3012={"status":"error","source_status":"error",
                                    "warning":f"3012 indisponível: {type(exc).__name__}: {str(exc)[:180]}",
                                    "records_count":0}
                line_result["3012"]=collected_3012
                job=a._job_update(job_id,partial_refresh=int(job.get("partial_refresh") or 0)+1)
                a._persist_job(job)
            last_stage="3012" if include_3012 else ("3022" if mode in {"full","process_only"} else "2114")
            job=a._job_update(job_id,progress=_trace_overall_progress(mode,idx,total,last_stage,1,include_3012=include_3012))
            results[line]=line_result

        stages={"3028":"preserved",
                "3074":_aggregate_stage(results,"3074") if mode in {"full","reuse_only"} else "not_run",
                "2114":_aggregate_stage(results,"2114") if mode in {"full","reuse_only"} else "not_run",
                "3022":_aggregate_stage(results,"3022") if mode in {"full","process_only"} else "not_run",
                "3012":_aggregate_stage(results,"3012") if include_3012 else "not_run"}
        base_message={"full":"Rastreabilidade 3074/2114/3022 concluída","process_only":"Processo 3022 concluído","reuse_only":"Reuso 3074/2114 concluído","history_only":"Horários históricos 3012 consultados"}[mode]
        if include_3012 and mode == 'full':base_message='Rastreabilidade 3074/2114/3022/3012 concluída'
        if include_3012 and mode == 'reuse_only':base_message='Reuso 3074/2114/3012 concluído'
        if repair_partials:
            base_message='Recuperação seletiva concluída; fontes comprovadas antes foram preservadas'
        degraded=[name for name in expected if stages.get(name) not in ('done','preserved')]
        message=("Execução finalizada sem cobertura completa: "+", ".join(degraded)) if degraded else base_message
        job=a._job_update(job_id,status="done",stage="partial" if degraded else "done",progress=100,finished_at=a.utc_now(),
                          message=message,
                          result={"snapshot_ids":ids,"lines":active,"deep_trace":results,"scope":{"trace_mode":mode,"include_3012":include_3012,"defect_codes":codes,"max_failures":max_failures,"max_pcbas":max_pcbas,"performance":performance,"repair_partials":repair_partials},"stages":stages,
                                  "recovery":_trace_recovery(results,expected,cfg,stages)})
        a._persist_job(job)
    except Exception as exc:
        result=None
        if ids:
            stages={source:_aggregate_stage(results,source) for source in expected}
            result={"snapshot_ids":ids,"lines":active,"deep_trace":results,"stages":stages,
                    "recovery":_trace_recovery(results,expected,cfg,stages)}
        a._persist_job(a._job_update(job_id,status="error",stage="error",finished_at=a.utc_now(),message=str(exc),
                                    error=f"{type(exc).__name__}: {exc}",result=result))


def start_deep_trace_job(cfg):
    _trace_snapshot_ids(cfg)
    if not cfg.get('force_new_run'):
        with a.JOBS_LOCK:
            previous=trace_auto_resume.candidate(cfg,list(a.JOBS.values()))
        continuation=cfg.get('continuation_job_id')
        if continuation and (not previous or previous['id']!=continuation):
            raise ValueError('A pendência não corresponde mais à seleção atual')
        if previous and not cfg.get('repair_partials'):
            # A job record selects the interrupted scope. Only local captures
            # with exact provenance can suppress individual source work.
            cfg['repair_partials']=True
            cfg['resumed_from_job']=previous['id']
    return a._launch_mes_job("deep_trace",cfg,_run_deep_trace_job)


def _network_snapshot():
    """Expensive/fresh workstation network diagnostics for explicit requests only."""
    return network_watch.snapshot(
        a.CONFIG.get("ames_host", "172.29.185.215"),
        int(a.CONFIG.get("ames_port", 80)),
        a.CONFIG.get("ames_wifi_profile", "TAXXX_5G"),
    )


def _health_network_snapshot():
    """Bounded network state for /health; never runs netsh/PowerShell synchronously.

    The network guardian owns full Wi-Fi/route diagnostics in the background. Health
    refreshes only the cheap TCP reachability bit and reuses the guardian's last
    detailed snapshot when one exists. Startup/local UI therefore stay usable even
    while A-MES Wi-Fi or Windows network commands are unavailable/slow.
    """
    host=a.CONFIG.get("ames_host", "172.29.185.215")
    port=int(a.CONFIG.get("ames_port", 80))
    expected=a.CONFIG.get("ames_wifi_profile", "TAXXX_5G")
    guardian=NETWORK_GUARDIAN.state()
    cached=guardian.get("last") if isinstance(guardian,dict) else None
    reachable=network_watch.tcp_probe(host,port,timeout=.8)
    if isinstance(cached,dict):
        network=dict(cached)
        network["host"]=str(host);network["port"]=port;network["reachable"]=reachable
        network["detail_source"]="guardian_cache";network["details_cached"]=True
    else:
        network={"at":None,"host":str(host),"port":port,"reachable":reachable,
                 "expected_ssid":expected,"wifi":None,"wifi_expected":None,
                 "interface":None,"route":None,"elevated":None,
                 "detail_source":"pending_guardian","details_cached":False}
    return network,guardian


class Handler(a.Handler):
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=="/api/v1/deep-trace/pending":
            with a.JOBS_LOCK:
                jobs=list(a.JOBS.values())
            output=[]
            for job in sorted(jobs,key=lambda item:str(item.get('created_at') or ''),reverse=True):
                cfg=job.get('config') or {}
                if job.get('kind')!='deep_trace' or job.get('status') not in ('error','done','cancelled'):
                    continue
                latest=trace_auto_resume.candidate({**cfg,'force_new_run':False},jobs)
                if latest is not job:
                    continue
                result=job.get('result') or {}
                recovery=result.get('recovery')
                if not recovery and job.get('stage')=='interrupted':
                    mode=cfg.get('trace_mode','full')
                    expected={'full':('3074','2114','3022'),'reuse_only':('3074','2114'),
                              'process_only':('3022',),'history_only':()}.get(mode,())
                    if cfg.get('include_3012') or mode=='history_only':expected=(*expected,'3012')
                    recovery=_trace_recovery({},expected,cfg,{})
                if recovery and recovery.get('pending'):
                    output.append({'id':job['id'],'kind':'deep_trace','status':job['status'],
                                   'stage':job.get('stage'),'result':{'recovery':recovery,'stages':result.get('stages') or {}},
                                   'message':('Execução interrompida pelo reinício do agente' if job.get('stage')=='interrupted'
                                              else 'Execução anterior com fontes pendentes')})
                if len(output)>=20:break
            self._send({'jobs':output})
            return
        if u.path=="/api/v1/v2/capabilities":
            try:
                support=_process_support()
                self._send({"schema":canonical.SCHEMA,"candidate_version":a.CANDIDATE_VERSION,"source_id":canonical.source_id(a.STORE),
                            "package_root":str(a.BASE_DIR.parent.resolve()),"scheduler":a.MES.snapshot(),"process_timeline":bool(support.get("ready")),
                            "process_contract":"R11_DERIVED_R12_FACTORY_GATE","process_support":support,"cursor":True,"revision":True,
                            "durable_local_ids":True,"native_console":True,"network_guardian":True,
                            "exact_trace_targets":True,"component_history":True,
                            "collector_3028":getattr(a,"AGENT_3028_RUNTIME",None)})
            except Exception as exc:self._send({"error":type(exc).__name__,"message":str(exc)},500)
            return
        if u.path=="/api/v1/health":
            try:
                engine=a.ENGINE_DIR or a.discover_engine(a.CONFIG,a.BASE_DIR);support=process_r11.engine_support(engine)
                network,guardian=_health_network_snapshot();chrome_ready=a._tcp_probe("127.0.0.1",9222,timeout=.5)
                self._send({"ok":True,"preflight":preflight.check(a.DB_PATH),"agent_version":a.AGENT_VERSION,"candidate_version":a.CANDIDATE_VERSION,"agent_build":"CANONICAL-R11-BATCH",
                            "package_root":str(a.BASE_DIR.parent.resolve()),"mes_scheduler":a.MES.snapshot(),"db":str(a.DB_PATH),
                            "engine_found":bool(engine),"engine_dir":str(engine) if engine else None,
                            "chrome_cdp":a.CONFIG.get("chrome_cdp"),"chrome_cdp_reachable":chrome_ready,
                            "ames_host":a.CONFIG.get("ames_host","172.29.185.215"),"ames_port":int(a.CONFIG.get("ames_port",80)),
                            "ames_reachable":bool(network.get("reachable")),"network":network,"network_guardian":guardian,
                            "auto_3028_ready":bool((a.CONFIG.get("auto_3028") or {}).get("ready")),"auto_3022_ready":bool(support.get("ready")),
                            "process_contract":"R11_DERIVED_R12_FACTORY_GATE","latest_snapshot_id":a.STORE.latest_snapshot_id(),
                            "configured_lines":a.CONFIG.get("configured_lines") or [],"day_start":a.CONFIG.get("day_start","07:00"),
                            "monitor_interval_minutes":int(a.CONFIG.get("monitor_interval_minutes",30)),"setup_complete":bool(a.CONFIG.get("setup_complete")),
                            "latest_backup":a.STORE.latest_backup_info(a.BACKUP_DIR),"workstation":a.WORKSTATION,
                            "readiness":{"agent":True,"engine":bool(engine),"chrome":chrome_ready,
                                         "ames_network":bool(network.get("reachable")),"ames_wifi_expected":network.get("wifi_expected"),
                                         "auto_3028":bool((a.CONFIG.get("auto_3028") or {}).get("ready")),"auto_3022":bool(support.get("ready"))}})
            except Exception as exc:self._send({"error":type(exc).__name__,"message":str(exc)},500)
            return
        if u.path=="/api/v1/network/status":
            try:self._send({"ok":True,"network":_network_snapshot(),"guardian":NETWORK_GUARDIAN.state()})
            except Exception as exc:self._send({"error":type(exc).__name__,"message":str(exc)},500)
            return
        return super().do_GET()

    def do_POST(self):
        u=urlparse(self.path)
        if u.path=="/api/v1/deep-trace":
            try:
                body=self._body();mode=str(body.get("trace_mode") or "full")
                if mode not in {"full","process_only","reuse_only","history_only"}:raise ValueError("trace_mode invalido")
                self._send(start_deep_trace_job({"request_id":body.get("request_id"),"lines":body.get("lines") or a.CONFIG.get("configured_lines") or [],
                                                 "snapshot_targets":body.get("snapshot_targets"),
                                                 "defect_codes":body.get("defect_codes") or [],"max_failures":body.get("max_failures") or 0,
                                                 "max_pcbas":body.get("max_pcbas") or 0,"performance":body.get("performance") or a.CONFIG.get("performance") or "balanced",
                                                 "trace_mode":mode,"include_3012":(mode=='history_only' or
                                                     (mode in {'full','reuse_only'} and body.get('include_3012') is True)),
                                                 "repair_partials":body.get('repair_partials') is True,
                                                 "force_new_run":body.get('force_new_run') is True,
                                                 "continuation_job_id":body.get('continuation_job_id')}),202)
            except Exception as exc:self._send({"error":type(exc).__name__,"message":str(exc)},500)
            return
        if u.path=="/api/v1/network/repair":
            try:
                result=network_watch.repair(
                    a.CONFIG.get("ames_host", "172.29.185.215"),
                    int(a.CONFIG.get("ames_port", 80)),
                    a.CONFIG.get("ames_wifi_profile", "TAXXX_5G"),
                )
                a.STORE.record_audit("NETWORK_REPAIR",workstation=a.WORKSTATION,details=result)
                self._send(result,200 if result.get("ok") else 503)
            except Exception as exc:self._send({"error":type(exc).__name__,"message":str(exc)},500)
            return
        return super().do_POST()


def main():
    try:a.maybe_backup_on_start()
    except Exception as exc:print(f"[BACKUP] aviso: {exc}")
    a.STORE.record_audit("AGENT_START",workstation=a.WORKSTATION,details={"agent_version":a.AGENT_VERSION,"entry":"agent_entry.py","process_contract":"R11_DERIVED_R12_FACTORY_GATE","package_root":str(a.BASE_DIR.parent.resolve())})
    ap=argparse.ArgumentParser(description="A-MES Local Agent - Central V2")
    ap.add_argument("--host",default=a.CONFIG.get("host","127.0.0.1"));ap.add_argument("--port",type=int,default=int(a.CONFIG.get("port",8765)));args=ap.parse_args()
    server=a.ThreadingHTTPServer((args.host,args.port),Handler);a.recover_jobs();a.ensure_monitor_thread();NETWORK_GUARDIAN.start()
    print(f"A-MES Canonical Agent {a.CANDIDATE_VERSION} · 3022 R11-derived / R12 gate")
    print(f"Package root: {a.BASE_DIR.parent.resolve()}")
    print(f"API: http://{args.host}:{args.port}/api/v1/health")
    print("Network guardian: ativo · apenas Wi-Fi A-MES + rota host /32")
    try:server.serve_forever(poll_interval=.4)
    except KeyboardInterrupt:pass
    finally:NETWORK_GUARDIAN.stop();a.MONITOR_STOP.set();server.server_close()

if __name__=="__main__":main()
