// Presentation of source observations only: no physical reuse classification,
// occurrence/repair join, clock inference, or MES access.
import {compatibleExplicitLineage,parseFailureInstant} from './production-evidence.mjs';
import {productKey} from './contract.mjs';
import {projectRepairTechnicianNames} from '../console-sn-repair-evidence.mjs';
const text=v=>String(v??'').trim();
const field=(r,...keys)=>keys.map(k=>r?.[k]).find(v=>v!==undefined&&v!==null&&text(v)!=='')??null;
const rawOf=r=>r?.raw?.raw||r?.raw||{};
const read=(r,...keys)=>field(r,...keys)??field(rawOf(r),...keys);
const repairIds=['repair_user','Repair User','repairUser','repair_technician_id'];
const repairNames=['repair_technician_name','repair_user_name','Repair User Name','RepairUserName','repairUserName','Repair User Desc','repair_user_desc','repairUserDesc'];
const operatorIds=['operator_id','Tran User Id','Tran User ID','Transaction User Id','Operator ID','Employee ID','User Id'];
const operatorNames=['operator_name','tran_user_name','Tran User','Tran User Name','Transaction User Name','Operator Name','Employee Name','User Name','Tran User Desc','User Full Name'];
const pcba=r=>text(read(r,'pcba_sn','PCBA','Lot Id','current_pcba_sn'));
const meta=r=>({source_id:field(r,'source_id')??r.provenance?.source_id??null,
 line_id:field(r,'line_id','line')??field(r.provenance,'line_id','line'),
 snapshot_id:r.snapshot_id??null,snapshot_revision:r.snapshot_revision??r.revision??null,
 period:r.period??r.provenance?.period??null,raw_ref:r.raw_ref??null});
