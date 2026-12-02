"""Replay synthetic MES grids through the real reader, SQLite and dashboard in Chromium.

python -B scripts/install98/browser-3028-replay.py [path/to/ames-agent] [path/to/ui/ames]
Requires Playwright and Chromium. All browser traffic is fulfilled from this fixture.
"""
import argparse
from collections import Counter
import json
import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("agent_dir", type=Path, nargs="?", default=ROOT / "ames/agent")
parser.add_argument("ui_dir", type=Path, nargs="?", default=ROOT / "ames")
parser.add_argument("--case")
args = parser.parse_args()
sys.path.insert(0, str(args.agent_dir.resolve()))
from canonical import export_revision

# ExtJS-shaped stores return fixtures for the supplied line/period/model filters.
# The summary has no selectable DOM node. The active path must never need one.
FIXTURE = """({line,counts,summary,group,units,fault,quantity,fpy,checkFpy,start,triplicates,xf002}) => {
  const grids=[];
  const hour=Number(start.slice(11,13));
  const first=new Date(start.slice(0,13)+':00:00-03:00').getTime();
  const data=Object.entries(counts).flatMap(([name,count],model)=>Array.from({length:count},(_,i)=>{
    const identity=triplicates?(i<triplicates*3?Math.floor(i/3):i):Math.floor(i/2);
    return {
      lineId:line,productModel:name,lotId:'LAB-'+model+'-'+identity,
      defectOper:triplicates||i<2?'OP0':'OP'+(i%2),
      defectCode:triplicates?(i<3?'XF002':'LAB-D'+identity):i<10?'A':'B',defectDesc:'synthetic',
      defectTime:new Date(first+identity*1000),timeZone:String(hour).padStart(2,'0'),
      repairTime:new Date(first+2*86400000),repairComment:fault==='native25Revised'&&i<3?'checked':'lab'
    };
  }));
  const requests=[];
  function grid(itemId){
    const store={pageSize:20,currentPage:1,rows:[],total:0,proxy:{extraParams:{}},reads:{},
      getRange(){return this.rows},getTotalCount(){return this.total},getCount(){return this.rows.length},
      isLoading(){return false},
      loadPage(page,options){
        const p=this.proxy.extraParams;
        requests.push({itemId,page,...p});
        const allowed=String(p.prodModel||'').split(',').filter(Boolean);
        const filtered=data.filter(r=>!allowed.length||allowed.includes(r.productModel));
        let result=[];
        if(itemId==='grdListByConds'){
          result=summary.map(name=>({lineIdNew:line,prodModel:name,qty:quantity,totalDefectQty:units,fpy,checkFpy}));
        }else if(itemId==='grdListByConds2'){
          result=summary.length?[{lineId:line,qty:quantity}]:[];
        }else if(itemId==='grdListDetail'){
          result=filtered.map(r=>({...r}));
          if(fault==='foreign'&&result.length)result[0].lineId='TAN10101';
          if(fault==='missingLine'&&result.length)delete result[0].lineId;
          if(fault==='blankUnsupported'&&!p.prodModel)result=[];
          if(fault==='staleDetail'&&result.length>20)
            result[20].defectTime=new Date(first-86400000);
        }else{
          result=['unpagedGrouping','aggregateMultiPageDrift'].includes(fault)
            ? Array.from({length:group},(_,i)=>({defectCode:'D'+i,qty:1}))
            : xf002 ? [{defectCode:'XF002',qty:xf002},{defectCode:'LAB-G',qty:group-xf002}]
            : group? [{defectCode:'A',qty:group}]:[];
        }
        // Each response has its own captured request, independent of extraParams.
        const opParams={...p};
        if(itemId==='grdListDetail'&&fault==='proxyOnly')delete opParams.dateFrom;
        if(itemId==='grdListDetail'&&fault==='foreignPeriod')opParams.endTimeZone='08';
        if(itemId==='grdListDetail'&&fault==='foreignModel')opParams.prodModel='ANOTHER';
        if(itemId==='grdListDetail'&&fault==='wrongRequestPage')opParams.page=page+1;
        this.total=result.length;this.currentPage=page;
        this.reads[page]=(this.reads[page]||0)+1;
        if(itemId==='grdSum'&&this.reads[page]%2===0&&result.length){
          if(['aggregateCommentDrift','aggregateMultiPageDrift'].includes(fault))result[0].repairComment='later LAB narrative';
          if(fault==='aggregateCountDrift')result[0].qty++;
        }
        const start=fault==='repeatPage'&&itemId==='grdListDetail'&&page===2?0:(page-1)*20;
        const batch=fault==='unpagedGrouping'&&itemId==='grdSum'?result:result.slice(start,start+20);
        if((fault==='unstablePage'&&page===2||fault==='unstableSingle'&&page===1)&&
           itemId==='grdListDetail'&&this.reads[page]%2===0&&batch.length)
          batch[0]={...batch[0],repairComment:'mutation'};
        if((fault==='incomplete'||fault==='truncatedNative25')&&itemId==='grdListDetail'&&page===2)batch.pop();
        this.rows=batch.map(data=>({data}));
        const transient=fault==='transientOnce'&&itemId==='grdListDetail'&&this.reads[page]===1&&p.lineId;
        const op={page,request:{params:opParams},resultSet:{total:this.total}};
        if(itemId==='grdListDetail'&&fault==='missingResponseTotal')delete op.resultSet;
        options.callback(this.rows,op,!transient);
      }
    };
    const instance={itemId,store,getStore:()=>store,
      getSelectionModel:()=>({select:i=>window.nativeSelections.push(i)})};

    grids.push(instance);return instance;
  }
  grid('grdListByConds');grid('grdListByConds2');grid('grdSum');
  const detail=grid('grdListDetail').store;
  window.Ext={ComponentManager:{all:{items:grids}},ComponentQuery:{query:()=>grids}};
  window.requests=requests;window.nativeSelections=[];
  window.byModel=scope=>Object.keys(counts).flatMap(model=>{
    const rows=[];
    detail.proxy.extraParams={...scope,prodModel:model};
    for(let page=1;page===1||page<=Math.ceil(detail.total/detail.pageSize);page++)
      detail.loadPage(page,{callback(records){rows.push(...records.map(r=>r.data));}});
    return JSON.parse(JSON.stringify(rows));
  });
}"""

