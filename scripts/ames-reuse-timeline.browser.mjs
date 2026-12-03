import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {reuseTimelineFixture,reuseFieldRecoveryFixture,reuseDuplicatesFixture,reuseOperationalFixture} from './fixtures/reuse-timeline.mjs';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE?pathToFileURL(process.env.PLAYWRIGHT_MODULE).href:'playwright');
const fixture=reuseTimelineFixture(),fields=reuseFieldRecoveryFixture();
const harness=`import {mountReuseCohorts} from '/ames/console-reuse-cohorts.mjs';
const fixture=${JSON.stringify(fixture)},fields=${JSON.stringify(fields)},duplicates=${JSON.stringify(reuseDuplicatesFixture())};window.qa={calls:{repairs:0,operators:0},fixture};
const operational=${JSON.stringify(reuseOperationalFixture())};
qa.show=(lang='pt-BR',dark=false,mode='ok')=>{
 document.documentElement.lang=lang;document.body.classList.toggle('dark',dark);qa.calls={repairs:0,operators:0};
 mountReuseCohorts(document.querySelector('#root'),fixture.snapshot,{
 cachedRepairHistory:async()=>{qa.calls.repairs++;if(mode==='repair-error')throw Error('synthetic read failure');return mode==='long'?Array.from({length:23},(_,i)=>({...fixture.repairs[0],row_key:'R'+i,repair_comment:'Nota '+i})):fixture.repairs;},
 cached3022Operators:async()=>{qa.calls.operators++;if(mode==='operator-error')throw Error('synthetic read failure');return fixture.operators.map(e=>({...e,snapshot_id:Number(e.snapshot_id),source_id:undefined,snapshot_revision:undefined,operator_role:'observed_process_operator'}));}});
};
qa.fields=()=>{
 const {board,repairs,operators,snapshot}=fields;
 const updated={...snapshot,occurrences:board.events,pcba_history:{records:board.history_2114},
  material_trace:{records:snapshot.material_trace.records.map(r=>({...r,current_defect_key:'CURRENT-KEY',
   defect_code:'JG05-FS54',material_use_index:2,previous_pcbas_json:'[]'}))}};
 qa.calls={repairs:0,operators:0};
 mountReuseCohorts(document.querySelector('#root'),updated,{
  cachedRepairHistory:async()=>{qa.calls.repairs++;if(qa.calls.repairs===1)throw Error('synthetic transient error');return repairs;},
  cached3022Operators:async()=>{qa.calls.operators++;return operators;}
 });
};
qa.identities=()=>{
 const {snapshot,board,repairs,operators}=fields;
 const current={...board.events[0],repair_user:'Pessoa do arquivo'};
 const duplicate={...repairs[0],row_key:'RP-MATCH',defect_code:current.defect_code,defect_time:current.defect_time,
  repair_time:current.repair_time,repair_comment:current.repair_comment,repair_user:'LAB-NAME',repair_user_name:'Pessoa do arquivo'};
 const oldRepair={...repairs[1],repair_user:'LAB-OTHER'};
 const visit={...operators[1],operation_name:'Export Repair',station:'A6900',event_time:'2026-11-25T02:02:28Z',raw_ref:'sqlite:canonical'};
 const stored={...snapshot,occurrences:[current],pcba_history:{records:board.history_2114},
  process_timeline:{events:[visit]}};
 qa.userRequests=[];
 mountReuseCohorts(document.querySelector('#root'),stored,{
  cachedRepairHistory:async()=>[duplicate,oldRepair],
  cached3022Operators:async()=>[{...visit,raw_ref:'sqlite:legacy',snapshot_revision:null,event_time:'2026-11-24T23:02:28-03:00'}],
  cachedReuseTechnicianNames:async request=>{
   qa.userRequests.push(request);
   return [{source_id:snapshot.source_id,operator_id:'LAB-OTHER',operator_name:'Nome disponível em outro período'}];
  }
 });
};
qa.duplicates=(full=false)=>{
 const {snapshot,repairs,operators=[]}=full?operational:duplicates;
 mountReuseCohorts(document.querySelector('#root'),snapshot,{
  cachedRepairHistory:async({sn})=>repairs.filter(row=>row.pcba_sn===sn),
  cached3022Operators:async({sn})=>operators.filter(row=>row.pcba_sn===sn)
 });
};
qa.show();`;
const root=process.cwd(),server=http.createServer((req,res)=>{
 const name=new URL(req.url,'http://local').pathname;
 if(name==='/'){res.setHeader('content-type','text/html');return res.end('<html lang="pt-BR"><link rel="stylesheet" href="/styles.css"><link rel="stylesheet" href="/ames/console-theme.css"><link rel="stylesheet" href="/ames/console-improvements.css"><body><main id="root" class="ames-legacy-shell" data-reuse-cohorts></main><script type="module" src="/qa.mjs"></script></body></html>');}
 if(name==='/qa.mjs'){res.setHeader('content-type','text/javascript');return res.end(harness);}
 const file=path.resolve(root,'.'+name);
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)){res.statusCode=404;return res.end();}
 res.setHeader('content-type',file.endsWith('.mjs')?'text/javascript':file.endsWith('.css')?'text/css':'text/plain');res.end(fs.readFileSync(file));
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const browser=await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH||undefined});
const page=await browser.newPage({viewport:{width:1600,height:1000}}),errors=[];
page.on('pageerror',e=>errors.push(e.message));
try{
 await page.goto('http://127.0.0.1:'+server.address().port);
 await page.locator('[data-cohort-kind="pcbas"][data-cohort-metric="observed"]').click();
 const detail=page.locator('details[data-cohort-row]').first();await detail.locator('summary').first().click();
 await page.waitForFunction(()=>qa.calls.repairs===1&&qa.calls.operators===1);
 await detail.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 assert.equal(await detail.locator('table:visible').count(),1,'Only operational rows visible initially');
 await detail.locator('[data-reuse-technical] > summary').click();
 assert.equal(await detail.locator('[data-reuse-timeline-row]').count(),8);
 for(const text of ['Reparadora Alfa','Reparador Beta','Operadora Gama','Autor histórico zero','Comentário completo Alfa','Comentário independente Beta <seguro>']){
  const element=detail.getByText(text,{exact:false}).first();assert.equal(await element.isVisible(),true,text);
 }
 const historical=detail.locator('[data-source-view="2114"]');
 for(const forbidden of ['Reparadora Alfa','Reparador Beta','Operadora Gama','Comentário completo Alfa'])assert.ok(!(await historical.allInnerTexts()).some(x=>x.includes(forbidden)),forbidden+' copied to 2114');
 await detail.locator('summary').first().click();await detail.locator('summary').first().click();
 await page.waitForTimeout(50);assert.deepEqual(await page.evaluate(()=>qa.calls),{repairs:1,operators:1});
 assert.deepEqual(errors,[]);
 const out=process.env.BROWSER_OUTPUT||'../issue85-browser';fs.mkdirSync(out,{recursive:true});
 await page.screenshot({path:path.join(out,'reuse-timeline-pt.png'),fullPage:true});
 for(const lang of ['pt-BR','en-US'])for(const dark of [false,true]){
  await page.evaluate(({lang,dark})=>qa.show(lang,dark),{lang,dark});
  await page.locator('[data-cohort-kind="pcbas"][data-cohort-metric="observed"]').click();
  const current=page.locator('details[data-cohort-row]').first();await current.locator('summary').first().click();
  await current.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
  assert.equal(await current.locator('table:visible').count(),1);assert.equal(await current.locator('[data-reuse-timeline-row]').count(),8);
  assert.equal(await current.locator('[data-reuse-technical]').getAttribute('open'),null);
  const text=await current.locator('[data-reuse-history-timeline]').innerText();
  assert.ok(!/\+\d/.test(text));assert.match(text,lang==='en-US'?/Repair technician/i:/Técnico AT/i);
  if(dark)assert.notEqual(await current.locator('th').first().evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(245, 246, 248)');
  await page.screenshot({path:path.join(out,`reuse-timeline-${lang}-${dark?'dark':'light'}.png`),fullPage:true});
 }
 for(const [mode,expected] of [['repair-error',6],['operator-error',8]]){
  await page.evaluate(mode=>qa.show('pt-BR',false,mode),mode);
  await page.locator('[data-cohort-kind="pcbas"][data-cohort-metric="observed"]').click();
  const current=page.locator('details[data-cohort-row]').first();await current.locator('summary').first().click();
  const status=current.locator(`[data-timeline-coverage="${mode==='repair-error'?'3012':'3022'}"]`);await status.waitFor({state:'attached'});await current.locator('[data-reuse-technical] > summary').click();
  assert.match(await status.innerText(),/indisponível.*preservadas/);
  assert.equal(await current.locator('[data-reuse-timeline-row]').count(),expected);
 }
 await page.evaluate(()=>qa.show('pt-BR',false,'long'));
 await page.locator('[data-cohort-kind="pcbas"][data-cohort-metric="observed"]').click();
 const long=page.locator('details[data-cohort-row]').first();await long.locator('summary').first().click();
 await long.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 await long.locator('[data-reuse-technical] > summary').click();
 assert.equal(await long.locator('[data-reuse-timeline-row]:visible').count(),20);
 await long.locator('[data-history-pages] [data-page-step="1"]').click();
 assert.equal(await long.locator('[data-reuse-timeline-row]:visible').count(),9);
 await long.locator('[data-history-pages] [data-page-step="-1"]').click();
 assert.equal(await long.locator('[data-reuse-timeline-row]:visible').count(),20);
 await page.evaluate(()=>qa.show());await page.locator('[data-cohort-kind="components"][data-cohort-metric="observed"]').click();
 const component=page.locator('details[data-cohort-row]').first();await component.locator('summary').first().click();
 await component.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 assert.equal(await component.locator('table:visible').count(),1);
 assert.match(await component.locator('table:visible').innerText(),/Vínculo 3074 · Y/);
 await component.locator('[data-reuse-technical] > summary').click();
 const absent=component.locator('[data-source-view="3074"]');
 assert.match(await absent.innerText(),/SYNTH-PCBA-OLD[\s\S]*Histórico não disponível/);
 await page.evaluate(()=>qa.fields());
 await page.locator('[data-cohort-kind="components"][data-cohort-metric="observed"]').click();
 const material=page.locator('details[data-cohort-row]').first();
 const summary=material.locator('summary').first();
 await summary.click();
 await material.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 assert.match(await material.locator('table:visible').innerText(),/Comentário direto 3028/);
 assert.match(await material.locator('[data-timeline-coverage="3012"]').textContent(),/indisponível/);
 await summary.click();await summary.click();
 await page.waitForFunction(()=>qa.calls.repairs===2,{},{timeout:3000});
 const table=material.locator('table:visible');
 const headers=await table.locator('thead th').allTextContents();
 assert.deepEqual(headers,['PCBA / Vínculo 3074','Falha','Análise 2114','Hora da falha','Técnico AT','Hora do reparo','Comentário AT','Relação com a falha atual']);
 const tableRows=()=>table.locator('tbody tr').evaluateAll(rows=>rows.map(r=>[...r.cells].map(c=>c.innerText)));
 await table.getByText('Atendimento com falha sem hora').waitFor({state:'visible'});
 const rows=await tableRows();
 const find=comment=>rows.find(r=>r[6].includes(comment));
 const alfa=find('Somente no atendimento Alfa'),beta=find('Somente no atendimento Beta'),unknown=find('Atendimento com falha sem hora'),current=find('Comentário direto 3028');
 assert.equal(alfa,undefined);assert.equal(beta,undefined);
 assert.equal(unknown[3],'—');assert.match(unknown[4],/AT-S/);assert.match(unknown[5],/11:00:00/);assert.match(unknown[7],/Sem associação individual/);
 assert.match(current[2],/Analysis corroborated/);assert.match(current[4],/AT-C/);assert.match(current[7],/Falha atual/);
 assert.equal(rows.filter(r=>r[0].includes('SYNTH-PCBA-A')&&r[3].includes('15/11/2026 10:00:00')).length,1);
 assert.ok(!rows.some(r=>r.join(' ').includes('A6900')));
 assert.ok(!rows.some(r=>r.join(' ').includes('Operador de rotina')));
 assert.equal(await page.evaluate(()=>qa.calls.operators),1,'cached successful process read is retained during repair retry');
 await material.locator('[data-reuse-technical] > summary').click();
 const fieldAudit=material.locator('[data-reuse-technical]');
 const historicRepair=comment=>fieldAudit.locator('[data-source-view="3012"]').filter({hasText:comment});
 assert.match(await historicRepair('Somente no atendimento Alfa').innerText(),/10\/11\/2026 08:00:00.*Técnica Alfa comprovada.*09:00:00/s);
 assert.match(await historicRepair('Somente no atendimento Beta').innerText(),/11\/11\/2026 08:00:00.*Técnico Beta por ID.*10:00:00/s);
 assert.match(await fieldAudit.locator('[data-source-view="3022"]').filter({hasText:'Operadora da passagem AT'}).innerText(),/Operadora da passagem AT/);
 assert.match(await fieldAudit.innerText(),/Mesma família/);
 console.log('REUSE_FIELDS_LAB '+JSON.stringify({principal_rows:rows.length,
  filled_technician:rows.filter(r=>r[4]!=='—').length,
  distinct_historic_repairs_in_audit:2,headers:headers.length}));
 await page.screenshot({path:path.join(out,'reuse-fields-after-pt.png'),fullPage:true});
 await page.evaluate(()=>qa.identities());
 await page.locator('[data-cohort-kind="pcbas"][data-cohort-metric="observed"]').click();
 const names=page.locator('details[data-cohort-row]').first();
 await names.locator('summary').first().click();
 await names.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 const compact=names.locator('table:visible');
 assert.equal(await compact.locator('[data-operational-source="3022"]').count(),0);
 assert.equal(await compact.getByText('Comentário direto 3028',{exact:true}).count(),1);
 assert.match(await compact.locator('[data-operational-source="3028"]').innerText(),/LAB-NAME.*Falha atual/s);
 assert.equal(await names.locator('[data-reuse-technical] [data-source-view="3022"]').count(),2);
 await names.locator('[data-reuse-technical] > summary').click();
 await names.getByText('Nome disponível em outro período').first().waitFor({state:'visible'});
 const queries=await page.evaluate(()=>qa.userRequests);
 assert.equal(queries.length,1);
 assert.equal(queries[0].source_id,'SYNTH-SOURCE');assert.ok(queries[0].users.includes('LAB-OTHER'));
 console.log('REUSE_IDENTITY_LAB names=1 repairs=1 visits=0 technical_visits=2');
 await page.evaluate(()=>qa.duplicates());
 await page.locator('[data-cohort-kind="components"][data-cohort-metric="observed"]').click();
 const cards=page.locator('details[data-cohort-row]');
 const six=cards.filter({has:page.locator('summary').getByText('LAB-SIX · UBoard · 6º uso',{exact:true})});
 await six.locator(':scope > summary').click();
 await six.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 const main=six.locator('[data-operational-failure-row]');
 const technical=six.locator('[data-reuse-timeline-row]');
 const counts={components:await cards.count(),operational:await main.count(),technical:await technical.count()};
 console.log('REUSE_DUPLICATES_LAB '+JSON.stringify(counts));
 await page.screenshot({path:path.join(out,`reuse-duplicates-${counts.components}-${counts.operational}.png`),fullPage:true});
 assert.deepEqual(counts,{components:5,operational:5,technical:16});
 assert.match(await six.locator('[data-material-known-cycles]').innerText(),/3074: 6\./);
 assert.match(await six.locator('[data-component-cross-board-recurrence]').innerText(),/2 PCBAs/);
 const first=main.filter({hasText:'Comentário FIRST'});
 assert.match(await first.innerText(),/Phone_Disassembly.*01\/11\/2026 08:00:00.*Técnica Laboratório.*09:00:00/s);
 assert.equal(await main.filter({hasText:'Comentário SECOND'}).count(),0);
 await six.locator('[data-reuse-technical] > summary').click();
 assert.equal(await technical.getByText('Associação com atendimento 3012 indeterminada',{exact:true}).count(),5);
 assert.match(await technical.filter({hasText:'Comentário SECOND'}).innerText(),/Técnica Laboratório/);
 await six.locator('[data-component-source-audit] > summary').click();
 assert.match(await six.locator('[data-component-source-audit]').textContent(),/U板UBoard/);
 await page.evaluate(()=>qa.duplicates(true));
 await page.locator('[data-cohort-kind="components"][data-cohort-metric="observed"]').click();
 const expanded=page.locator('details[data-cohort-row]');
 for(const card of await expanded.all()){
  await card.locator(':scope > summary').click();
  await card.locator('[data-timeline-coverage="3012"]').waitFor({state:'attached'});
 }
 const observed=await expanded.evaluateAll(cards=>cards.map(card=>({
  label:card.querySelector('summary').textContent.trim(),
  keys:[...card.querySelectorAll('[data-operational-failure-row]')].map(row=>
   row.cells[0].firstChild.textContent.trim()+'/'+(row.cells[1].querySelector('small')?.textContent.trim()||row.cells[1].querySelector('strong').textContent)),
  technical:card.querySelectorAll('[data-reuse-timeline-row]').length
 })));
 const example=observed.find(card=>card.label==='LAB-SIX · UBoard · 6º uso');
 const redundant=observed.reduce((total,card)=>total+card.keys.length-new Set(card.keys).size,0);
 console.log('REUSE_OPERATIONAL_LAB '+JSON.stringify({components:observed.length,expanded:observed.length,
  six_use_rows:example.keys.length,six_use_technical:example.technical,duplicates_across_tables:redundant}));
 await page.screenshot({path:path.join(out,`reuse-operational-${observed.length}-${example.keys.length}.png`),fullPage:true});
 assert.equal(observed.length,8);
 assert.deepEqual(example.keys.sort(),['LAB-CURRENT/GN01-TX02','LAB-OLD-1/ANT_TEST','LAB-OLD-1/GN01-TX02',
  'LAB-OLD-1/JG04-BC02','LAB-OLD-1/JG05-FS08']);
 assert.equal(example.technical,17);
 assert.equal(redundant,0);
 assert.ok(observed.every(card=>card.keys.every(key=>!key.includes('3022')&&!key.includes('Histórico não disponível'))));
 assert.deepEqual(observed.filter(card=>card.label.startsWith('LAB-OPTICS')).map(card=>card.label).sort(),
  ['LAB-OPTICS · Rear camera 2 · 2º uso','LAB-OPTICS · Rear secondary camera · 2º uso','LAB-OPTICS · Screen · 2º uso']);
 const expandedSix=expanded.filter({has:page.locator('summary').getByText(example.label,{exact:true})});
 const tableSix=expandedSix.locator('[data-operational-failure-row]');
 assert.match(await tableSix.filter({hasText:'Comentário FIRST'}).innerText(),/Phone_Disassembly.*Técnica Laboratório/s);
 assert.doesNotMatch(await tableSix.filter({hasText:'Comentário ANT'}).innerText(),/Phone_Disassembly/);
 assert.equal(await tableSix.filter({hasText:'Técnico diferente'}).count(),0);
 await expandedSix.locator('[data-reuse-technical] > summary').click();
 const originals=expandedSix.locator('[data-reuse-timeline-row]');
 assert.match(await originals.filter({hasText:'Comentário SECOND'}).innerText(),/02\/11\/2026 08:00:00.*Técnico diferente.*09:00:00/s);
 assert.match(await originals.filter({hasText:'Export Repair'}).innerText(),/A6900.*LAB-OPERATOR/s);
 assert.deepEqual(errors,[]);
 console.log('U1b Chromium PASS: independent events, single table, PT/EN × themes, visible names/comments, cached reads, partial/error safety, multiple bound boards');
}finally{await browser.close();await new Promise(r=>server.close(r));}
