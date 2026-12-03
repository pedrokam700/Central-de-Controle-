// Synthetic events only. Repeated fault codes never identify a repair/visit.
export function reuseTimelineFixture(){
 const scope={source_id:'SYNTH-SOURCE',snapshot_id:'11',snapshot_revision:16,line_id:'TAN10101'};
 const pcba_sn='SYNTH-PCBA-A';
 const history=[
  {...scope,pcba_sn,source_view:'2114',record_id:'H0',hist_seq:0,defect_code:'D1',defect_desc:'Repeated fault',defect_time:'2026-11-10 08:00:00',defect_type:'MainBoard',repair_status:'Y',defect_user:'SYNTH-F0',defect_user_name:'Autor histórico zero'},
  {...scope,pcba_sn,source_view:'2114',record_id:'H1',hist_seq:1,defect_code:'D1',defect_desc:'Repeated fault',defect_time:'2026-11-11 08:00:00',defect_type:'Phone Disassembly',repair_status:'N',defect_user:'SYNTH-F1',defect_user_name:'Autor histórico um'},
  {...scope,pcba_sn,source_view:'2114',record_id:'H2',hist_seq:2,defect_code:'D2',defect_desc:'Undated fault',defect_time:null,defect_type:'Phone Battery Cover',repair_status:'Y'}];
 const events=[
  {...scope,pcba_sn,source_view:'3028',record_id:'C0',defect_key:'K0',defect_code:'D1',defect_desc:'Current fault one',defect_time:'2026-11-15 10:00:00'},
  {...scope,pcba_sn,source_view:'3028',record_id:'C1',defect_key:'K1',defect_code:'D1',defect_desc:'Current fault two',defect_time:'2026-11-16 10:00:00'}];
 const repairs=[
  {...scope,pcba_sn,source_view:'3012',row_key:'R0',defect_code:'D1',defect_desc:'Repeated fault',defect_time:'2026-11-10 08:05:00',repair_time:'2026-11-10 09:00:00',repair_user:'SYNTH-R0',repair_user_name:'Reparadora Alfa',repair_comment:'Comentário completo Alfa\nSegunda linha Alfa'},
  {...scope,pcba_sn,source_view:'3012',row_key:'R1',defect_code:'OTHER',defect_desc:'Independent repair',defect_time:'2026-11-12 08:05:00',repair_time:'2026-11-12 09:00:00',repair_user:'SYNTH-R1',repair_user_name:'Reparador Beta',repair_comment:'Comentário independente Beta <seguro>'}];
 const operators=[{...scope,pcba_sn,source_view:'3022',event_id:'O0',hist_seq:20,station:'A6900',event_time:'2026-11-10 08:30:00',operator_id:'SYNTH-O0',operator_name:'Operadora Gama',operator_role:'observed_process_operator'}];
 const board={sn:pcba_sn,history_2114:history,events};
 const snapshot={...scope,revision:16,occurrences:events,pcba_history:{records:history},
  material_trace:{records:[{...scope,record_id:'B0',current_pcba_sn:pcba_sn,item_sn:'SYNTH-MATERIAL',item_type:'Screen',current_defect_key:'K0',defect_code:'D1',defect_time:events[0].defect_time,
    previous_pcbas_json:'["SYNTH-PCBA-OLD"]',usage_status:'Y',bind_time_utc:'2026-11-09T10:00:00Z'}]},
  process_timeline:{events:operators},insights:{ready:true,drilldowns:{}}};
 return {scope,board,snapshot,repairs,operators};
}

