from __future__ import annotations

from datetime import datetime, timedelta
import json
from collections import Counter
from urllib.parse import parse_qs, urlparse

import ames_3012_live
import ames_3012_strategy
import repair_3012
import repair_3012_capture
import local_sn
import production_shift
import map_3012
from engine_bridge import build_component_history, collect_component_history, component_history_progress


EXACT_SN_HISTORY_START = datetime(2026, 1, 24, 0, 0, 0)


def exact_sn_history_window(now=None):
    """Factory-confirmed lifetime window for individual 3012 SN queries."""
    current = now or datetime.now()
    if current.tzinfo:
        current = current.replace(tzinfo=None)
    start = EXACT_SN_HISTORY_START
    # Share the exact 3012 minute bound with full multi-PCBA captures. A
    # hidden 23:59:59 here would manufacture an artificial 59-second cache gap.
    end = ames_3012_strategy.mes_day_end(current)
    return start, end


def install(a, BaseHandler, canonical):
    """Layer 3012 read-only repair history on the canonical agent without touching 3028."""
    repair_3012.ensure_schema(a.STORE)
    collect_3012 = a.mes_call(ames_3012_live.collect_live_3012)

    def parse_mes_time(value):
        text = str(value or "").strip()
        if not text:
            return None
        for candidate in (text, text.replace("Z", "+00:00")):
            try:
                dt = datetime.fromisoformat(candidate)
                return dt.replace(tzinfo=None) if dt.tzinfo else dt
            except Exception:
                pass
        for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(text[:19] if "%H" in pattern else text[:10], pattern)
            except Exception:
                pass
        return None

    def configured_start_date():
        configured = parse_mes_time(a.CONFIG.get("ames_start_date"))
        if configured:
            return configured.replace(hour=0, minute=0, second=0, microsecond=0)
        # The factory baseline for 3012 exact-history work is canonical when the
        # workstation has not explicitly configured an earlier/later start.
        return EXACT_SN_HISTORY_START

    def individual_window(result):
        # Individual SN lookup always covers the factory history baseline through
        # the end of today. Historical 2114 timestamps are evidence, not a
        # reason to truncate the requested 3012 window.
        return exact_sn_history_window()

    def individual_targets(result, sn):
        targets = []; seen = set()
        def add(value):
            value = str(value or "").strip()
            if value and value not in seen:
                seen.add(value); targets.append(value)
        if (result or {}).get("detected_type") == "PCBA":
            add(sn)
        for value in (((result or {}).get("trace_3074") or {}).get("related_pcbas") or []):
            add(value)
        for item in ((result or {}).get("trace_3074") or {}).get("reused_components") or []:
            for ev in item.get("previous_pcba_evidence") or []:
                add(ev.get("pcba_sn"))
        if not targets:
            add(sn)
        maximum = max(1, int(a.CONFIG.get("3012_individual_max_pcbas", 25) or 25))
        return targets[:maximum], max(0, len(targets) - maximum)

    def collect_cached_exact(targets, start, end, *, job_id=None):
        return ames_3012_strategy.collect_exact_sn_cached(
            store=a.STORE,
            collector=collect_3012,
            cdp_url=str(a.CONFIG.get("chrome_cdp") or "http://127.0.0.1:9222"),
            ames_host=str(a.CONFIG.get("ames_host") or "172.29.185.215"),
            sns=targets,
            start_at=start,
            end_at=end,
            checkpoint_dir=a.DATA_DIR / "checkpoints" / "3012",
            workstation=a.WORKSTATION,
            job_id=job_id,
            fallback_chunk_days=max(1, int(a.CONFIG.get("3012_sn_chunk_days", 90) or 90)),
        )

    def attach_repair_candidates(result, rows):
        """Keep same-PCBA 3012 evidence visible without asserting an occurrence match."""
        by_pcba = {}
        for row in rows:
            by_pcba.setdefault(str(row.get("pcba_sn") or ""), []).append(row)
        for material in (result.get("trace_3074") or {}).get("reused_components") or []:
            for evidence in material.get("previous_pcba_evidence") or []:
                pcba = str(evidence.get("pcba_sn") or "")
                evidence["repair_evidence_3012"] = [
                    {**row, "source_view": "3012", "association": "same_pcba_candidate"}
                    for row in by_pcba.get(pcba, [])
                ]

    def local_repair_history(targets):
        """Read saved rows only; never certify a failed MES query via local cache."""
        rows_by_key = {}
        capped = []
        for target in targets:
            # Bound the result of a degraded live lookup. The full local history
            # remains available through /api/v1/local/sn and /3012/history.
            saved = repair_3012.history(a.STORE, sn=target, limit=201)
            if len(saved) > 200:
                capped.append(target)
            for row in saved[:200]:
                key = str(row.get("row_key") or "").strip()
                if key:
                    rows_by_key[key] = row
        rows = list(rows_by_key.values())
        rows.sort(key=lambda row: str(row.get("defect_time") or row.get("repair_time") or ""), reverse=True)
        return rows, capped

    def run_sn_lookup(job_id, cfg):
        sn = str(cfg.get("sn") or "").strip()
        include_3022 = bool(cfg.get("include_3022", True))
        include_3012 = bool(cfg.get("include_3012", True))
        job = a._job_update(job_id, status="running", stage="3074", progress=5, started_at=a.utc_now(), message=f"Consultando SN {sn}")
        a._persist_job(job)
        try:
            engine = a.ENGINE_DIR or a.discover_engine(a.CONFIG, a.BASE_DIR)
            if not engine:
                raise RuntimeError("Motor V0.16 nao encontrado para consulta individual")
            def cb(stage, progress, message):
                nonlocal job
                job = a._job_update(job_id, stage=stage, progress=min(82, float(progress)), message=message)
                a._persist_job(job)
            result = dict(a.run_individual_lookup(engine, sn, include_3022=include_3022, line_callback=cb) or {})
            # Already-collected 3028 is local, read-only evidence. In particular,
            # the 2114 history grid does not always carry Defect Time and cannot
            # by itself be used to calculate generation/shift for a fault.
            try:
                with a.STORE.connect() as con:
                    rows = con.execute(
                        "SELECT pcba_sn, defect_code, defect_time, product_model "
                        "FROM defect_observations WHERE pcba_sn=? AND defect_time IS NOT NULL "
                        "ORDER BY snapshot_id DESC LIMIT 3001", (sn,)
                    ).fetchall()
                if len(rows) <= 3000:
                    result.setdefault("local_snapshot", {})["defects_3028"] = [dict(r) for r in rows]
                else:
                    result.setdefault("warnings", []).append(
                        "3028: mais de 3000 registros nesta PCBA; referência temporal local não aplicada.")
            except Exception as exc:
                result.setdefault("warnings", []).append(
                    f"3028 histórico local indisponível: {type(exc).__name__}")
            try:
                import json
                settings = json.loads((engine / "config" / "settings.json").read_text(encoding="utf-8"))
                offset = float((settings.get("mes_time") or {}).get("grid_naive_utc_offset_hours", 0))
            except (OSError, ValueError, TypeError):
                offset = 0
            production_shift.enrich_sn(result, grid_offset=offset)
            warnings = list(result.get("warnings") or [])
            if include_3022:
                try:
                    production_shift.correlate_sn(result, engine, grid_offset=offset)
                except Exception as exc:
                    warnings.append(f"Correlacao turno 3022 indisponivel: {exc}")
            if include_3012:
                targets, omitted = individual_targets(result, sn)
                if omitted:
                    warnings.append(f"3012: {omitted} PCBAs relacionadas ficaram fora da consulta rápida; use a consulta histórica para ampliar.")
                start, end = individual_window(result)
                job = a._job_update(job_id, stage="3012", progress=88, message=f"3012 · histórico/cache de {len(targets)} PCBA(s)")
                a._persist_job(job)
                failed_3012 = False
                try:
                    repair_3012_capture.begin(a.STORE, job_id, "sn_lookup",
                        {"sn":sn,"include_3012":include_3012,"include_3022":include_3022},
                        {"sns":targets,"start_at":start.isoformat(),"end_at":end.isoformat()})
                    try:
                        payload = collect_cached_exact(targets, start, end, job_id=job_id)
                        repair_3012_capture.finish(a.STORE, job_id, payload.get("rows") or [],
                            payload.get("source"), {"cache":payload.get("cache") or {},
                            "ranges":payload.get("ranges") or []})
                    except Exception:
                        repair_3012_capture.fail(a.STORE,job_id)
                        raise
                    result["trace_3012"] = payload
                    attach_repair_candidates(result, payload.get("rows") or [])
                    summary = dict(result.get("summary") or {})
                    summary["3012_rows"] = payload.get("records_count", 0)
                    summary["3012_cache_covered"] = (payload.get("cache") or {}).get("covered", 0)
                    summary["3012_ranges_queried"] = (payload.get("cache") or {}).get("queried", 0)
                    result["summary"] = summary
                except Exception as exc:
                    failed_3012 = True
                    warnings.append(f"3012 ainda não validada neste posto: {type(exc).__name__}: {exc}")
                    try:
                        saved, capped = local_repair_history(targets)
                        result["trace_3012"] = {
                            "source": "LOCAL_SQLITE_3012_UNVERIFIED",
                            "status": "partial" if saved else "error",
                            "error": "3012_LIVE_QUERY_UNVERIFIED",
                            "rows": saved,
                            "records_count": len(saved) if saved else None,
                            "query": {"sns": targets, "start_at": start.isoformat(), "end_at": end.isoformat()},
                        }
                        if saved:
                            attach_repair_candidates(result, saved)
                            warnings.append(
                                f"3012: exibindo {len(saved)} registro(s) anteriores do SQLite local; "
                                "a consulta atual ao A-MES falhou e a cobertura histórica NÃO está comprovada."
                            )
                        if capped:
                            warnings.append(
                                "3012: histórico local limitado a 200 registros por PCBA nesta resposta; "
                                "consulte a base local para ver o restante."
                            )
                    except Exception as cache_exc:
                        result["trace_3012"] = {"source": "LOCAL_SQLITE_3012_UNAVAILABLE", "status": "error",
                                                "error": "3012_LIVE_AND_CACHE_UNAVAILABLE", "rows": []}
                        warnings.append(f"3012: leitura do histórico local falhou: {type(cache_exc).__name__}")
            if include_3022:
                # Recalculate after 3012 has yielded its actual Defect Time
                # (not Repair Time) and uniquely match PCBA + defect code.
                # Existing 3022 passages are reused; no second MES query.
                try:
                    production_shift.correlate_sn(result, engine, grid_offset=offset)
                except Exception as exc:
                    warnings.append(f"3022: correlação após 3012 indisponível: {type(exc).__name__}: {exc}")
            result["warnings"] = warnings
            message = (f"Consulta parcial · 3012 não comprovada · {sn}" if include_3012 and failed_3012
                       else f"Consulta individual concluída · {sn}")
            a._persist_job(a._job_update(job_id, status="done", stage="done", progress=100, finished_at=a.utc_now(), message=message, result=result))
            a.STORE.record_audit(
                "SN_LOOKUP",
                workstation=a.WORKSTATION,
                details={"sn": sn, "detected_type": result.get("detected_type"), "summary": result.get("summary"), "warnings": warnings, "3012": bool(result.get("trace_3012"))},
            )
        except Exception as exc:
            a._persist_job(a._job_update(job_id, status="error", stage="error", finished_at=a.utc_now(), message=str(exc), error=f"{type(exc).__name__}: {exc}"))

    def run_component_sn(job_id, cfg):
        sn = cfg["sn"]
        state = {"sn": sn, "source_3074": None, "boards": [], "histories": {}, "repairs": {}}
        with a.STORE.connect() as con:
            previous = con.execute(
                """SELECT result_json FROM jobs
                   WHERE kind='sn_lookup' AND id<>? AND status IN ('done','error','cancelled')
                     AND json_extract(config_json,'$.lookup_mode')='component'
                     AND json_extract(config_json,'$.sn')=?
                   ORDER BY created_at DESC, rowid DESC LIMIT 1""", (job_id, sn)
            ).fetchone()
        if previous and previous["result_json"]:
            saved = json.loads(previous["result_json"])
            if saved.get("resumable") and (saved.get("component_checkpoint") or {}).get("sn") == sn:
                state = saved["component_checkpoint"]

        def checkpoint(stage):
            progress = component_history_progress(state)
            percent = 10 + int(75 * progress["completed"] / (progress["identified"] or 1))
            receipt = {"lookup_mode": "component", "sn": sn, "component_progress": progress,
                       "component_checkpoint": state, "resumable": True}
            message = (f"2114 · {progress['completed']}/{progress['identified']} PCBAs confirmadas"
                       if progress["identified"] is not None else "3074 · verificando vínculos do componente")
            a._persist_job(a._job_update(job_id, status="running", stage=stage, progress=percent,
                                        message=message, result=receipt))
            return receipt

        a._job_update(job_id, started_at=a.utc_now())
        checkpoint("3074")
        engine = a.ENGINE_DIR or a.discover_engine(a.CONFIG, a.BASE_DIR)
        if not engine:
            raise RuntimeError("Motor não encontrado para histórico do componente")
        collect_component_history(engine, state, checkpoint)

        # Consult saved repair evidence first. The opt-in lookup covers only
        # linked boards with a confirmed 2114 response and unresolved details.
        from repair_association import classify_3012_for_occurrence
        from core.temporal_3074 import _material_clock, defect_time_to_utc
        for board in state["boards"]:
            source = state["histories"].get(board) or {}
            rows = source.get("rows") or []
            cached = state["repairs"].get(board) or {}
            if not rows or cached.get("status") == "complete" or (
                    cached.get("status") == "local" and not cfg["include_3012"]):
                continue
            try:
                repairs = repair_3012.history(a.STORE, sn=board, limit=100000)
            except Exception:
                state["repairs"][board] = {**cached, "status": "pending", "rows": cached.get("rows", [])}
                checkpoint("3012")
                continue
            repairs = [row for row in repairs if row.get("pcba_sn") == board]
            def identity(code, time):
                return (str(code or "").strip().upper(), _material_clock(time, defect_time_to_utc))

            counts = Counter(identity(row.get("Defect Code"), row.get("Defect Time")) for row in rows)
            targets = {key for key, count in counts.items() if count == 1 and all(key)}
            def exact_repairs(rows):
                for row in rows:
                    key = identity(row.get("defect_code"), row.get("defect_time"))
                    if key in targets and classify_3012_for_occurrence(
                        {"pcba_sn": board, "defect_code": key[0], "defect_time": key[1].isoformat()},
                        row)["association"] == "exact_identity_candidate":
                        yield row

            known = {identity(row.get("defect_code"), row.get("defect_time")) for row in exact_repairs(repairs)
                     if row.get("repair_user") and row.get("repair_comment")}
            missing = bool(targets - known)
            status = cached.get("status", "local")
            if cfg["include_3012"] and missing and source.get("coverage") == "complete":
                try:
                    start, end = exact_sn_history_window()
                    payload = collect_cached_exact([board], start, end, job_id=job_id)
                    captured = {row["row_key"]: row for row in repairs}
                    captured.update({row["row_key"]: row for row in payload["rows"] if row.get("pcba_sn") == board})
                    repairs = list(captured.values())
                    status = "complete"
                except Exception:
                    status = "pending"
            state["repairs"][board] = {
                "status": status,
                "rows": list(exact_repairs(repairs)),
            }
            checkpoint("3012")

        model = build_component_history(state)
        progress = model["progress"]
        resumable = progress["discovery"] not in ("complete", "different_target") or bool(
            progress["pending"] or progress["repairs_pending"])
        result = {"lookup_mode": "component", "sn": sn, "component_progress": progress,
                  "material_investigation": model, "detected_type": "MATERIAL_SN" if model["observed_cycles"] else "SN_INDETERMINADO",
                  "component_checkpoint": state, "resumable": resumable}
        a._persist_job(a._job_update(job_id, status="done", stage="partial" if resumable else "done",
                                    progress=100, finished_at=a.utc_now(), result=result,
                                    message="Histórico do componente parcial" if resumable else "Histórico do componente consultado"))

    def start_sn(cfg):
        sn = str(cfg.get("sn") or "").strip()
        if not sn:
            raise RuntimeError("Informe ou bipe uma SN")
        if cfg.get("lookup_mode") == "component":
            if len(sn) > 128:
                raise ValueError("SN de componente excede 128 caracteres")
            return a._launch_mes_job("sn_lookup",
                {"sn": sn, "lookup_mode": "component", "include_3012": cfg.get("include_3012") is True,
                 "request_id": cfg.get("request_id")}, run_component_sn)
        if cfg.get("lookup_mode") not in (None, "pcba"):
            raise ValueError("Modalidade de consulta inválida")
        return a._launch_mes_job(
            "sn_lookup",
            {"sn": sn, "include_3022": bool(cfg.get("include_3022", True)), "include_3012": bool(cfg.get("include_3012", True)), "request_id": cfg.get("request_id")},
            run_sn_lookup,
        )

    def run_query(job_id, cfg):
        a._persist_job(a._job_update(job_id, status="running", stage="3012", progress=5, started_at=a.utc_now(), message="Preparando consulta histórica 3012"))
        try:
            exact_targets = list(dict.fromkeys(str(x or "").strip() for x in (cfg.get("sns") or ([cfg.get("sn")] if cfg.get("sn") else [])) if str(x or "").strip()))
            exact_start, exact_end = exact_sn_history_window()
            start = parse_mes_time(cfg.get("start_at")) or (exact_start if exact_targets else datetime.now() - timedelta(days=90))
            end = parse_mes_time(cfg.get("end_at")) or (exact_end if exact_targets else datetime.now())
            if end < start:
                raise RuntimeError("Periodo 3012 invalido")
            effective = {"sns":exact_targets,"start_at":start.isoformat(),"end_at":end.isoformat()}
            if not exact_targets:
                effective.update({name:cfg.get(name) or "" for name in
                                  ("line","model","defect_code","repair_code","defect_type")})
            repair_3012_capture.begin(a.STORE,job_id,
                "repair_query_exact" if exact_targets else "repair_query_broad",
                cfg,effective)
            if exact_targets:
                payload = collect_cached_exact(exact_targets, start, end, job_id=job_id)
                persisted = payload.get("persistence") or {"records": 0, "inserted": 0, "updated": 0}
            else:
                digest = canonical.digest({**cfg, "start_at": start.isoformat(), "end_at": end.isoformat()})[:16]
                payload = collect_3012(
                    cdp_url=str(a.CONFIG.get("chrome_cdp") or "http://127.0.0.1:9222"),
                    ames_host=str(a.CONFIG.get("ames_host") or "172.29.185.215"),
                    sns=[],
                    start_at=start,
                    end_at=end,
                    line=cfg.get("line") or "",
                    model=cfg.get("model") or "",
                    defect_code=cfg.get("defect_code") or "",
                    repair_code=cfg.get("repair_code") or "",
                    defect_type=cfg.get("defect_type") or "",
                    chunk_days=max(1, int(cfg.get("chunk_days") or 31)),
                    checkpoint_path=a.DATA_DIR / "checkpoints" / "3012" / f"3012_BROAD_PERIOD_VERIFIED_{digest}.json",
                )
                persisted = repair_3012.ingest(a.STORE, payload, workstation=a.WORKSTATION, job_id=job_id)
            repair_3012_capture.finish(a.STORE,job_id,payload.get("rows") or [],
                payload.get("source"),{"cache":payload.get("cache") or {},
                "ranges":payload.get("chunks") or payload.get("ranges") or []})
            result = {
                "source": payload.get("source"),
                "query": payload.get("query"),
                "records_count": payload.get("records_count"),
                "chunks": payload.get("chunks") or payload.get("ranges"),
                "cache": payload.get("cache"),
                "persistence": persisted,
                "sample": (payload.get("rows") or [])[:200],
            }
            a._persist_job(a._job_update(job_id, status="done", stage="done", progress=100, finished_at=a.utc_now(), message=f"3012 concluída · {payload.get('records_count', 0)} registro(s)", result=result))
        except Exception as exc:
            try:
                repair_3012_capture.fail(a.STORE, job_id)
            except Exception:
                pass
            a._persist_job(a._job_update(job_id, status="error", stage="error", finished_at=a.utc_now(), message=str(exc), error=f"{type(exc).__name__}: {exc}"))

    def start_query(cfg):
        return a._launch_mes_job("repair_3012", dict(cfg), run_query)

    class Handler(BaseHandler):
        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/api/v1/3012/status":
                try:
                    self._send({"ok": True, "implemented": True, "factory_validated": False, "ames_start_date": configured_start_date().date().isoformat(), "local": repair_3012.stats(a.STORE)})
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            if u.path == "/api/v1/3012/technician-names":
                query = parse_qs(u.query)
                try:
                    rows = repair_3012.stored_technician_names(
                        a.STORE, (query.get("source_id") or [""])[0], query.get("user") or [])
                except ValueError as exc:
                    self._send({"error": str(exc)}, 400)
                    return
                self._send({"rows": rows})
                return
            if u.path == "/api/v1/3012/history":
                try:
                    q = parse_qs(u.query); one = lambda name, default="": (q.get(name) or [default])[0]
                    rows = repair_3012.history(
                        a.STORE,
                        sn=one("sn"), start_at=one("start_at"), end_at=one("end_at"), line=one("line"),
                        defect_code=one("defect_code"), repair_user=one("repair_user"), limit=int(one("limit", 5000)),
                    )
                    self._send({"ok": True, "rows": rows, "count": len(rows), "source": "LOCAL_SQLITE_3012"})
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            if u.path == "/api/v1/3012/coverage":
                try:
                    q = parse_qs(u.query); sn = (q.get("sn") or [""])[0]
                    self._send({"ok": True, "sn": sn, "intervals": repair_3012.coverage(a.STORE, sn)})
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            if u.path == "/api/v1/local/sn":
                try:
                    q = parse_qs(u.query); sn = (q.get("sn") or [""])[0]; limit = int((q.get("limit") or [5000])[0])
                    self._send(local_sn.lookup(a.STORE, sn, limit=limit))
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            return super().do_GET()

        def do_POST(self):
            u = urlparse(self.path)
            if u.path == "/api/v1/sn-lookup":
                try:
                    body = self._body()
                    self._send(start_sn({**body, "include_3012": body.get("include_3012", body.get("lookup_mode") != "component")}), 202)
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            if u.path == "/api/v1/3012/query":
                try:
                    self._send(start_query(self._body()), 202)
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            if u.path == "/api/v1/diagnostics/3012/map":
                try:
                    # Same serialized MES lease as collectors: mapping cannot race
                    # another job that changes the dedicated A-MES view.
                    with a.MES.job():
                        report = map_3012.map_3012_structure(
                            cdp_url=str(a.CONFIG.get("chrome_cdp") or "http://127.0.0.1:9222"),
                            ames_host=str(a.CONFIG.get("ames_host") or "172.29.185.215"),
                        )
                    a.STORE.record_audit("MAP_3012_HOME", workstation=a.WORKSTATION, details={
                        "surface": report.get("surface"),
                        "field_count": len((report.get("structure") or {}).get("fields") or []),
                        "grid_count": len((report.get("structure") or {}).get("grids") or []),
                    })
                    self._send(report)
                except Exception as exc:
                    self._send({"error": type(exc).__name__, "message": str(exc)}, 500)
                return
            return super().do_POST()

    original_get = Handler.do_GET
    def do_get_with_capability(self):
        u = urlparse(self.path)
        if u.path == "/api/v1/3012/capability":
            self._send({
                "implemented": True,
                "factory_validated": False,
                "source": ames_3012_live.SOURCE_3012,
                "ames_start_date": configured_start_date().date().isoformat(),
                "local": repair_3012.stats(a.STORE),
                "offline_sn": True,
                "exact_sn_cache": True,
                "adaptive_full_first": True,
            })
            return
        return original_get(self)
    Handler.do_GET = do_get_with_capability
    return Handler