def multiset(rows):
    return Counter(json.dumps(row,sort_keys=True) for row in rows)

def run():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory, sync_playwright() as pw:
        # Launch in a private lab profile. The application attaches via its normal CDP path.
        profile=Path(directory)/"browser"
        context=pw.chromium.launch_persistent_context(str(profile),executable_path=os.environ.get("CHROME_BIN") or shutil.which("chromium"),
            headless=True,args=["--remote-debugging-port=0","--disable-background-networking",
                                "--disable-component-update","--disable-sync"])
        port=(profile/"DevToolsActivePort").read_text().splitlines()[0]
        entry=Path(directory)/"agent.py"
        shutil.copy(args.agent_dir/"agent.py",entry)
        spec=importlib.util.spec_from_file_location("lab_agent",entry)
        agent=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(agent)
        agent.CONFIG.update(chrome_cdp="http://127.0.0.1:"+port,ames_host="fixture.invalid")
        def route(request):
            from urllib.parse import urlsplit
            url=urlsplit(request.request.url)
            if url.hostname=="fixture.invalid" and url.path.startswith("/ames/") and url.path.endswith(".mjs"):
                path=(args.ui_dir/url.path[len("/ames/"):]).resolve()
                assert path.is_relative_to(args.ui_dir.resolve())
                return request.fulfill(path=path,content_type="text/javascript")
            if url.hostname=="fixture.invalid":
                return request.fulfill(body="<html><body></body></html>",content_type="text/html")
            request.abort()
        context.route("**/*",route)
        page=context.pages[0]
        second={"CPH2817BR":233,"CPH2815BR":12}
        primary=lambda n:{"CPH2817BR":n}
        cases=[
            ("emptySummary15",{"CPH2817BR":8,"CPH2815BR":7},11,[],None),
            ("emptySummary11",{"CPH2817BR":10,"CPH2815BR":1},9,[],None),
            ("missingModel",second,241,["CPH2817BR"],224),
            ("single",primary(293),275,["CPH2817BR"],246),
            ("revised",primary(294),274,["CPH2817BR"],245),
            ("separate",second,241,list(second),224),
            ("control",{"CPH2853BR":33,"CPH2783BR":2},35,["CPH2853BR,CPH2783BR"],35),
            ("zeroGrouped",primary(15),0,[],None),
            ("unpagedGrouping",primary(48),40,[],None),
            ("greaterGrouped",primary(15),16,[],None),
            ("long",{"CPH2817BR":3000,"CPH2815BR":775},3639,["CPH2817BR"],3300),
            *((name,{"LAB-MODEL":25},15,["LAB-MODEL"],10)
              for name in ("native25","native25Revised","truncatedNative25","staleDetail")),
            ("native9",{"LAB-MODEL":9},7,["LAB-MODEL"],4),
            ("noL1Rate",{"LAB-MODEL":100},88,["LAB-MODEL"],None),
            ("restoreUnscoped",second,241,["CPH2817BR"],224),
            ("transientOnce",primary(15),11,[],None),
            ("proxyOnly",primary(15),11,[],None),
            ("aggregateCommentDrift",second,15,list(second),10),
            ("aggregateCountDrift",primary(15),15,[],None),
            ("aggregateMultiPageDrift",primary(48),40,[],None),
            ("missingResponseTotal",primary(15),11,[],None),
            *((name, primary(60 if name in ("repeatPage","unstablePage","incomplete") else 15),11,[],None)
              for name in ("repeatPage","unstablePage","unstableSingle","incomplete","foreign","missingLine",
                           "foreignPeriod","foreignModel","blankUnsupported","wrongRequestPage"))
        ]
        invalid_cases={"repeatPage","unstablePage","unstableSingle","incomplete","foreign","missingLine",
                       "foreignPeriod","foreignModel","blankUnsupported","wrongRequestPage",
                       "truncatedNative25","staleDetail","proxyOnly","aggregateCountDrift","aggregateMultiPageDrift","missingResponseTotal"}
        revisions={}
        for name,counts,group,summary,units in cases:
            if args.case and args.case != name:
                continue
            line={"control":"TAN10103","aggregateCountDrift":"TAN10103","noL1Rate":"TAN10101"}.get(name,"TAN10102")
            native25=name in ("native25","native25Revised","truncatedNative25","staleDetail")
            native9=name=="native9"
            quantity,fpy,check_fpy={
                "native9":(204,98.04,98.04),"noL1Rate":(84,None,None),
            }.get(name,(330,96.97,96.97) if native25 else (1786,95,96))
            start,end={
                "emptySummary15":("2026-11-26T11:00","2026-11-26T12:00"),
                "emptySummary11":("2026-11-27T13:00","2026-11-27T14:00"),
                "long":("2026-09-01T07:00","2026-10-31T07:00"),
            }.get(name,("2026-11-30T14:00","2026-11-30T15:00") if native25 else
                       ("2026-11-30T11:00","2026-11-30T12:00") if native9 else
                       ("2026-11-25T07:00","2026-11-26T07:00"))
            page.goto("http://fixture.invalid/asymes/home#UAWIP.form.VwFpyInquireView")
            page.evaluate(FIXTURE,dict(line=line,counts=counts,group=group,units=units,quantity=quantity,
                                      fpy=fpy,checkFpy=check_fpy,start=start,triplicates=3 if native25 else int(native9),
                                      xf002=5 if native25 else 3 if native9 else 0,summary=summary,fault=name))
            invalid=name in invalid_cases
            with agent.STORE.connect() as db:
                before=db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
            try:
                # Run the synchronous production Playwright worker on its own thread.
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=1) as pool:
                    result=pool.submit(agent.ingest_3028_live,mode="custom",lines=[line],
                          start_at=start,end_at=end).result()
            except ValueError as exc:
                if not invalid:
                    raise
                if name in ("aggregateCountDrift","aggregateMultiPageDrift"):
                    assert ("campos: qty" if name=="aggregateCountDrift" else "campos: repairComment") in str(exc)
                if name=="missingResponseTotal":
                    assert "total da resposta não confirmado" in str(exc)
                if name=="staleDetail":
                    assert "horário da falha" in str(exc),exc
                with agent.STORE.connect() as db:
                    assert db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]==before
                print(name,"rejected before publication",flush=True)
                continue
            assert not invalid,name
            if name=="restoreUnscoped":
                assert page.evaluate("requests.every(r=>r.lineId&&r.dateFrom&&r.dateTo)"),"unscoped restoration query"
            if name=="transientOnce":
                assert result["line_attempts"][line]==2
            sid=result["snapshot_id"]; total=sum(counts.values())
            validation=result["live"]["validations"][0]
            assert (validation["detail_occurrences"],validation["grouped_total"])==(total,group),validation
            assert validation["summary_defective_units"]==(units*len(summary) if units is not None else None)
            captured=result["live"]["captures"][0]
            native_calls=page.evaluate("requests.filter(r=>r.itemId==='grdListDetail'&&r.lineId)")
            assert len(native_calls)==2*((total+19)//20)+(name=="transientOnce")
            assert all(r["prodModel"]=="" for r in native_calls)
            integral=captured["detail"]["records"]
            if name=="aggregateCommentDrift":
                assert validation["group_narrative_drift"]==["repairComment"]
                assert "repairComment" not in captured["grouped"]["records"][0]
            if name in ("control","emptySummary15"):
                # Exact historical View/display operation from the frozen engine:
                # when no summary row exists it never requests the details.
                from ames_3028_live import SYNC_VISIBLE_JS
                legacy=page.evaluate(SYNC_VISIBLE_JS,captured["baseParams"])
                if name=="control":
                    assert legacy["prodModel"]=="CPH2853BR,CPH2783BR" and legacy["detailCount"]==20
                    assert page.evaluate("nativeSelections")==[0]
                else:
                    assert legacy["summaryCount"]==0 and page.evaluate("nativeSelections")==[]
            individual=page.evaluate("scope=>byModel(scope)",captured["filters"]["detail"])
            assert multiset(integral)==multiset(individual)
            assert max(multiset(integral).values())==(3 if native25 or native9 else 2)
            if native25 or native9:
                first=20 if native25 else 9
                assert Counter(multiset(integral[:first]).values())==({1:11,3:3} if native25 else {1:6,3:1})
                pages=captured["detail"]["pageResults"]
                assert [(p["page"],p["count"]) for p in pages]==([(1,20),(2,5)] if native25 else [(1,9)])
                assert sum(row["qty"] for row in captured["grouped"]["records"] if row["defectCode"]=="XF002")==(
                    5 if native25 else 3)
                assert validation["unique_pcbas"]==(19 if native25 else 7)
            with agent.STORE.connect() as db:
                stored=[json.loads(r[0])["raw"] for r in db.execute(
                    "SELECT raw_json FROM defect_observations WHERE snapshot_id=?",(sid,))]
                assert multiset(stored)==multiset(individual)
            payload=export_revision(agent.STORE,sid,line)
            assert Counter(row["product_model"] for row in payload["datasets"]["defects"])==counts
            assert payload["summary"]["quantity"]==(quantity if len(summary)==1 else None)
            if native25 or native9 or name=="noL1Rate":
                assert (payload["summary"]["fpy"],payload["summary"]["check_fpy"])==(fpy,check_fpy)
                assert payload["summary"]["defect_rows"]==total
                assert len({row["record_id"] for row in payload["datasets"]["defects"]})==total
            if name in ("single","native25"):
                revisions[sid]=payload
            if name in ("revised","native25Revised"):
                for old_id,old in revisions.items():
                    assert export_revision(agent.STORE,old_id,line)==old
                    if name=="native25Revised" and old["summary"]["period"]==payload["summary"]["period"]:
                        assert {r["defect_key"] for r in old["datasets"]["defects"]}=={
                            r["defect_key"] for r in payload["datasets"]["defects"]}
            page.goto("http://fixture.invalid/ui")
            page.evaluate("""async payload=>{
              const {createAmesStore}=await import('/ames/data/store.mjs');
              const {createOccurrenceView}=await import('/ames/occurrence-view.mjs');
              const store=createAmesStore();
              const errors=store.replaceLocalSnapshots([payload]); if(errors.length)throw Error(JSON.stringify(errors));
              store.setLocalConnected(true);createOccurrenceView(document.body,store).render();
            }""",payload)
            page.locator("#dashMesLine").select_option(line)
            assert page.locator("#dashMesRecords .stat-value").inner_text().replace(".","")==str(total)
            if native25 or native9 or name=="noL1Rate":
                assert page.locator(".mes-metrics .stat").filter(has_text="Quantidade").locator(".stat-value").inner_text()==str(quantity)
                rate=page.locator(".mes-metrics .stat").filter(has=page.get_by_text("FPY",exact=True))
                assert rate.locator(".stat-value").inner_text()==("—" if fpy is None else str(fpy).replace(".",",")+"%")
            for model,count in counts.items():
                page.locator("#dashMesProduct").select_option(model)
                assert page.locator("#dashMesRecords .stat-value").inner_text().replace(".","")==str(count)
            print(name,total,group,validation["verification_method"],"SQLite → revision → UI",flush=True)
        context.close()

if __name__=="__main__":
    run()
