"""Exercise the component mode and the shared exact-SN pager in Chromium."""
import os
from pathlib import Path
import shutil
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
UI = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT/"ames"
ENGINE = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT/"ames/factory-engine"
sys.path.insert(0,str(ENGINE))
from ames.tela_3074 import Tela3074


def run(page):
    def route(intercept):
        url=urlsplit(intercept.request.url)
        if url.hostname!="fixture.invalid":
            return intercept.abort()
        if url.path=="/":
            return intercept.fulfill(body='<html lang="pt-BR"><body><main id="console"></main></body></html>',
                                     content_type="text/html")
        path=(UI/url.path.removeprefix("/ames/")).resolve()
        if path.is_relative_to(UI.resolve()) and path.is_file() and path.suffix in (".mjs",".css"):
            return intercept.fulfill(path=path,content_type="text/javascript" if path.suffix==".mjs" else "text/css")
        return intercept.fulfill(status=404)

    page.route("**/*",route)
    page.goto("http://fixture.invalid/")
    page.evaluate("""async()=>{
      const {createAmesStore}=await import('/ames/data/store.mjs');
      const {createConsoleView}=await import('/ames/console-view.mjs');
      const store=createAmesStore(),calls=[];
      store.updateAgent({status:'connected',capabilities:{component_history:true}});
      const view=createConsoleView(document.querySelector('#console'),store,{agentClient:{
        collect:async(type,scope)=>calls.push([type,scope]), refresh:async()=>{},auxiliary:async()=>{},clear(){}
      }});
      window.qa={calls,store,view};view.render();
    }""")
    page.locator('[data-console-view=sn]').click()
    page.locator('[data-sn-mode=component]').click()
    assert page.locator('[data-sn-live]').is_hidden()
    field=page.locator('[name=component_sn]')
    field.fill("LAB-SN")
    field.press("Enter")
    assert page.evaluate("qa.calls")==[["component",{"sn":"LAB-SN","include_3012":False}]]
    page.evaluate("""()=>{
      const progress={discovery:'complete',identified:26,completed:25,pending:['PCB-26'],repairs_pending:[]};
      const cycles=Array.from({length:26},(_,i)=>({
        pcba_sn:'PCB-'+(i+1),use_number:i+1,line:'TAN10101',model:'LAB',
        bind_time_utc:'2026-11-01T08:00:00Z',history_coverage:i===25?'pending':'complete',
        failures:i===0?[{defect_time:'2026-11-01T10:00:00Z',defect_code:'CAM',
          defect_desc:'<img src=x>',hist_seq:0,station:'A5360',temporal_relation:'during',recurrence:'CAM',
          repairs:[{pcba_sn:'PCB-1',repair_user:'TECH-1',raw:{'Repair User Name':'Técnica LAB'},repair_comment:'First <script> comment'},
                   {repair_user:'TECH-2',repair_comment:'Second comment'}]}]:[]
      }));
      const result={lookup_mode:'component',sn:'LAB-SN',component_progress:progress,resumable:true,
        material_investigation:{observed_cycles:cycles,query_material_sn:'LAB-SN',during_count:1,
          known_use_count:26,recurrences:[{mode:'CAM'}],current_binding:'unknown',coverage:'partial'}};
      qa.store.updateAgent({job:{id:'job',kind:'sn_lookup',status:'done',stage:'partial',result},resultSource:'component'});
      qa.view.render();
    }""")
    history=page.locator('[data-component-history]')
    assert "25/26" in history.inner_text()
    assert history.locator('tbody tr').count()==2
    assert "Hist Seq 0" in history.inner_text()
    assert history.locator('img,script').count()==0
    assert history.locator('[data-component-recurrence]').count()==2
    tech=history.locator('tbody tr td:nth-child(4)').all_inner_texts()
    assert "Técnica LAB" in tech[0] and "TECH-1" in tech[0] and tech[1]=="TECH-2",tech
    history.locator('[data-component-page="1"]').click()
    history.locator('[data-component-page="1"]').click()
    assert "PCB-26" in history.inner_text()
    assert "Histórico 2114 pendente" in history.inner_text()
    page.locator('[data-component-resume]').click()
    assert page.evaluate("qa.calls.length")==2
    page.locator('[data-sn-mode=pcba]').click()
    assert page.locator('[data-sn-component]').is_hidden()
    assert page.locator('[data-sn-live] [name=sn]').is_visible()

    for wrong in (False,True):
        page.set_content('<input name="snImei" value="LAB-BOARD" />')
        page.evaluate("""wrong=>{
          const params={snImei:'LAB-BOARD'};
          const s={pageSize:2,currentPage:1,lastOptions:{params},getTotalCount:()=>3,isLoading:()=>false,
            getProxy:()=>({extraParams:params}),
            loadPage(page,cfg){
              this.currentPage=page;
              cfg.callback([{data:{lot:wrong?'FOREIGN':'LAB-BOARD',seq:2}}],
                {page,params:{snImei:'LAB-BOARD'}},true);
            }};
          const g={isVisible:()=>true,columns:[{dataIndex:'lot'},{dataIndex:'seq'}],getStore:()=>s};
          window.Ext={getCmp:id=>id==='fixture'?g:null};
        }""",wrong)
        first={"grid_id":"fixture","headers":["Lot Id","Defect Hist Seq"],"store_total_count":3,
               "rows":[{"Lot Id":"LAB-BOARD","Defect Hist Seq":i} for i in (0,1)]}
        result=Tela3074._collect_remaining_pages(page,first,"LAB-BOARD",3,input_name="snImei",row_key="Lot Id")
        assert result["pagination"]["status"]==("partial" if wrong else "complete"),result
        assert len(result["rows"])==(2 if wrong else 3)
        assert all(r["Lot Id"]=="LAB-BOARD" for r in result["rows"])


with sync_playwright() as runtime:
    browser=runtime.chromium.launch(executable_path=os.environ.get("CHROME_BIN") or shutil.which("chromium"),
        args=["--disable-background-networking","--disable-component-update","--disable-sync"])
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    run(page)
    assert not errors,errors
    print("Component mode, recovery, table isolation, pagination and foreign-row rejection PASS")
    browser.close()