const person=(r,role,idKeys,nameKeys)=>{
 const id=text(read(r,...idKeys)),name=text(read(r,...nameKeys));
 return id||name?{role,id:id||null,name:name&&name.toUpperCase()!==id.toUpperCase()?name:null}:null;
};
export function reuseHistoryIdentity(row={}){
 const source=row.source_view||row.source||'';
 // Content accompanies IDs: contradictory same-ID observations are retained,
 // rather than choosing a person's name or silently dropping a revision.
 return JSON.stringify([source,pcba(row),meta(row),
  row.record_id??null,row.event_id??null,row.row_key??null,row.defect_key??null,row.occurrence_id??null,
  read(row,'hist_seq','Hist Seq','Defect Hist Seq'),
  read(row,'defect_code','Defect Code'),read(row,'defect_desc','Defect Description'),
  read(row,'defect_time','Defect Time'),read(row,'event_time','Tran Time'),read(row,'repair_time','Repair Time','repairTime'),
  read(row,'defect_type','Defect Type'),read(row,'repair_status','Repair Status'),
  read(row,'defect_user','Defect User'),read(row,'defect_user_name','Defect User Name'),
  read(row,...repairIds),read(row,...repairNames),
  read(row,...operatorIds),read(row,...operatorNames),
  read(row,'station','operation_code','Working Oper Code'),row.operator_role??null,
  read(row,'repair_comment','Repair Comment','repairComment'),row.actors??null,
  row.usage_status??null,row.bind_time_utc??null,row.unbind_time_utc??null,row.role??null]);
}
function processObservations(rows){
 const observations=rows.flatMap(wrapper=>{
  const adapter=wrapper.provenance?.adapter||{};
  const entries=[wrapper,adapter.operator_evidence,...(adapter.operator_events||[])].filter(Boolean);
  const staff=entries.filter(e=>read(e,...operatorIds)||read(e,...operatorNames));
  return (staff.length?staff:[wrapper]).filter(entry=>{
   const a=meta(wrapper),b=meta(entry);
   return (!pcba(wrapper)||!pcba(entry)||pcba(wrapper)===pcba(entry))&&
    ['source_id','line_id'].every(k=>!a[k]||!b[k]||a[k]===b[k]);
  }).map(entry=>({
   ...wrapper,...entry,pcba_sn:pcba(entry)||pcba(wrapper),source_view:'3022',
   // A nested actor cannot erase explicit observation lineage or its event ID.
   ...Object.fromEntries(Object.entries(meta(wrapper)).map(([key,value])=>[key,value??meta(entry)[key]])),record_id:wrapper.record_id??entry.record_id,
   event_id:wrapper.event_id??entry.event_id,
   hist_seq:read(wrapper,'hist_seq','Hist Seq','History Seq','Sequence','Seq')??adapter.hist_seq??read(entry,'hist_seq','Hist Seq','History Seq','Sequence','Seq'),
   event_time:wrapper.event_time??read(entry,'event_time','Tran Time','Transaction Time','Event Time'),
   operator_id:read(entry,...operatorIds),operator_name:read(entry,...operatorNames),
   station:read(entry,'operation_code','Working Oper Code','station')??wrapper.station,
   station_id:read(entry,'station')??wrapper.station,
  }));
 });
 // /local/sn can return the SAME durable event_id without the canonical
 // transport's record_id/revision. Coalesce only that explicit event identity
 // and compatible facts; never use a PCBA/code/time heuristic for this.
 const result=[],byId=new Map();
 const compatible=(a,b)=>{
  const left=meta(a),right=meta(b);
  const identityValue=(key,value)=>['snapshot_id','snapshot_revision'].includes(key)?String(value):JSON.stringify(value);
  if(Object.keys(left).some(k=>left[k]!==null&&right[k]!==null&&identityValue(k,left[k])!==identityValue(k,right[k])))return false;
  const [short,long]=[text(a.station),text(b.station)].sort((x,y)=>x.length-y.length);
  const line=left.line_id||right.line_id;
  if(short&&short!==long&&!(line&&/^A[0-9]{4}$/.test(short)&&long.startsWith(line+short)&&/^\d+$/.test(long.slice((line+short).length))))return false;
  return ['record_id','hist_seq','operator_id','operator_name','operator_role','event_time'].every(k=>
   !text(a[k])||!text(b[k])||text(a[k])===text(b[k]));
 };
 for(const row of observations){
  const durable=row.event_id||row.raw_ref;
  const key=durable?JSON.stringify([pcba(row),durable]):null;
  const previous=key?(byId.get(key)||[]).find(old=>compatible(old,row)):null;
  if(previous){
   for(const [k,v] of Object.entries(row))if(previous[k]===undefined||previous[k]===null||previous[k]==='')previous[k]=v;
   continue;
  }
  result.push(row);
  if(key){if(!byId.has(key))byId.set(key,[]);byId.get(key).push(row);}
 }
 return result;
}
// Snapshot and local cache project different subsets of the same durable 3012 row.
function mergeRepairCopies(rows){
 const buckets=new Map(),unkeyed=[];
 const fields=['record_id','repair_technician_id','repair_user_name','defect_user_name','reason_code','repair_status','defect_code','defect_desc','defect_time','repair_time','repair_code','repair_desc',
  'repair_user','repair_technician_name','repair_comment','defect_user','hist_seq','repaired_location','reason_desc',
  'defect_key','current_occurrence_id'];
 for(const row of rows){
  if(!row.row_key){unkeyed.push(row);continue;}
  const key=JSON.stringify([pcba(row),row.row_key]);
  if(!buckets.has(key))buckets.set(key,[]);
  buckets.get(key).push(row);
 }
 const result=[...unkeyed];
 for(const copies of buckets.values()){
  const merged=[];
  // Start with the best identified revisions. An unscoped copy that could
  // belong to two contradictory revisions must not bridge them.
  const rank=r=>Object.values(meta(r)).filter(v=>v!=null).length;
  for(const row of copies.sort((a,b)=>rank(b)-rank(a))){
   const values=r=>({...meta(r),...Object.fromEntries(fields.map(k=>[k,r[k]]))});
   const current=values(row);
   const matches=merged.filter(old=>Object.entries(values(old)).every(([k,v])=>
    v==null||v===''||current[k]==null||current[k]===''||
    (typeof v==='object'?JSON.stringify(v)===JSON.stringify(current[k]):text(v)===text(current[k]))));
   if(matches.length!==1){merged.push({...row,...meta(row)});continue;}
   const target=matches[0];
   for(const [k,v] of Object.entries({...row,...meta(row)}))if(target[k]==null||target[k]==='')target[k]=v;
  }
  result.push(...merged);
 }
 return result;
}
export function buildReuseHistoryTimeline({failures=[],repairs=[],operators=[],bindings=[],pcbas=[],identitySource,identityNames=[]}={}){
 const boards=new Set((pcbas.length?pcbas:[...failures,...bindings,...repairs].map(pcba)).filter(Boolean));
 const process=processObservations(operators).filter(r=>boards.has(pcba(r)));
 const cacheRows=repairs.filter(r=>boards.has(pcba(r)));
 const direct=failures.filter(row=>read(row,...repairIds));
 const resolve=[...cacheRows,...direct].map(row=>({...row,repair_user:read(row,...repairIds)}));
 const names=projectRepairTechnicianNames(resolve,operators,{identitySource,identityNames});
 const named=mergeRepairCopies(names.slice(0,cacheRows.length));
 const directRows=new Map(direct.map((row,index)=>[row,names[cacheRows.length+index]]));
 const input=[...failures.map(row=>directRows.get(row)||row),...named.map(r=>({...r,source_view:'3012'})),...process];
 // A physically linked board with no available history still needs an explicit
 // context row. It must not disappear or acquire a fabricated zero history.
 const represented=new Set(failures.filter(row=>read(row,'defect_code','Defect Code')).map(pcba));
 input.push(...bindings.filter(b=>!represented.has(pcba(b))).map(b=>({...b,source_view:'3074'})));
 const seen=new Set(),result=[];
 for(const row of input){
  const source_view=row.source_view||row.source;
  if(!['2114','3028','3012','3022','3074'].includes(source_view)||!boards.has(pcba(row)))continue;
  const authors=source_view==='3022'?[person(row,'process_operator',operatorIds,operatorNames)]:[
   person(row,'repair_user',repairIds,repairNames),
   ...(['2114','3028'].includes(source_view)?[person(row,'defect_author',['defect_user','Defect User'],['defect_user_name','Defect User Name'])]:[])
  ];
  const event={...row,...meta(row),source_view,pcba_sn:pcba(row),actors:authors.filter(Boolean),
   hist_seq:read(row,'hist_seq','Hist Seq','Defect Hist Seq'),
   defect_code:read(row,'defect_code','Defect Code'),defect_desc:read(row,'defect_desc','Defect Description'),
   defect_type:read(row,'defect_type','Defect Type'),repair_status:read(row,'repair_status','Repair Status'),
   defect_time:read(row,'defect_time','Defect Time'),repair_time:read(row,'repair_time','Repair Time','repairTime'),
   event_time:source_view==='3022'?read(row,'event_time','Tran Time'):null,
   repair_comment:read(row,'repair_comment','Repair Comment','repairComment'),
   bindings:bindings.filter(b=>pcba(b)===pcba(row)&&compatibleExplicitLineage(meta(b),meta(row)))};
  const key=reuseHistoryIdentity(event);if(seen.has(key))continue;seen.add(key);
  event.identity=key;
  // Keep all three clocks intact. Only choose a sort key, never fill a field.
  const clock=source_view==='3022'?event.event_time:source_view==='3074'?row.bind_time_utc||row.unbind_time_utc:event.defect_time;
  event.sort_at=parseFailureInstant(clock)??(source_view==='3012'?parseFailureInstant(event.repair_time):null);
  result.push(event);
 }
 const identities=new Map();
 for(const e of result)for(const a of e.actors){
  const key=JSON.stringify([e.source_view,e.pcba_sn,meta(e),e.record_id||e.event_id||e.row_key||e.hist_seq,
   e.defect_time,e.event_time,e.repair_time,a.role,a.id]);
  if(!identities.has(key))identities.set(key,[]);
  identities.get(key).push(a);
 }
 for(const actors of identities.values())if(new Set(actors.map(a=>a.name).filter(Boolean)).size>1)
  actors.forEach(a=>a.name_conflict=true);
 return result.sort((a,b)=>{
  if(a.sort_at!==null||b.sort_at!==null)return a.sort_at===null?1:b.sort_at===null?-1:a.sort_at-b.sort_at||secondary(a,b);
  return secondary(a,b);
 });
}
function secondary(a,b){
 // Hist Seq has meaning only inside the same source/board/observation scope.
 const scope=e=>{const {raw_ref,...rest}=meta(e);return JSON.stringify(rest);};
 if(a.source_view===b.source_view&&a.pcba_sn===b.pcba_sn&&scope(a)===scope(b)&&
    a.hist_seq!==null&&b.hist_seq!==null)return Number(a.hist_seq)-Number(b.hist_seq);
 return 0;
}

