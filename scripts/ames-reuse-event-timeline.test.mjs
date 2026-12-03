import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {renderBoardComparisonTable,renderComponentComparisonTable,consolidateComponentHistory} from '../ames/console-reuse-cohorts.mjs';
import {reuseTimelineFixture,reuseFieldRecoveryFixture,reuseDuplicatesFixture,reuseOperationalFixture} from './fixtures/reuse-timeline.mjs';
import {buildReuseCohorts} from '../ames/data/reuse-cohorts.mjs';
import {buildReuseHistoryTimeline,buildReuseOperationalRows} from '../ames/data/reuse-history-timeline.mjs';
globalThis.document={documentElement:{lang:'pt-BR'}};

test('dashboard physical identity follows all explicit material types in the engine catalog',()=>{
 const engine=readFileSync(new URL('../ames/factory-engine/reports/relatorio_integrado_2114.py',import.meta.url),'utf8');
 const mapping=engine.split('def _material_name(raw):')[1].split('    for token, label in mapping:')[0];
 const catalog=[...mapping.matchAll(/\("([^"]+)", "([^"]+)"\)/g)].map(([,mes,label])=>[mes,label]);
 assert.ok(catalog.some(([mes,label])=>mes==='显示屏'&&label==='Screen'));
 const rows=catalog.flatMap(([mes,label],i)=>[mes,label,mes+label,mes+' '+label].map(item_type=>({
  pcba_sn:'LAB',item_sn:'M'+i,item_type,known_use_count:6
 })));
 const result=buildReuseCohorts({material_trace:{records:rows}},{},{normalizeMaterialTypes:true}).components;
 assert.equal(result.rows.length,catalog.length);
 for(const [i,[mes,label]] of catalog.entries()){
  const entry=result.rows.find(row=>row.sn==='M'+i);
  assert.equal(entry.item_type,label);
  assert.equal(entry.known_mounting_cycles,6);
  assert.deepEqual(entry.evidence.map(e=>e.raw.item_type),[mes,label,mes+label,mes+' '+label]);
 }
});

test('dashboard operational identity is PCBA and code even when evidence cannot be joined',()=>{
 const {history,current,repairs,operators}=reuseOperationalFixture();
 const raw=buildReuseHistoryTimeline({failures:[...history,current],repairs,operators});
 const before=structuredClone(raw);
 const {operational}=buildReuseOperationalRows(raw);
 const keys=operational.map(r=>[r.pcba_sn,r.defect_code||r.operation_name].join('/')).sort();
 assert.deepEqual(keys,['LAB-CURRENT/GN01-TX02','LAB-OLD-1/ANT_TEST','LAB-OLD-1/GN01-TX02',
  'LAB-OLD-1/JG04-BC02','LAB-OLD-1/JG05-FS08']);
 assert.deepEqual(raw,before);
});

test('reuse duplicate material labels share one cohort, six uses, and unmodified source evidence',()=>{
 const {snapshot}=reuseDuplicatesFixture(),before=structuredClone(snapshot);
 const build=filters=>buildReuseCohorts(snapshot,filters,{normalizeMaterialTypes:true}).components;
 const model=build(),six=model.rows.find(r=>r.item_type==='UBoard');
 assert.equal(model.counts.observed,5);
 assert.equal(model.counts.reused,5);
 assert.equal(model.counts.third_plus_use,1);
 assert.equal(model.counts.same_failure,1);
 assert.deepEqual(model.rows.filter(r=>r.sn==='LAB-SIX').map(r=>r.item_type).sort(),['CBoard','UBoard','上盖SpecialCover']);
 assert.equal(six.use_index,6);
 assert.equal(six.known_mounting_cycles,6);
 assert.equal(six.binding_history.length,6);
 assert.deepEqual(six.cross_board_recurrences.map(r=>r.pcba_count),[2]);
 assert.deepEqual(six.evidence.map(e=>e.raw.item_type),['UBoard','U板UBoard']);
 assert.deepEqual(build({item_type:'U板UBoard'}).rows,[six]);
 assert.equal(buildReuseCohorts(snapshot).components.counts.observed,8,'other callers keep their existing population');
 assert.deepEqual(snapshot,before);
});

