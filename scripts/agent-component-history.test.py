"""Synthetic exact-target and SQLite recovery contract for component history."""
from collections import Counter
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "ames/factory-engine"
sys.path[:0] = [str(ROOT / "ames/agent"), str(ENGINE)]
import agent_3012_patch
import canonical
import engine_bridge as bridge
from store import Store, stable_json, utc_now
from mes_scheduler import Cancelled

SN = "LAB-MATERIAL"
PCB = "LAB-BOARD"


def binding(board, start, end=None, status=None):
    return {"Barcode": board, "Sn Type": "PCBA", "Bind Time": start,
            "Unbind Time": end, "Iss Status": status or ("N" if end else "Y"),
            "Line Id": "TAN10102", "Material Type": "LAB CAMERA"}


def fault(board, time, seq=0, code="CAM"):
    return {"Lot Id": board, "Defect Time": time, "Defect Hist Seq": seq,
            "Defect Code": code, "Defect Description": "Front camera", "Defect Oper": "A5360"}


def time(day, hour="10"):
    return f"2026-11-{day:02d}T{hour}:00:00Z"


def state(rows, histories):
    boards = list(dict.fromkeys(r["Barcode"] for r in rows))
    return {"sn": SN, "source_3074": {"status": "complete", "rows": rows},
            "boards": boards, "histories": histories, "repairs": {}}


class Timeline(unittest.TestCase):
    def test_return_to_board_and_recurrence_only_during_binding(self):
        rows = [binding(PCB, time(2), time(3)), binding("B", time(4), time(5)),
                binding(PCB, time(6))]
        histories = {PCB: {"coverage": "complete", "rows": [
            fault(PCB, time(1)), fault(PCB, time(2, "12"), 1),
            fault(PCB, time(3), 2), fault(PCB, time(5), 3),
            fault(PCB, time(6, "12"), 4), fault(PCB, "2026-11-07", 5)]},
            "B": {"coverage": "complete", "rows": [fault("B", time(4, "12"))]}}
        data = state(rows, histories)
        data["repairs"][PCB] = {"status": "local", "rows": [
            {"pcba_sn":PCB,"defect_code":"CAM","defect_time":time(2,"12"),
             "repair_time":time(2,"14"),"repair_user":"tech-one","repair_comment":"first",
             "raw":{"Repair User Name":"Pessoa LAB"}},
            {"pcba_sn":PCB,"defect_code":"CAM","defect_time":time(6,"12"),
             "repair_time":time(6,"14"),"repair_user":"tech-two","repair_comment":"second"},
            {"pcba_sn":"UNRELATED","defect_code":"CAM","defect_time":time(2,"12"),
             "repair_time":time(2,"14"),"repair_user":"foreign","repair_comment":"other"}
        ]}
        out = bridge.build_component_history(data)
        self.assertEqual(out["known_use_count"], 3)
        self.assertEqual(out["during_count"], 3)
        self.assertEqual(out["active_pcba"], PCB)
        self.assertEqual(out["recurrences"], [{"mode": "CAM", "pcba_count": 2}])
        a, b, returned = out["observed_cycles"]
        self.assertEqual([c["use_number"] for c in (a,b,returned)], [1,2,3])
        self.assertEqual([c["pcba_sn"] for c in (a,b,returned)], [PCB,"B",PCB])
        self.assertEqual([f["temporal_relation"] for f in a["failures"]],
                         ["before","during","unknown","after","after","unknown"])
        self.assertEqual([f["temporal_relation"] for f in returned["failures"]],
                         ["before","before","before","before","during","unknown"])
        for cycle, comment in ((a,"first"),(returned,"second")):
            during = [f for f in cycle["failures"] if f.get("recurrence")]
            self.assertEqual(during[0]["repairs"][0]["repair_comment"], comment)
        self.assertEqual(a["failures"][1]["repairs"][0]["raw"]["Repair User Name"],"Pessoa LAB")

    def test_unknown_open_end_or_invalid_clock_stays_unproven(self):
        for row in (binding(PCB,time(1),status="N"), binding(PCB,"2026-11-01"),
                    binding(PCB,time(1),"invalid",status="Y")):
            with self.subTest(row=row):
                model = bridge.build_component_history(state([row],{PCB:{"coverage":"complete","rows":[fault(PCB,time(2))]}}))
                self.assertIsNone(model["during_count"])
                self.assertEqual(model["unknown_count"],1)
                self.assertEqual(model["observed_cycles"][0]["failures"][0]["temporal_relation"],"unknown")
                self.assertIsNone(model["active_pcba"])

    def test_single_use_confirmed_empty_and_partial_are_distinct(self):
        base = state([binding(PCB,time(1))],{PCB:{"coverage":"complete","rows":[]}})
        out = bridge.build_component_history(base)
        self.assertEqual((out["known_use_count"],out["during_count"],out["coverage"]),(1,0,"complete"))
        base["histories"].clear()
        out = bridge.build_component_history(base)
        self.assertEqual(out["progress"]["pending"],[PCB])
        self.assertIsNone(out["during_count"])

    def test_overlapping_boards_do_not_prove_presence(self):
        base = state([binding(PCB,time(1),time(4)),binding("B",time(2),time(3))],
                     {PCB:{"coverage":"complete","rows":[fault(PCB,time(2))]},
                      "B":{"coverage":"complete","rows":[fault("B",time(2))]}})
        out = bridge.build_component_history(base)
        self.assertFalse(out["recurrences"])
        self.assertIsNone(out["during_count"])