// Independent repeats, one corroborated 2114/3028 event, an unlinked
// intervention and an AT passage with no recorded defect clock.
export function reuseFieldRecoveryFixture(){
 const f=reuseTimelineFixture(),pcba_sn=f.board.sn,scope=f.scope;
 const [first,second,undated]=f.board.history_2114;
 const current={...f.board.events[0],occurrence_id:'CURRENT',defect_key:'CURRENT-KEY',
  defect_code:'JG05-FS54',defect_desc:'Poor airtightness: Deco',
  repair_user:'AT-C',repair_time:'2026-11-15 11:00:00',repair_comment:'Comentário direto 3028'};
 const mirror={...current,source_view:'2114',record_id:'MIRROR',repair_user:null,repair_comment:null,
  repair_time:null,hist_seq:8,defect_type:'Analysis corroborated'};
 const earlier={...first,defect_code:'JG05-FS54',defect_desc:'Poor airtightness: Deco'};
 const same={...second,defect_code:earlier.defect_code,defect_desc:earlier.defect_desc};
 const family={...undated,defect_code:'JG05-FS01',defect_desc:'Poor airtightness: TP glue NG'};
 const repairs=[
  {...scope,pcba_sn,row_key:'R-EXACT-1',defect_code:earlier.defect_code,
   defect_time:'2026-11-10T11:00:00Z',repair_time:'2026-11-10 09:00:00',
   repair_user:'AT-E1',repair_user_name:'Técnica Alfa comprovada',repair_comment:'Somente no atendimento Alfa'},
  {...scope,pcba_sn,row_key:'R-EXACT-2',defect_code:same.defect_code,
   defect_time:same.defect_time,repair_time:'2026-11-11 10:00:00',
   repair_user:'AT-E2',repair_comment:'Somente no atendimento Beta'},
  {...scope,pcba_sn,row_key:'R-UNLINKED',defect_code:family.defect_code,
   defect_desc:family.defect_desc,repair_time:'2026-11-12 11:00:00',
   repair_user:'AT-S',repair_comment:'Atendimento com falha sem hora'},
 ];
 return {...f,board:{...f.board,history_2114:[earlier,same,family,mirror],events:[current]},
  repairs,operators:[
   {...f.operators[0],event_id:'NON-AT-ID',station:'A5160',operator_id:'AT-E2',operator_name:'Técnico Beta por ID'},
   {...f.operators[0],event_id:'AT-VISIT',station:'TAN10101A690001',operator_id:'O-AT',operator_name:'Operadora da passagem AT'},
   {...f.operators[0],event_id:'ROUTINE',station:'A5200',operator_id:'O-OTHER',operator_name:'Operador de rotina'}
  ]};
}
export function reuseDuplicatesFixture(){
 const scope={source_id:'LAB-DUP',line_id:'TAN10102',snapshot_id:'35',snapshot_revision:7};
 const linked=Array.from({length:5},(_,i)=>'LAB-OLD-'+(i+1));
 const pcba_sn='LAB-CURRENT',past=linked[0];
 const current={...scope,pcba_sn,defect_code:'GN01-TX02',defect_time:'2026-12-02 16:07:27',source_view:'3028'};
 const material=(item_sn,item_type,n)=>({...scope,pcba_sn,item_sn,item_type,material_use_index:n,known_use_count:n,
  defect_code:current.defect_code,defect_time:current.defect_time,previous_pcbas:n===6?linked:[]});
 const links=[material('LAB-SIX','UBoard',6),material('LAB-A','ABoard',2),material('LAB-TOP','TopCover',2),
  material('LAB-SIX','CBoard',2),material('LAB-SIX','上盖SpecialCover',2)];
 const aliases=[material('LAB-SIX','U板UBoard',6),material('LAB-A','A板ABoard',2),material('LAB-TOP','上盖TopCover',2)];
 const h=(record_id,defect_code,hist_seq,extra={})=>({...scope,pcba_sn:past,source_view:'2114',
  record_id,defect_code,hist_seq,defect_type:'Phone_Disassembly',...extra});
 const history=[
  h('PROVEN','GN01-TX02',1,{defect_key:'LAB-EXACT'}),
  h('UNCERTAIN','GN01-TX02',2),
  h('ANT','ANT_TEST',3),
  h('SCREW','JG04-BC02',4),
  h('SEPARATE','GN01-TX02',5,{defect_time:'2026-11-04 08:00:00'}),
  h('OTHER','JG05-FS08',6),
  h('FOREIGN','GN01-TX02',7,{source_id:'LAB-OTHER'})
 ];
 const repair=(row_key,defect_code,day,extra={})=>({...scope,pcba_sn:past,row_key,defect_code,
  defect_time:'2026-11-'+day+' 08:00:00',repair_time:'2026-11-'+day+' 09:00:00',
  repair_user:'LAB-REPAIR',repair_user_name:'Técnica Laboratório',repair_comment:'Comentário '+row_key,...extra});
 const repairs=[
  repair('FIRST','GN01-TX02','01',{defect_key:'LAB-EXACT'}),
  repair('SECOND','GN01-TX02','02'),
  repair('ANT','ANT_TEST','03'),
  repair('SCREW','JG04-BC02','05')
 ];
 const snapshot={...scope,occurrences:[current],pcba_history:{records:history},material_trace:{records:links},
  insights:{drilldowns:{material_analysis:aliases}}};
 return {snapshot,history,current,repairs,past};
}

export function reuseOperationalFixture(){
 const f=reuseDuplicatesFixture(),material=f.snapshot.material_trace.records[1];
 const labels=['Screen','显示屏Screen','Rear camera 2','后置RearCam2','Rear secondary camera'];
 f.snapshot.material_trace.records.push(...labels.map(item_type=>({...material,item_sn:'LAB-OPTICS',item_type})));
 // Typical historic cache rows may lack a repair time. Neither that nor
 // a separate native 2114 occurrence can create a second operational row.
 f.repairs.find(r=>r.row_key==='ANT').repair_time=null;
 f.repairs.find(r=>r.row_key==='SECOND').repair_user_name='Técnico diferente';
 const operators=[{pcba_sn:f.current.pcba_sn,operation_name:'Export Repair',station:'A6900',
  event_id:'PASSAGE',event_time:'2026-12-02T22:12:08Z',operator_id:'LAB-OPERATOR'}];
 return {...f,operators};
}