test('reuse history uses proven 2114 analysis and keeps uncertain observations without inventing a join',()=>{
 const {history,current,repairs}=reuseDuplicatesFixture();
 const input={failures:[...history,current],repairs};
 const raw=buildReuseHistoryTimeline(input),before=structuredClone(raw);
 const {operational,unassociated2114}=buildReuseOperationalRows(raw);
 assert.equal(operational.length,5);
 const find=text=>operational.find(e=>e.repair_comment===text);
 assert.equal(find('Comentário FIRST').defect_type,'Phone_Disassembly');
 assert.equal(find('Comentário FIRST').defect_time,'2026-11-01 08:00:00');
 assert.equal(find('Comentário FIRST').repair_time,'2026-11-01 09:00:00');
 assert.equal(find('Comentário FIRST').actors[0].name,'Técnica Laboratório');
 assert.equal(find('Comentário SECOND'),undefined);
 assert.ok(raw.some(e=>e.row_key==='SECOND'&&e.repair_comment==='Comentário SECOND'));
 for(const id of ['ANT','SCREW'])assert.equal(find('Comentário '+id).defect_type,null);
 assert.ok(operational.some(e=>e.record_id==='OTHER'));
 for(const id of ['UNCERTAIN','ANT','SCREW','SEPARATE','FOREIGN']){
  assert.ok(raw.some(e=>e.record_id===id));
  assert.ok(!operational.some(e=>e.record_id===id),id);
  assert.ok([...unassociated2114].some(e=>e.record_id===id),id);
 }
 assert.deepEqual(raw,before);
});