const primaryFault=e=>['2114','3028'].includes(e.source_view)&&Boolean(e.defect_code);
const repairing=e=>e.actors.find(actor=>actor.role==='repair_user');
const exactClock=value=>/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:[Zz]|[+-]\d{2}:?\d{2})?$/.test(text(value))
 ?parseFailureInstant(value):null;
const defectCode=e=>text(e.defect_code).toUpperCase();
const product=e=>productKey(e.product||e.product_model);
const durableId=e=>e.occurrence_id||(e.source_view==='3012'&&
 (e.occurrence_match==='proven'||e.repair_confirmed===true&&e.association==='exact_occurrence')
 ?e.current_occurrence_id:null);
const conflict=(a,b)=>Boolean(text(a)&&text(b)&&text(a)!==text(b));
const idKeys=e=>{
 const tokens=[];
 const failure=exactClock(e.defect_time);
 if(durableId(e))tokens.push(['occurrence',durableId(e)]);
 if(primaryFault(e)&&e.record_id)tokens.push(['occurrence',e.record_id]);
 if(e.defect_key)tokens.push(['key',e.defect_key]);
 if(failure!==null&&defectCode(e))tokens.push(['defect',defectCode(e),failure]);
 return tokens.map(token=>JSON.stringify([e.pcba_sn,...token]));
};
function byIdentity(rows){
 const index=new Map();
 for(const row of rows)for(const key of idKeys(row)){
  if(!index.has(key))index.set(key,[]);
  index.get(key).push(row);
 }
 return index;
}
function matching(row,index){
 return [...new Set(idKeys(row).flatMap(key=>index.get(key)||[]))].filter(candidate=>compatibleOccurrenceFacts(row,candidate));
}
function compatibleOccurrenceFacts(row,candidate){
 if(!compatibleExplicitLineage(row,candidate)||conflict(durableId(row),durableId(candidate))||
    conflict(row.defect_key,candidate.defect_key)||conflict(defectCode(row),defectCode(candidate))||
    conflict(product(row),product(candidate)))return false;
 const a=parseFailureInstant(row.defect_time),b=parseFailureInstant(candidate.defect_time);
 return a===null||b===null||a===b;
}
function sameRepairFacts(existing,repair){
 const performed=parseFailureInstant(existing.repair_time),other=parseFailureInstant(repair.repair_time);
 const compatible=!conflict(repairing(existing)?.id?.toUpperCase(),repairing(repair)?.id?.toUpperCase())&&
  !conflict(repairing(existing)?.name?.toUpperCase(),repairing(repair)?.name?.toUpperCase())&&
  !conflict(existing.repair_comment,repair.repair_comment)&&
  (!existing.repair_time||!repair.repair_time||
   (performed!==null&&other===performed)||existing.repair_time===repair.repair_time);
 const hasEvidence=e=>Boolean(repairing(e)||e.repair_comment||e.repair_time);
 // A common defect does not imply that two interventions are the same.
 return compatible&&(!hasEvidence(existing)||!hasEvidence(repair)||performed!==null&&performed===other);
}
// Old 3028 exports can store a display name in Repair User. Accept it
// as the same actor only when 3012 supplies the explicit ID/name pair
// and independently corroborates the full repair instant and comment.
const nameKey=value=>text(value).normalize('NFKC').replace(/\s+/g,' ').toUpperCase();
function legacyNamed3028(failure,repair){
 const original=repairing(failure),witness=repairing(repair);
 return failure.source_view==='3028'&&repair.source_view==='3012'&&original?.id&&!original.name&&
  witness?.id&&witness.name&&!witness.name_conflict&&/\s/u.test(original.id)&&
  nameKey(original.id)===nameKey(witness.name)&&text(failure.repair_comment)&&
  text(failure.repair_comment)===text(repair.repair_comment);
}
function sameIntervention(failure,repair){
 const at=exactClock(failure.repair_time),left=repairing(failure),right=repairing(repair);
 if(at===null||at!==exactClock(repair.repair_time)||conflict(failure.repair_code,repair.repair_code))return false;
 if(legacyNamed3028(failure,repair))return true;
 return Boolean(left?.id&&nameKey(left.id)===nameKey(right?.id)&&sameRepairFacts(failure,repair));
}
function complement(source,extra){
 const original=repairing(source),witness=repairing(extra);
 const isLegacyName=legacyNamed3028(source,extra);
 let actor=original||witness;
 if(original&&witness){
  actor={role:'repair_user',id:isLegacyName?witness.id:original.id||witness.id,name:original.name||witness.name,
   name_conflict:Boolean(original.name_conflict||witness.name_conflict)};
 }
 return {...source,repair_time:source.repair_time||extra.repair_time,
  repair_comment:source.repair_comment||extra.repair_comment,
  repair_source:(original?.name||!witness?source.repair_source||source.source_view:extra.source_view),
  actors:[...source.actors.filter(person=>person.role!=='repair_user'),...(actor?[actor]:[])]};
}
function relevantProcess(row){
 const terminal=text(row.station).toUpperCase();
 return /^A69\d{2}$/.test(terminal)||/^TAN\d+A69\d{2}\d*$/.test(terminal)||
    /^REPAIR END$/i.test(text(row.event_group||row.provenance?.adapter?.event_group))||Boolean(row.repair_comment);
}