class JobRecovery(unittest.TestCase):
    def test_real_worker_path_resumes_only_missing_boards_from_sqlite(self):
        boards = [f"LAB-{i:02}" for i in range(31)]
        links = [binding(b,f"2026-10-{i+1:02}T10:00:00Z",f"2026-10-{i+1:02}T11:00:00Z")
                 for i,b in enumerate(boards)]
        links.append(binding(boards[0],time(5)))
        queries = {"3074": [], "2114": []}
        failures = {boards[27]}
        foreign = {boards[28]}
        interrupted = set()
        class Browser:
            def __init__(self,_): self._target=object()
            def connect(self): return self
            def disconnect(self): pass
        class Nav:
            def __init__(self,_): pass
            def ensure_3074(self): return None
            def ensure_2114(self): return None
        class Material:
            def __init__(self,*_): pass
            def consultar(self,sn):
                queries["3074"].append(sn)
                if sn != SN: raise AssertionError("out of scope 3074")
                return {"query_sn":sn,"rows":links}
        class History:
            def __init__(self,*_): pass
            def consultar(self,sn,*,complete_history):
                assert complete_history
                queries["2114"].append(sn)
                if sn in interrupted: raise Cancelled()
                if sn in failures: raise TimeoutError
                rows = [] if sn == boards[2] else [fault("FOREIGN" if sn in foreign else sn,time(6))]
                return {"query_sn":sn,"rows":rows,"no_data":not rows,"coverage":"complete","native_total":len(rows)}

        modules = {"ames.browser":NS(AmesBrowser=Browser),"ames.navigation":NS(AmesNavigation=Nav),
                   "ames.tela_3074":NS(Tela3074=Material),"ames.tela_2114":NS(Tela2114=History)}
        real_import = importlib.import_module
        read = lambda name: modules[name] if name in modules else real_import(name)
        class Handler:
            path="/api/v1/sn-lookup"
            def _body(self): return {"sn":SN,"lookup_mode":"component"}
            def _send(self, result, status): self.response=(result,status)

        with tempfile.TemporaryDirectory() as d:
            store = Store(Path(d)/"synthetic.sqlite")
            store.initialize()
            current={}
            sequence=0
            def update(job_id,**fields):
                current.update(fields, id=job_id)
                return current
            def persist(job):
                with store.connect() as con:
                    con.execute("UPDATE jobs SET status=?,result_json=? WHERE id=?",
                                (job["status"],stable_json(job.get("result")),job["id"]))
            def launch(kind,cfg,worker):
                nonlocal sequence
                sequence+=1
                job_id=str(sequence)
                current.clear()
                with store.connect() as con:
                    con.execute("INSERT INTO jobs(id,kind,status,created_at,config_json) VALUES(?,?,?,?,?)",
                                (job_id,kind,"queued",utc_now(),stable_json(cfg)))
                try:
                    worker(job_id,cfg)
                except Cancelled:
                    persist(update(job_id,status="error",stage="interrupted"))
                return {"id":job_id}
            agent=NS(STORE=store,mes_call=lambda fn:fn,_launch_mes_job=launch,ENGINE_DIR=ENGINE,utc_now=utc_now,
                     _job_update=update,_persist_job=persist)
            route=agent_3012_patch.install(agent,Handler,canonical)()
            with patch.object(bridge.importlib,"import_module",side_effect=read), patch.object(bridge,"session_object",lambda x:x), \
                 patch.object(agent_3012_patch.ames_3012_live,"collect_live_3012",side_effect=AssertionError("unexpected 3012")):
                route.do_POST()
                self.assertEqual(route.response[1],202,route.response)
                self.assertEqual(current["stage"],"partial")
                self.assertEqual(current["result"]["component_progress"]["completed"],29)
                self.assertEqual(set(current["result"]["component_progress"]["pending"]),failures|foreign)
                self.assertEqual(Counter(queries["2114"]),Counter(boards))
                with store.connect() as con:
                    saved=json.loads(con.execute("SELECT result_json FROM jobs WHERE id='1'").fetchone()[0])
                    self.assertEqual(saved["component_progress"],current["result"]["component_progress"])
                    self.assertNotIn("FOREIGN",stable_json(saved))
                failures.clear()
                foreign.clear()
                interrupted.add(boards[28])
                route.do_POST()
                self.assertEqual(route.response[1],202,route.response)
                self.assertEqual(current["stage"],"interrupted")
                self.assertEqual(current["result"]["component_progress"]["completed"],30)
                interrupted.clear()
                route.do_POST()
                self.assertEqual(route.response[1],202,route.response)
                self.assertEqual(current["stage"],"done")
                model=current["result"]["material_investigation"]
                self.assertEqual(model["progress"]["completed"],31)
                self.assertEqual(model["known_use_count"],32)
                self.assertEqual(model["coverage"],"complete")
                self.assertEqual(queries["3074"],[SN])
                self.assertEqual(Counter(queries["2114"]),Counter([*boards,boards[27],boards[28],boards[28]]))
                with store.connect() as con:
                    self.assertEqual(json.loads(con.execute("SELECT result_json FROM jobs WHERE id='1'").fetchone()[0]),saved)


if __name__=="__main__":
    unittest.main()