test('U1b: all eight source events share the expandable evidence table, independent clocks, people and comments',()=>{
 const f=reuseTimelineFixture(),html=renderBoardComparisonTable(f.board,{repairs:f.repairs,operators:f.operators});
 assert.equal((html.match(/<table[ >]/g)||[]).length,2);
 assert.equal((html.match(/data-reuse-timeline-row/g)||[]).length,8);
 for(const text of ['Autor histórico zero','Autor histórico um','Reparadora Alfa','Reparador Beta','Operadora Gama',
  'MainBoard','Phone Disassembly','Phone Battery Cover','Comentário completo Alfa','Segunda linha Alfa',
  'Comentário independente Beta &lt;seguro&gt;','Defect Time','Tran Time','Repair Time','SYNTH-SOURCE','Hist Seq 0'])assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/data-reuse-3012-timeline|<summary>\+\d|title="(?:Reparador|Comentário)/);
});
test('U1b: exact duplicates collapse but changed revision or author never disappears',()=>{
 const f=reuseTimelineFixture(),first=f.board.history_2114[0];
 f.board.history_2114=[first,structuredClone(first),{...first,snapshot_revision:17},{...first,defect_user_name:'Outro autor explícito'}];
 f.board.events=[];
 const html=renderBoardComparisonTable(f.board);
 assert.equal((html.match(/data-reuse-source-row/g)||[]).length,3);
 assert.ok(html.includes('Outro autor explícito'));
});
test('U1b: missing 2114 timestamp stays undated and receives no repair user or comment',()=>{
 const f=reuseTimelineFixture();f.board.history_2114=[f.board.history_2114[2]];f.board.events=[];
 const html=renderBoardComparisonTable(f.board,{repairs:f.repairs,operators:f.operators});
 const row=html.match(/<tr[^>]*data-source-view="2114"[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row,'independent 2114 row');assert.match(row,/horário não comprovado/i);
 assert.doesNotMatch(row,/Reparadora Alfa|Reparador Beta|Operadora Gama|Comentário/);
});
test('U1b: component keeps different boards, explicit Y/N bindings and source identities',()=>{
 const f=reuseTimelineFixture();
 const bindings=[{pcba_sn:f.board.sn,role:'investigated',usage_status:'Y',bind_time_utc:'2026-11-09T10:00:00Z',failures:f.board.history_2114},
  {pcba_sn:'SYNTH-PCBA-OLD',role:'previous',usage_status:'N',unbind_time_utc:'2026-11-08T10:00:00Z',failures:[{...f.board.history_2114[0],pcba_sn:'SYNTH-PCBA-OLD',record_id:'OLD-H'}]}];
 const html=renderComponentComparisonTable(consolidateComponentHistory(bindings));
 assert.equal((html.match(/data-reuse-source-row/g)||[]).length,4);
 assert.match(html,/Vínculo 3074 · Y/);assert.match(html,/Vínculo 3074 · N/);
 assert.ok(html.includes('SYNTH-PCBA-OLD'));assert.ok(html.includes('SYNTH-SOURCE'));
});
test('U1b: scope differences survive as separate observations, no person borrowed from foreign source',()=>{
 const f=reuseTimelineFixture(),r={...f.repairs[0],repair_user_name:null,repair_user:'SYNTH-O0'};
 const foreign={...f.operators[0],source_id:'FOREIGN-SOURCE'};
 const html=renderBoardComparisonTable(f.board,{repairs:[r,{...f.repairs[1],pcba_sn:'FOREIGN-PCBA'}],operators:[foreign]});
 const repair=html.match(/<tr[^>]*data-source-view="3012"[\s\S]*?<\/tr>/)[0];
 assert.doesNotMatch(repair,/Operadora Gama/);assert.match(repair,/nome não comprovado/);
 assert.doesNotMatch(html,/FOREIGN-PCBA/);
 const h=f.board.history_2114[0];
 const observations=[h,{...h,source_id:'ANOTHER'},{...h,line_id:'TAN10103'},{...h,snapshot_id:'12'},{...h,snapshot_revision:17}];
 assert.equal(buildReuseHistoryTimeline({failures:observations}).length,5);
});
test('U1b: nested and raw 3022 duplicates preserve event metadata; contradictory actors stay unproven',()=>{
 const f=reuseTimelineFixture(),op=f.operators[0];
 const wrapper={...op,operator_id:undefined,operator_name:undefined,provenance:{adapter:{operator_evidence:op,operator_events:[op]}}};
 const events=buildReuseHistoryTimeline({failures:f.board.history_2114,operators:[wrapper]});
 const observed=events.filter(e=>e.source_view==='3022');
 assert.equal(observed.length,1);assert.equal(observed[0].event_id,'O0');assert.equal(observed[0].snapshot_revision,16);
 const html=renderBoardComparisonTable(f.board,{operators:[op,{...op,operator_name:'Nome contraditório'}]});
 assert.match(html,/Nomes conflitantes; autoria não comprovada/);
 const unknown=renderBoardComparisonTable(f.board,{operators:[{...op,operator_name:null}]});
 assert.match(unknown,/SYNTH-O0/);assert.match(unknown,/nome não comprovado/);
 const mixed={...wrapper,provenance:{adapter:{operator_evidence:{...op,source_id:'OTHER'}}}};
 assert.equal(buildReuseHistoryTimeline({failures:f.board.history_2114,operators:[mixed]}).filter(e=>e.source_view==='3022').length,0);
});
test('U1b: timestamps order events without filling missing clocks or mutating source',()=>{
 const f=reuseTimelineFixture(),input={failures:[...f.board.history_2114,...f.board.events],repairs:f.repairs,operators:f.operators};
 const before=structuredClone(input),events=buildReuseHistoryTimeline(input);
 assert.deepEqual(events.map(e=>e.record_id||e.row_key||e.event_id),['H0','R0','O0','H1','R1','C0','C1','H2']);
 assert.equal(events.at(-1).defect_time,null);assert.equal(events.at(-1).sort_at,null);
 assert.deepEqual(input,before);
});
test('U1b: a bound PCBA without history remains visible, without guessing Y/N or first use',()=>{
 const html=renderComponentComparisonTable(consolidateComponentHistory([{pcba_sn:'BOUND-EMPTY',role:'previous',failures:[]}]));
 assert.match(html,/BOUND-EMPTY/);assert.match(html,/Histórico não disponível/);assert.match(html,/Y\/N não comprovado/);
 assert.doesNotMatch(html,/1º uso|2º uso/);
});
test('U1b: repairs already loaded in the snapshot survive an unavailable local cache',()=>{
 const f=reuseTimelineFixture();
 f.board.history_2114[0].repair_evidence_3012=f.repairs;
 f.board.events[0].repair_evidence_3012=structuredClone(f.repairs);
 const html=renderBoardComparisonTable(f.board,{status:{'3012':'error'}});
 assert.equal((html.match(/data-reuse-3012-occurrence/g)||[]).length,2);
 assert.match(html,/Reparadora Alfa/);assert.match(html,/Reparador Beta/);
 assert.match(html,/indisponível.*preservadas/);
});
test('U1b: nested observation keeps its explicit origin and legacy operator field names',()=>{
 const f=reuseTimelineFixture();
 const entry={...f.scope,pcba_sn:f.board.sn,station:'A6900','Tran Time':'2026-11-10 08:30:00',
  'Employee ID':'SYNTH-LEGACY','Tran User Desc':'Pessoa legada'};
 const wrapper={pcba_sn:f.board.sn,event_id:'NESTED',provenance:{adapter:{operator_evidence:entry}}};
 const event=buildReuseHistoryTimeline({failures:f.board.history_2114,operators:[wrapper]}).find(e=>e.source_view==='3022');
 assert.equal(event.source_id,f.scope.source_id);assert.equal(event.snapshot_revision,16);
 assert.equal(event.actors[0].name,'Pessoa legada');
});
test('U1b: canonical and local copies of the same explicit 3022 event are shown once',()=>{
 const f=reuseTimelineFixture(),canonical={...f.operators[0],record_id:'CANONICAL-O0'};
 const local={...f.operators[0],snapshot_id:11,source_id:undefined,snapshot_revision:undefined,operator_role:'observed_process_operator'};
 let events=buildReuseHistoryTimeline({failures:f.board.history_2114,operators:[canonical,local]});
 assert.equal(events.filter(e=>e.source_view==='3022').length,1);
 assert.equal(events.find(e=>e.source_view==='3022').record_id,'CANONICAL-O0');
 events=buildReuseHistoryTimeline({failures:f.board.history_2114,operators:[canonical,{...local,snapshot_revision:17}]});
 assert.equal(events.filter(e=>e.source_view==='3022').length,2,'explicitly different revisions remain different observations');
});

test('snapshot and cache copies of one 3012 repair share a row and recover the explicit name',()=>{
 const f=reuseTimelineFixture();
 const partial={...f.repairs[0],repair_user_name:undefined,raw_ref:'sqlite:3012:R0'};
 const cached={...partial,raw_ref:undefined,raw:{repairUserDesc:'Nome registrado'}};
 const rows=buildReuseHistoryTimeline({repairs:[partial,cached,{...cached,row_key:'R1'}]});
 assert.equal(rows.length,2);
 assert.equal(rows.find(r=>r.row_key==='R0').actors[0].name,'Nome registrado');
 assert.equal(rows.find(r=>r.row_key==='R0').raw_ref,'sqlite:3012:R0');
 const conflict={...cached,repair_comment:'Revisão diferente'};
 assert.equal(buildReuseHistoryTimeline({repairs:[partial,conflict]}).length,2);
});

test('legacy 3022 code in Tran User does not shadow its explicit name; names stay on the same PCBA',()=>{
 const f=reuseTimelineFixture(), repair={...f.repairs[0],repair_user_name:undefined};
 const operator={pcba_sn:repair.pcba_sn,raw:{'Tran User Id':repair.repair_user,'Tran User':repair.repair_user,'Tran User Desc':'Pessoa do reparo'}};
 const html=renderBoardComparisonTable(f.board,{repairs:[repair],operators:[operator]});
 assert.match(html.match(/<tr[^>]*data-source-view="3012"[\s\S]*?<\/tr>/)[0],/Pessoa do reparo/);
});

test('durable 3022 passage with short operation and full terminal is only displayed once',()=>{
 const f=reuseTimelineFixture(),op={...f.operators[0],station:'A5160'};
 const events=buildReuseHistoryTimeline({pcbas:[f.board.sn],operators:[op,{...op,station:'TAN10101A516001'}]});
 assert.equal(events.length,1);
 assert.equal(buildReuseHistoryTimeline({pcbas:[f.board.sn],operators:[op,{...op,station:'TAN10102A516001'}]}).length,2);
});

test('historical named 3012 row resolves the same board and login; a different board cannot supply a name',()=>{
 const f=reuseTimelineFixture(),a=f.repairs[0],b={...a,row_key:'OLDER',repair_user_name:null};
 const timeline=repairs=>buildReuseHistoryTimeline({repairs,pcbas:[f.board.sn]}).find(e=>e.row_key==='OLDER').actors[0].name;
 assert.equal(timeline([a,b]),'Reparadora Alfa');
 assert.equal(timeline([{...a,pcba_sn:'OTHER'},b]),null);
 assert.equal(timeline([a,{...a,row_key:'THIRD',repair_user_name:'Conflict'},b]),null);
});

test('the compact table shows each mode once and preserves both AT and routine visits in evidence',()=>{
 const f=reuseTimelineFixture();
 f.board.history_2114=f.board.history_2114.slice(0,2);
 f.board.events=f.board.events.slice(0,1);
 const routine={...f.operators[0],event_id:'ROUTINE',station:'A5160'};
 const html=renderBoardComparisonTable(f.board,{repairs:f.repairs,operators:[...f.operators,routine]});
 const [compact,audit]=html.split('<details data-reuse-technical>');
 assert.equal((compact.match(/data-operational-source="3028"/g)||[]).length,1);
 assert.equal((compact.match(/data-operational-source="3012"/g)||[]).length,1);
 assert.doesNotMatch(compact,/3022|A6900|A5160|Export Repair|H01/);
 assert.match(audit,/A6900/);assert.match(audit,/A5160/);
 assert.match(html,/<details data-reuse-technical>/);
 assert.match(html,/data-reuse-3012-occurrence/);
});

test('compact cells preserve direct and standalone repairs and leave distinct repeats in technical evidence',()=>{
 const f=reuseFieldRecoveryFixture();
 const [html,audit]=renderBoardComparisonTable(f.board,{repairs:f.repairs,operators:f.operators}).split('<details data-reuse-technical>');
 const rows=[...html.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)].slice(1)
  .map(row=>[...row[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(cell=>cell[1]));
 assert.equal(rows.length,2);
 assert.doesNotMatch(html,/Somente no atendimento|Técnic[ao] (?:Alfa|Beta)/);
 const intervention=comment=>[...audit.matchAll(/<tr[^>]*data-source-view="3012"[\s\S]*?<\/tr>/g)].map(m=>m[0]).find(row=>row.includes(comment));
 assert.match(intervention('Somente no atendimento Alfa'),/10\/11\/2026 08:00:00[\s\S]*Técnica Alfa comprovada[\s\S]*09:00:00/);
 assert.match(intervention('Somente no atendimento Beta'),/11\/11\/2026 08:00:00[\s\S]*Técnico Beta por ID[\s\S]*10:00:00/);
 const lost=rows.find(c=>c[6].includes('Atendimento com falha sem hora'));
 assert.equal(lost[3],'—');assert.match(lost[4],/AT-S/);assert.match(lost[5],/11:00:00/);
 const direct=rows.find(c=>c[6].includes('Comentário direto'));
 assert.match(direct[2],/Analysis corroborated/);assert.match(direct[4],/AT-C/);
 assert.equal(rows.filter(c=>c[3].includes('15/11/2026 10:00:00')).length,1);
 assert.doesNotMatch(html,/Operador de rotina/);
});

test('an ambiguous or conflicting occurrence cannot consume independent repair records',()=>{
 const f=reuseFieldRecoveryFixture(),[first]=f.board.history_2114;
 const template={...f.repairs[0],repair_user:'AT-ONLY-ID',repair_user_name:null};
 const histories=[first,{...first,record_id:'SECOND-AT-SAME-INSTANT',hist_seq:42}];
 const cells=(history_2114,repairs)=>renderBoardComparisonTable({...f.board,history_2114,events:[]},{repairs})
  .split('<details data-reuse-technical>');
 for(const [history,candidate] of [
  [histories,template],
  [[first],{...template,snapshot_revision:17}],
  [[first],{...template,line_id:'TAN10102'}],
  [[first],{...template,repair_time:'2026-11-10 01:10:00'}],
  [[{...first,defect_time:'2026-11-10 08:00'}],template],
 ]){
  const [compact,audit]=cells(history,[candidate]);
  assert.equal((compact.match(/data-operational-failure-row/g)||[]).length,1);
  assert.match(compact,/<tr[^>]*data-operational-source="3012"[\s\S]*?AT-ONLY-ID[\s\S]*?Sem associação individual/);
  assert.doesNotMatch(compact,/MainBoard/);
  assert.match(audit,/MainBoard/);
 }
 const sameOccurrence=[template,{...template,row_key:'SECOND-REPAIR',repair_comment:'Second intervention',repair_time:'2026-11-10 10:20:00',repair_user:'SECOND-ID'}];
 const [twoRepairs,audit]=cells([first],sameOccurrence);
 assert.equal((twoRepairs.match(/Falha identificada · atendimento separado/g)||[]).length,1);
 assert.match(twoRepairs,/SECOND-ID[\s\S]*10:20:00[\s\S]*Second intervention/);
 assert.doesNotMatch(twoRepairs,/AT-ONLY-ID|MainBoard/);
 assert.equal((audit.match(/data-source-view="3012"/g)||[]).length,2);
 assert.match(audit,/AT-ONLY-ID/);assert.match(audit,/SECOND-ID/);
});

test('known technician login is resolved across boards and lines only inside the same reuse identity domain',()=>{
 const f=reuseFieldRecoveryFixture(),scope=f.scope,source=scope.source_id;
 const known={...f.repairs[0],pcba_sn:'EARLIER-BOARD',line_id:'TAN10102',repair_user:'MES-LAB-AT',repair_user_name:'Técnico comprovado'};
 const repair={...f.repairs[1],repair_user:'MES-LAB-AT'};
 const display=(candidate,people)=>renderBoardComparisonTable({...f.board,events:[]},{repairs:[candidate],
  identityNames:people,identitySource:source}).split('<details data-reuse-technical>')[0];
 const {pcba_sn,...witness}=known;
 const person={operator_id:witness.repair_user,operator_name:witness.repair_user_name,source_id:source,line_id:known.line_id};
 assert.match(display(repair,[person]),/Técnico comprovado/);
 assert.doesNotMatch(display(repair,[{...person,source_id:'FOREIGN'}]),/Técnico comprovado/);
 assert.doesNotMatch(display(repair,[person,{...person,operator_name:'Outro nome'}]),/Técnico comprovado|Outro nome/);
 assert.match(display({...repair,repair_user_name:'Nome direto'},[person]),/Nome direto/);
 assert.doesNotMatch(display({...repair,source_id:'FOREIGN'},[person]),/Técnico comprovado/);
});

test('one 3028/3012 repair with name in the legacy User field is shown once even if another intervention exists',()=>{
 const f=reuseFieldRecoveryFixture(),original=f.board.events[0];
 const current={...original,repair_user:'Pessoa do laboratório'};
 const same={...f.repairs[0],row_key:'MATCHED',defect_code:current.defect_code,defect_time:current.defect_time,
  repair_time:current.repair_time,repair_comment:current.repair_comment,repair_user:'AT-SAME',repair_user_name:'Pessoa do laboratório'};
 const distinct={...same,row_key:'DIFFERENT',repair_time:'2026-11-15 12:10:00',repair_comment:'Atendimento realmente distinto'};
 const conflicting={...same,row_key:'CONFLICT',repair_user:'AT-DIFFERENT',repair_user_name:'Outra pessoa',repair_comment:'Comentário de outro atendimento'};
 const html=renderBoardComparisonTable({...f.board,events:[current]},{repairs:[same,distinct,conflicting]});
 const compact=html.split('<details data-reuse-technical>')[0];
 const row=compact.match(/<tr[^>]*data-operational-source="3028"[\s\S]*?<\/tr>/)?.[0];
 assert.match(row,/AT-SAME/);
 assert.match(row,/Falha atual/);
 assert.equal((compact.match(/Comentário direto 3028/g)||[]).length,1);
 assert.doesNotMatch(compact,/Atendimento realmente distinto|Comentário de outro atendimento/);
 const audit=html.split('<details data-reuse-technical>')[1];
 for(const fact of ['MATCHED','Atendimento realmente distinto','Comentário de outro atendimento'])assert.match(audit,new RegExp(fact));
});

test('Export Repair remains in evidence with its source copies and separate visits',()=>{
 const f=reuseFieldRecoveryFixture();
 const stamp='2026-11-25T02:02:28Z';
 const root={...f.operators[1],station:'A6900',operation_name:'Export Repair',event_id:'E-SAME',event_time:stamp,hist_seq:7};
 const canonical={...root,record_id:'CANONICAL',raw_ref:'sqlite:canonical:event',provenance:{adapter:{operator_events:[root]}}};
 const local={...root,raw_ref:'sqlite:legacy:event',snapshot_revision:null,event_time:'2026-11-24T23:02:28-03:00'};
 const distinct={...local,event_id:'E-DISTINCT',hist_seq:8,raw_ref:'sqlite:legacy:distinct'};
 const html=renderBoardComparisonTable(f.board,{operators:[canonical,local,distinct]});
 const [compact,audit]=html.split('<details data-reuse-technical>');
 assert.doesNotMatch(compact,/Export Repair|data-operational-source="3022"/);
 assert.equal((audit.match(/data-source-view="3022"/g)||[]).length,3);
});

test('all native 3022 sequences and lines stay visible in technical evidence',()=>{
 const f=reuseFieldRecoveryFixture();
 const a={...f.operators[1],operation_name:'Export Repair',event_id:'A',hist_seq:7};
 const b={...a,event_id:'B',snapshot_id:'22',snapshot_revision:3};
 const c={...b,event_id:'C',hist_seq:8};
 const d={...b,event_id:'D',line_id:'TAN10102',station:'TAN10102A690001'};
 const [main,technical]=renderBoardComparisonTable(f.board,{operators:[a,b,c,d]}).split('<details data-reuse-technical>');
 assert.doesNotMatch(main,/Export Repair|data-operational-source="3022"/);
 assert.equal((technical.match(/data-source-view="3022"/g)||[]).length,4);
});