function visitInstant(row){
 const stamp=text(row.event_time);
 // The MES 3022 grid and the old process_events clock use naive UTC.
 return exactClock(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(stamp)?stamp:stamp.replace(' ','T')+'Z');
}
function visitStation(row){
 const station=text(row.station).toUpperCase(),line=text(row.line_id).toUpperCase();
 const qualified=/^(TAN\d{5})(A\d{4})\d+$/.exec(station);
 return qualified&&(!line||qualified[1]===line)?qualified[2]:station;
}
function collapseOperationalVisits(rows){
 const all=[],copies=new Map();
 for(const row of rows){
  if(row.source_view!=='3022'){all.push(row);continue;}
  const instant=visitInstant(row),operator=row.actors.find(a=>a.role==='process_operator');
  const nativeKey=instant!==null&&text(row.hist_seq)&&operator?.id&&row.source_id&&visitStation(row)
   ?JSON.stringify(['native',row.source_id,row.pcba_sn,text(row.hist_seq),instant,visitStation(row),nameKey(operator.id)]):null;
  const eventKey=row.event_id?JSON.stringify(['event',row.pcba_sn,row.event_id]):null;
  const keys=[eventKey,nativeKey].filter(Boolean);
  const previous=[...new Set(keys.flatMap(key=>copies.get(key)||[]))].filter(index=>{
   const candidate=all[index],person=candidate.actors.find(a=>a.role==='process_operator');
   const operation=r=>{const label=nameKey(r.operation_name||r.process);return label===visitStation(r)?'':label;};
   const sameEvent=candidate.event_id&&candidate.event_id===row.event_id;
   const sameNative=nativeKey&&text(candidate.hist_seq)&&text(candidate.hist_seq)===text(row.hist_seq)&&
    candidate.source_id===row.source_id&&operation(candidate)&&operation(candidate)===operation(row);
   const compatible=sameEvent?compatibleExplicitLineage(candidate,row):
    !conflict(candidate.source_id,row.source_id)&&!conflict(candidate.line_id,row.line_id);
   if(!compatible||conflict(product(candidate),product(row))||
      conflict(visitStation(candidate),visitStation(row))||conflict(candidate.hist_seq,row.hist_seq)||
      conflict(nameKey(person?.id),nameKey(operator?.id))||conflict(nameKey(person?.name),nameKey(operator?.name))||
      conflict(operation(candidate),operation(row))||conflict(candidate.repair_comment,row.repair_comment)||
      !((instant!==null&&visitInstant(candidate)===instant)||
        (candidate.event_id===row.event_id&&text(candidate.event_time)===text(row.event_time))))return false;
   return Boolean(sameEvent||sameNative);
  });
  let index=all.length;
  if(previous.length===1){
   [index]=previous;
   const candidate=all[index];
   const known=candidate.actors.find(a=>a.role==='process_operator');
   all[index]={...candidate,actors:operator&&(!known||!known.name&&operator.name)
    ?[{...operator,id:operator.id||known?.id}]:candidate.actors,
    operation_name:candidate.operation_name||row.operation_name,
    repair_comment:candidate.repair_comment||row.repair_comment};
  }else all.push(row);
  for(const key of keys){
   if(!copies.has(key))copies.set(key,[]);
   if(!copies.get(key).includes(index))copies.get(key).push(index);
  }
 }
 return all;
}

// A compact display joins corroborating observations without rewriting the
// evidence or the reuse model. Other interventions retain their own row.
export function buildReuseOperationalRows(rows,{compactComponentHistory=false}={}){
 const current=rows.filter(e=>e.source_view==='3028'&&primaryFault(e));
 const history=rows.filter(e=>e.source_view==='2114'&&primaryFault(e));
 const historyIndex=byIdentity(history),currentIndex=byIdentity(current);
 const folded=new Set(),details=new Map();
 for(const failure of current){
  const candidates=matching(failure,historyIndex);
  if(candidates.length!==1)continue;
  const [older]=candidates;
  if(matching(older,currentIndex).length!==1||!sameRepairFacts(failure,older))continue;
  folded.add(older);
  details.set(failure,{...complement(failure,older),defect_time:failure.defect_time||older.defect_time,
   defect_type:older.defect_type,analysis_from_2114:true});
 }
 const faults=rows.filter(e=>primaryFault(e)&&!folded.has(e));
 const index=byIdentity(faults.map(e=>details.get(e)||e));
 const linked=new Map(),repairTargets=new Map(),timedRepairs=new Map();
 const boardCode=row=>JSON.stringify([row.pcba_sn,defectCode(row)]);
 for(const repair of rows.filter(e=>e.source_view==='3012')){
  const performed=parseFailureInstant(repair.repair_time);
  const entered=exactClock(repair.defect_time),repaired=exactClock(repair.repair_time);
  if(compactComponentHistory&&defectCode(repair)&&entered!==null&&repaired!==null&&repaired>=entered){
   const key=boardCode(repair);
   if(!timedRepairs.has(key))timedRepairs.set(key,[]);
   timedRepairs.get(key).push(repair);
  }
  const candidates=matching(repair,index).filter(failure=>{
   const defect=parseFailureInstant(failure.defect_time||repair.defect_time);
   return performed===null||defect===null||performed>=defect;
  });
  if(candidates.length!==1)continue;
  const [failure]=candidates;
  repairTargets.set(repair,failure);
  if(!linked.has(failure))linked.set(failure,[]);
  linked.get(failure).push(repair);
 }
 const consolidated=new Map();
 for(const [failure,repairs] of linked){
  const copies=repairs.filter(repair=>sameIntervention(failure,repair));
  if(copies.length===1)consolidated.set(failure,copies[0]);
  else if(repairs.length===1&&!conflict(failure.repair_code,repairs[0].repair_code)&&sameRepairFacts(failure,repairs[0]))consolidated.set(failure,repairs[0]);
 }
 const result=[],unassociated2114=new Set();
 for(const source of rows){
  if(folded.has(source))continue;
  const e=details.get(source)||source;
  if(primaryFault(e)){
   const repair=consolidated.get(e);
   if(repair){
    result.push({...complement(e,repair),defect_time:e.defect_time||repair.defect_time});
   }else if(e.source_view==='2114'&&!linked.has(e)&&!e.defect_time&&!durableId(e)&&!e.defect_key&&
      !e.repair_time&&!repairing(e)&&!e.repair_comment&&
      (timedRepairs.get(boardCode(e))||[]).some(candidate=>compatibleOccurrenceFacts(e,candidate))){
    // Hist Seq orders 2114 only. An undated analysis with plausible
    // counterparts stays in technical evidence, without joining any repair.
    unassociated2114.add(e);
   }else{
    result.push(e);
   }
  }else if(e.source_view==='3012'){
   const target=repairTargets.get(e);
   if(!target||consolidated.get(target)!==e){
    result.push({...e,linked_intervention:Boolean(target)});
   }
  }else if(e.source_view==='3074'||e.source_view==='3022'&&relevantProcess(e)){
   result.push(e);
  }
 }
 return {operational:collapseOperationalVisits(result),unassociated2114};
}
