import { AGENT_URL, SCHEDULER_POLICY, collectionScope, r12CompatibleBuild } from './data/agent-contract.mjs';
import {classifyWorkstationReady} from './data/workstation-update-policy.mjs';
import { LINE_IDS, LEGACY_SCHEMA } from './data/contract.mjs';
import {CANONICAL_SCHEMA,DATASETS,normalizeCanonical} from './data/canonical.mjs';
import {projectLiveJobEvents} from './data/job-live-events.mjs';
import {traceTargetForLine,exactTraceTargets,refreshedTraceTarget} from './data/trace-targets.mjs';
import {matchesReadingPeriod} from './data/reading-period.mjs';

const AGENT_TOKEN_KEY='central.ames.agentToken.v1';
function bootstrapAgentToken(explicit=''){
  if(explicit)return String(explicit);
  if(typeof window==='undefined')return '';
  let token='';
  try{
    const raw=String(window.location?.hash||'').replace(/^#/,'');
    const params=new URLSearchParams(raw);
    token=params.get('ames_agent_token')||'';
    if(token){
      window.sessionStorage?.setItem(AGENT_TOKEN_KEY,token);
      params.delete('ames_agent_token');
      const rest=params.toString();
      window.history?.replaceState?.(null,'',window.location.pathname+window.location.search+(rest?'#'+rest:''));
    }else token=window.sessionStorage?.getItem(AGENT_TOKEN_KEY)||'';
  }catch{}
  return token;
}

const requestTimeout=path=>path==='/ready'?2500:path==='/health'?12000:path==='/diagnostics/3012/map'?45000:30000;
const boundedLimit=(value,fallback=100000,max=100000)=>{const n=Number(value);return Number.isInteger(n)&&n>0?Math.min(n,max):fallback;};
const boundedOffset=(value,max=100000)=>{const n=Number(value);return Number.isInteger(n)&&n>=0?Math.min(n,max):0;};

// Transport belongs to the existing session; all operational data lives in store.
export function createAgentClient(store, {fetcher=fetch, changed=()=>{}, schedule=setTimeout, unschedule=clearTimeout, now=Date.now, agentToken=''}={}) {
  let generation=0, controller=new AbortController(), timer, busy=false, refreshing=false,refreshSettled=null,lastPartial=-1,lastRefresh=0,lastLiveRefreshAttempt=0,pendingSubmission=null;
  const LIVE_DATA_REFRESH_INTERVAL_MS=15000; // progress still polls every 850 ms
  const workstationToken=bootstrapAgentToken(agentToken);
  // Keep API requests same-origin when a user pastes the local Central URL into
  // another tab. Fetch Metadata proves same-origin even when Origin is omitted
  // by normal browser GETs; the official HTTPS site still uses fixed loopback.
  const localOrigin=globalThis.location?.origin;
  const agentBase=['http://127.0.0.1:8765','http://localhost:8765'].includes(localOrigin)
    ?localOrigin+'/api/v1':AGENT_URL;
  const canOpenOfficial=()=>!!workstationToken&&globalThis.location?.protocol==='http:'&&['127.0.0.1','localhost'].includes(globalThis.location?.hostname)&&globalThis.location?.port==='8765';
  const canPairFromOfficial=()=>globalThis.location?.origin==='https://pedrokam700.github.io' && globalThis.location?.pathname.startsWith('/Central-de-Controle-/');

  // Distinguish a lightweight progress tick from a data/revision change.
  // MES polling must not trigger Firestore capture or full dashboard redraw.
  const publish=(patch,kind='data')=>{store.updateAgent(patch);changed(kind);};
  async function request(path,body,blob=false) {
    const token=generation;
    const headers={};
    if(body!==undefined)headers['Content-Type']='application/json';
    if(workstationToken)headers['X-Central-Agent-Token']=workstationToken;
    let response;try{response=await fetcher(agentBase+path,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.any([controller.signal,AbortSignal.timeout(requestTimeout(path))]),cache:'no-store',credentials:'omit'});}catch(error){error.code ||= 'agent-network';throw error;}
    if(response.status===401)throw Object.assign(new Error('Agente local não autorizado nesta aba. Abra pelo launcher ou use o pareamento HTTPS no posto local.'),{code:'agent-unauthorized'});
    if(!response.ok)throw new Error(`Agente: HTTP ${response.status}`);
    const data=blob?await response.blob():await response.json();
    if(token!==generation)throw new DOMException('Sessão encerrada','AbortError');
    return data;
  }
  function check(){if(store.agent().status!=='connected')throw new Error('Conecte o agente com scheduler compatível.');}
  function publicConfig(cfg={}){
    return {
      ...Object.fromEntries(['ames_host','ames_port','ames_start_url','chrome_profile_dir'].map(k=>[k,cfg[k]||''])),
      configured_lines:(cfg.configured_lines||[]).filter(l=>LINE_IDS.includes(l)),
      performance:['fast','balanced','safe'].includes(cfg.performance)?cfg.performance:'balanced',
      day_start:cfg.day_start,
      production_day_start:cfg.production_day_start||cfg.day_start||'07:00',
      timezone:cfg.timezone||'America/Sao_Paulo',
      non_production_dates:Array.isArray(cfg.non_production_dates)?cfg.non_production_dates.filter(x=>/^\d{4}-\d{2}-\d{2}$/.test(x)).slice(0,730):[],
      extra_production_dates:Array.isArray(cfg.extra_production_dates)?cfg.extra_production_dates.filter(x=>/^\d{4}-\d{2}-\d{2}$/.test(x)).slice(0,730):[],
      work_shifts:cfg.work_shifts||null,
      monitor_interval_minutes:cfg.monitor_interval_minutes,
      backup_retention:cfg.backup_retention,
      auto_backup_on_start:cfg.auto_backup_on_start
    };
  }
  function publicBackup(raw){
    if(!raw||typeof raw!=='object')return null;
    const bytes=Number(raw.bytes),when=raw.created_at||raw.modified_at||null;
    return {
      created_at:typeof when==='string'?when.slice(0,64):null,
      bytes:Number.isFinite(bytes)&&bytes>=0?bytes:null,
      reason:['manual','native_console','startup','update','rollback'].includes(String(raw.reason||''))?String(raw.reason):null
    };
  }
  async function refresh({afterJob=false}={}) {
    check();const token=generation;
    if(refreshing){
      // The periodic workstation read may have started BEFORE the job saved
      // its revision. A completed job must get a fresh read after that flight,
      // rather than silently losing its completion refresh to the busy guard.
      if(afterJob){await refreshSettled;if(token===generation)await refresh();}
      return;
    }
    refreshing=true;let settle;refreshSettled=new Promise(resolve=>{settle=resolve;});
    try {
      if(store.agent().capabilities?.schema===CANONICAL_SCHEMA){
        const response=await request('/v2/snapshots'),payloads=[];
        for(const head of response.snapshots||[]){
          const cached=store.localCanonical().find(p=>p.line_id===head.line_id&&p.source_id===head.source_id&&p.snapshot_id===head.snapshot_id&&p.snapshot_revision===head.snapshot_revision&&p.content_hash===head.content_hash);if(cached){payloads.push(cached);continue;}
          const datasets={};let insights=null;
          for(const dataset of [...DATASETS,'insights']){
            let cursor=null;const rows=[],seen=new Set();
            do{
              const q=new URLSearchParams({snapshot_id:head.snapshot_id,line:head.line_id,revision:head.snapshot_revision,dataset,limit:500});if(cursor)q.set('cursor',cursor);
              const page=await request('/v2/records?'+q);
              if(page.snapshot_revision!==head.snapshot_revision||page.line_id!==head.line_id||page.source_id!==head.source_id||String(page.snapshot_id)!==String(head.snapshot_id))throw Error('Revisão misturada');
              rows.push(...page.rows);cursor=page.next_cursor;if(cursor&&seen.has(cursor))throw Error('Cursor repetido');if(cursor)seen.add(cursor);
              if(!cursor&&rows.length!==page.total)throw Error('Transporte incompleto');
            }while(cursor);
            if(dataset==='insights')insights=rows[0]||null;else datasets[dataset]=rows;
          }
          payloads.push({...head,datasets,insights});
        }
        const errors=store.replaceLocalSnapshots(payloads);if(errors.length)throw Error(errors.map(e=>e.reason).join('; '));
        store.setLocalConnected(true);lastRefresh=now();changed();return;
      }
      // Compatibilidade explícita com a automação local 3022-R12+.
      // O transporte legado permanece somente local e continua marcado como cobertura parcial.
      const before=await request('/team-dashboard'), payloads=[];
      if(!Array.isArray(before.lines)||!Object.hasOwn(before,'snapshot_ids'))throw new Error('Dashboard do agente incompatível.');
      for(const entry of before.lines) {
        const summary={line:entry.line,snapshot_id:entry.snapshot_id,collected_at:entry.collected_at,defect_rows:entry.defect_rows,fpy:entry.metrics?.fpy,check_fpy:entry.metrics?.check_fpy,quantity:entry.metrics?.quantity};
        if(!LINE_IDS.includes(summary.line)||!summary.snapshot_id)continue;
        const q=`&line=${encodeURIComponent(summary.line)}&snapshot_id=${encodeURIComponent(summary.snapshot_id)}&limit=100000`;
        const names=['defects','pcba_history','material_reuse','history_contexts','process_events','process_defect_contexts'];
        const data=await Promise.all(names.map(async name=>[name,(await request('/base?dataset='+name+q)).rows]));
        const datasets=Object.fromEntries(data);let removedDefectsAvailable=true;
        try{datasets.removed_defects=(await request('/base?dataset=removed_defects'+q)).rows||[];}
        catch(error){if(error.name==='AbortError')throw error;removedDefectsAvailable=false;datasets.removed_defects=[];}
        let insights;
        try {insights=await request(`/insights?line=${encodeURIComponent(summary.line)}&snapshot_id=${encodeURIComponent(summary.snapshot_id)}`);}
        catch(error){if(error.name==='AbortError')throw error;publish({error:'Indicadores de reuso indisponíveis: '+error.message});}
        payloads.push({schema:'central-agent-read-v1',legacy:{schema:LEGACY_SCHEMA,line:summary.line,summary,generated_at:before.generated_at,defects:datasets.defects||[]},datasets,removed_defects_available:removedDefectsAvailable,insights});
      }
      const after=await request('/team-dashboard');
      const signature=x=>JSON.stringify((x.lines||[]).map(r=>[r.line,r.snapshot_id,r.collected_at]));
      if(signature(before)!==signature(after))throw new Error('Snapshot mudou durante a leitura. Atualize novamente.');
      const errors=store.replaceLocalSnapshots(payloads);if(errors.length)publish({error:errors.map(e=>e.reason).join('; ')});
      store.setLocalConnected(true);lastRefresh=now();changed();
    }finally{if(token===generation){refreshing=false;refreshSettled=null;}settle();}
  }
  async function poll(id,token) {
    if(token!==generation)return;
    try {
      const raw=await request('/jobs/'+encodeURIComponent(id));
      if(token!==generation)return;
      if(raw.id!==id){
        publish({job:{...store.agent().job,status:'error',stage:'error'},
          error:'Identidade do job divergente. Recibo descartado.'},'job-finished');
        return;
      }
      // An operator-triggered 3028 run carries only the immutable IDs and
      // period needed to reopen its exact local revision. Do not copy the
      // full MES dashboard, records, or raw job configuration into UI state.
      const hasSavedLines=raw.kind==='analysis' && raw.stage==='partial' && raw.status==='error';
      const ids=['analysis','deep_trace'].includes(raw.kind)&&(raw.status==='done'||hasSavedLines)&&raw.result?.snapshot_ids;
      const collected=ids&&typeof ids==='object'&&!Array.isArray(ids)
        ?Object.fromEntries(LINE_IDS.filter(line=>Number.isSafeInteger(Number(ids[line]))&&Number(ids[line])>0)
          .map(line=>[line,String(ids[line])])):null;
      const stored=raw.result?.capture_receipt,cap=store.agent()?.capabilities;
      const liveRuntime=cap?.collector_3028;
      const sameInstance=stored?.job_id===id&&typeof stored?.source_id==='string'&&stored.source_id===cap?.source_id&&
        typeof stored.runtime?.instance_id==='string'&&stored.runtime.instance_id===liveRuntime?.instance_id;
      const revisions=Object.fromEntries(Object.entries(collected||{}).flatMap(([line,snapshot])=>{
        const revision=stored?.revisions?.[line];
        return String(revision?.snapshot_id)===snapshot&&Number.isSafeInteger(revision.revision)&&revision.revision>0&&
          typeof revision.content_hash==='string'?[[line,{revision:revision.revision,content_hash:revision.content_hash}]]:[];
      }));
      const transportReceipt=raw.kind==='analysis'&&collected&&Object.keys(collected).length&&
        typeof raw.result?.start_at==='string'&&typeof raw.result?.end_at==='string'
        ?{snapshot_ids:collected,period_start:raw.result.start_at,period_end:raw.result.end_at}:null;
      const collection_receipt=transportReceipt&&(liveRuntime?
        (sameInstance?{...transportReceipt,source_id:stored.source_id,instance_id:stored.runtime.instance_id,
          snapshot_ids:Object.fromEntries(Object.entries(collected).filter(([line])=>Object.hasOwn(revisions,line))),revisions}:null):
        transportReceipt);
      const pending=hasSavedLines?LINE_IDS.filter(line=>raw.result?.pending_lines?.includes(line)&&!collected?.[line]):[];
      const countFields=['summary_quantity','summary_defective_units','native_grouped_total','native_detail_occurrences','unique_pcbas'];
      const line_counts=Object.fromEntries((Array.isArray(raw.result?.validations)?raw.result.validations:[])
        .filter(item=>item?.ok===true&&collected?.[item.line]).map(item=>[item.line,
          {...Object.fromEntries(countFields.map(field=>[field,Number.isSafeInteger(item[field])&&item[field]>=0?item[field]:null])),
           varied_group_comment:Array.isArray(item.group_narrative_drift)&&item.group_narrative_drift.length>0,
           grid_pages:Object.fromEntries(['summary','classification','grouped','detail'].flatMap(grid=>{
             const pages=item.grid_pages?.[grid];
             return Number.isSafeInteger(pages)&&pages>0?[[grid,pages]]:[];
           }))}
        ]));
      const collection_summary=transportReceipt?{
        ...transportReceipt,source_id:stored?.source_id||null,pending_lines:pending,revisions,line_counts,
        started_at:raw.started_at||raw.created_at||null,instance_verified:!!sameInstance,
        runtime:stored?.job_id===id?stored.runtime:null,
        line_errors:Object.fromEntries(pending.map(line=>{
          const error=raw.result?.line_errors?.[line];
          // Only projected 3028 validation diagnostics, never a browser stack or raw rows.
          const safe=typeof error==='string'&&error.startsWith('3028 '+line)&&!/\n|https?:|[\\]|[0-9]{17,}/i.test(error);
          return [line,safe?error.slice(0,450):'Consulta ou gravação sem confirmação'];
        }))
      }:null;
      // Deep trace enriches an existing immutable 3028 snapshot. Its exact
      // local IDs can select the corresponding period after 3074/2114/3022,
      // without copying MES evidence into the source-selection receipt.
      const trace_receipt=raw.kind==='deep_trace'&&collected&&Object.keys(collected).length
        ?{snapshot_ids:collected}:null;
      const snSource=raw.result?.lookup_mode==='component'?'component':'sn';
      publish({...(raw.kind==='sn_lookup'&&raw.result?{resultSource:snSource}:{}),job:{id:raw.id,kind:raw.kind,status:raw.status,stage:raw.stage,message:raw.message,progress:raw.progress,created_at:raw.created_at,started_at:raw.started_at,finished_at:raw.finished_at,mes_state:raw.mes_state,stage_progress:raw.stage_progress||{},live_events:projectLiveJobEvents(raw.live_events),partial_refresh:raw.partial_refresh||0,scope:raw.scope,error:raw.error,collection_receipt,collection_summary,trace_receipt,result:['sn_lookup','deep_trace'].includes(raw.kind)?raw.result:undefined}}, ['done','error','cancelled','skipped'].includes(raw.status)?'job-finished':'job-poll');
      const partial=Number(raw.partial_refresh||0),done=['done','error','cancelled','skipped'].includes(raw.status);
      if(done||(partial!==lastPartial&&now()-Math.max(lastRefresh,lastLiveRefreshAttempt)>=LIVE_DATA_REFRESH_INTERVAL_MS)){
        lastLiveRefreshAttempt=now(); // retry budget even when a slow SQLite/HTTP read fails
        try{await refresh({afterJob:(raw.status==='done'||hasSavedLines)&&['analysis','deep_trace'].includes(raw.kind)});lastPartial=partial;}catch(error){if(token!==generation)return;publish({error:error.message});}
      }
      // /v2/snapshots intentionally exposes TODAY only. A completed 3028
      // previous-day capture is available through /local-history, not through
      // that dashboard refresh. Signal a second historical-index read even if
      // today's canonical head has not changed. This also closes the race
      // where the initial done notification precedes the final refresh.
      if(done&&token===generation&&(['analysis','deep_trace'].includes(raw.kind))){
        publish({job:{...store.agent().job,post_completion_history_check:true}});
      }
      if(!done&&token===generation)timer=schedule(()=>poll(id,token),850);
    }catch(e){if(token===generation){publish({error:'Leitura do job interrompida: '+e.message});timer=schedule(()=>poll(id,token),850);}}
  }
  async function action(work,{quiet=false}={}) {
    if(busy)throw new Error('Uma solicitação já está em andamento.');
    busy=true;const token=generation;
    try {publish({error:''});const result=await work();if(token!==generation)throw new DOMException('Sessão encerrada','AbortError');return result;}
    catch(e){if(token===generation){if(quiet||['agent-network','agent-unauthorized'].includes(e.code)){store.setLocalConnected(false);publish({status:'disconnected',readiness:null,connection_error:{code:e.code||'agent-check',message:e.message},error:quiet?'':e.message});}else publish({error:e.message});}throw e;}
    finally{if(token===generation)busy=false;}
  }
  return Object.freeze({
    paired:()=>!!workstationToken,
    canOpenOfficial,
    canPairFromOfficial,
    async detectInstalled(){
      // Public minimal /ready probe: no MES jobs, no cookies, no token, no
      // assumption that browser CORS failure means "not installed".
      const lease=generation;
      let probe={state:'unknown'};
      try{
        const response=await fetcher(agentBase+'/ready',{
          method:'GET',mode:'cors',credentials:'omit',cache:'no-store',
          signal:AbortSignal.any([controller.signal,AbortSignal.timeout(2500)])
        });
        if(response.ok){
          const ready=await response.json();
          probe=classifyWorkstationReady(ready);
        }
      }catch{ /* CORS/PNA or agent not running: unknown, never absent */ }
      if(generation===lease)publish({workstation_probe:probe});
      return probe;
    },
    openLocalPairing(){
      if(!canPairFromOfficial())throw Error('Pareamento iniciado apenas pelo endereço HTTPS oficial.');
      // Top-level navigation to loopback, then explicit confirmation locally.
      // No token is read or returned from any unauthenticated fetch API.
      // Keep the SAME browser tab. A second tab has different sessionStorage,
      // leaving the user's original Central disconnected even after approval.
      // No token leaves the browser in this navigation.
      globalThis.window.location.assign('http://127.0.0.1:8765/workstation/parear');
    },
    openOfficial(){
      if(!canOpenOfficial())throw Error('Pareamento disponível somente no posto local autorizado.');
      // Fixed trusted destination, fragment only, never a configurable redirect or cloud field.
      const target=new URL('https://pedrokam700.github.io/Central-de-Controle-/');
      target.hash=new URLSearchParams({ames_agent_token:workstationToken}).toString();
      globalThis.window.open(target.href,'_blank','noopener,noreferrer');
    },
    connect:(options={})=>action(async()=>{
      let ready=null;
      try{ready=await request('/ready');}
      catch(error){
        if(error.name==='AbortError')throw error;
        if(!String(error.message||'').includes('HTTP 404'))throw error;
      }
      const healthRaw=await request('/health');
      const health={...healthRaw,agent_build:healthRaw.agent_build||ready?.agent_build||''};
      if(health.agent_version!=='0.5.23'||health.mes_scheduler?.policy!==SCHEDULER_POLICY)throw new Error('Instale o patch de serialização com scheduler FIFO antes de conectar o Console.');
      let capabilities=null;
      try {
        const candidate=await request('/v2/capabilities');
        if(candidate.schema===CANONICAL_SCHEMA&&candidate.native_console&&candidate.cursor&&candidate.revision)capabilities=candidate;
      } catch(error) {
        if(error.name==='AbortError')throw error;
        if(String(error.message||'').includes('não autorizado'))throw error;
      }
      if(!capabilities){
        if(!r12CompatibleBuild(health))throw Error('Use o agente canônico 0.5.24-rc1 ou a automação local 3022-R12+ validada.');
        capabilities={schema:'central-r12-local',native_console:true,cursor:false,revision:false,process_timeline:true,legacy_r12:true,agent_build:health.agent_build};
      }
      const cfg=await request('/config');
      const config=publicConfig(cfg);
      const runtime={
        scheduler:health.mes_scheduler||null,
        preflight:health.preflight||null,
        workstation:health.workstation||null,
        candidate_version:health.candidate_version||ready?.candidate_version||null,
        setup_complete:!!health.setup_complete,
        latest_snapshot_id:health.latest_snapshot_id??null,
        latest_backup:publicBackup(health.latest_backup),
        network:health.network||null,
        network_guardian:health.network_guardian||null
      };
      publish({status:'connected',connection_error:null,config,capabilities,runtime,readiness:{engine:!!health.engine_found,chrome:!!health.chrome_cdp_reachable,ames:!!health.ames_reachable,process:!!health.auto_3022_ready,playwright:health.preflight?.playwright??health.playwright_ready??null,python:health.preflight?.python??null,dependencies:health.preflight?.dependencies??null,sqlite:health.preflight?.sqlite??null,session:null},agent_build:health.agent_build||ready?.agent_build||'',error:''});
      const monitor=await request('/monitor');publish({monitor:{enabled:!!monitor.enabled,interval_minutes:monitor.interval_minutes,next_run_at:monitor.next_run_at}});
      await refresh();
    },options),
    refresh:()=>action(refresh),
    localHistoryList:async(line)=>{
      check();
      if(!LINE_IDS.includes(line))throw Error('Linha de histórico inválida');
      const rows=await request('/local-history?'+new URLSearchParams({line}));
      if(!Array.isArray(rows)||rows.some(h=>h.line_id!==line||!Number.isSafeInteger(Number(h.snapshot_id))||Number(h.snapshot_id)<1))throw Error('Índice local de histórico inválido');
      return rows;
    },
    // B3.4b3: scalar metadata about raw captures only. Never import raw
    // 3074/2114/3022 results into live Store or Firebase publication.
    sourceCaptures:async({snapshot_id,line_id,snapshot_revision,content_hash,source_view=null,before=null,limit=20}={})=>{
      check();
      const sid=Number(snapshot_id),rev=Number(snapshot_revision),n=Number(limit);
      if(!LINE_IDS.includes(line_id)||!Number.isSafeInteger(sid)||sid<1||
         !Number.isSafeInteger(rev)||rev<1||!Number.isInteger(n)||n<1||n>50||
         !(/^[a-f0-9]{64}$/).test(content_hash||''))throw Error('Identidade de captura inválida');
      if(source_view!==null&&!['3074','2114','3022'].includes(source_view))throw Error('Fonte da captura inválida');
      const q=new URLSearchParams({snapshot_id:String(sid),line:line_id,
        snapshot_revision:String(rev),content_hash,limit:String(n)});
      if(source_view)q.set('source_view',source_view);
      if(before)q.set('before',String(before));
      const data=await request('/source-captures?'+q);
      const scalarKeys=new Set(['snapshot_id','line_id','snapshot_revision','source_view',
        'source_status','capture_revision','job_id','stored_at','source_id','progress_only',
        'checkpoint_kind','sample_count','source_complete','population_complete',
        'local_only','period_start','period_end','period_mode']);
      if(data?.items?.some(x=>!x||Object.keys(x).some(k=>!scalarKeys.has(k))))
        throw Error('Campos inesperados no índice de capturas');
      if(data?.schema!=='ames-local-source-capture-v1'||data.metadata_only!==true||
         data.local_only!==true||data.source_complete!==false||
         String(data.snapshot_id)!==String(sid)||data.line_id!==line_id||
         data.snapshot_revision!==rev||data.content_hash!==content_hash||
         !Array.isArray(data.items)||data.items.length>n||
         data.items.some(x=>x.snapshot_id!==String(sid)||x.line_id!==line_id||
           x.snapshot_revision!==rev||x.local_only!==true||x.source_complete!==false||
           !['3074','2114','3022'].includes(x.source_view)||
           (source_view&&x.source_view!==source_view)||
           Object.hasOwn(x,'result')||Object.hasOwn(x,'payload_json')||
           Object.hasOwn(x,'repair_comment')))throw Error('Índice de capturas incompatível');
      return data;
    },
    // B3.2: on-workstation saved individual SN searches; never publish raw job
    // results to Firebase or treat query time as an operational production date.
    savedSnHistory:async({sn='',start=null,end=null,before=null,limit=20}={})=>{
      check();
      if(!Number.isInteger(Number(limit))||Number(limit)<1||Number(limit)>50)throw Error('Limite de histórico SN inválido');
      const q=new URLSearchParams({limit:String(limit)});
      if(sn)q.set('sn',String(sn));
      if(start)q.set('start',String(start));
      if(end)q.set('end',String(end));
      if(before)q.set('before',String(before));
      const response=await request('/saved-sn-history?'+q);
      if(!Array.isArray(response?.items)||response?.clock_kind!=='query_created_at'||response.local_only!==true||
        response.items.some(x=>x?.line_id!==null||x?.production_date!==null||
          x?.clock_kind!=='query_created_at'||!(/^[a-f0-9]{64}$/).test(x?.entry_hash||'')))throw Error('Índice de consultas SN incompatível');
      return response;
    },
    openSavedSnHistory:async(entry)=>{
      check();
      if(!(/^[A-Za-z0-9_-]{1,128}$/).test(entry?.job_id||'')||
        !(/^[a-f0-9]{64}$/).test(entry?.entry_hash||''))throw Error('Identidade de consulta SN inválida');
      const q=new URLSearchParams({job_id:entry.job_id,entry_hash:entry.entry_hash});
      const value=await request('/saved-sn-history?'+q);
      if(value?.job_id!==entry.job_id||value?.entry_hash!==entry.entry_hash||
        value?.clock_kind!=='query_created_at'||value?.local_only!==true||
        value?.line_id!==null||value?.production_date!==null)throw Error('Resultado SN divergente');
      return value;
    },
    historyCandidates:async({before=null,limit=20}={})=>{
      check();
      const query=new URLSearchParams({limit:String(Math.min(40,Math.max(1,Number(limit)||20)))});
      if(before!==null)query.set('before',String(before));
      const response=await request('/v2/history-candidates?'+query);
      if(!Array.isArray(response?.candidates))throw Error('Índice de histórico incompatível');
      return response;
    },
    historicalPayload:async(snapshotId,line,revision=null)=>{
      check();
      if(!LINE_IDS.includes(line)||!Number.isSafeInteger(Number(snapshotId))||Number(snapshotId)<1)throw Error('Histórico local inválido');
      if(revision!==null&&(!Number.isSafeInteger(revision)||revision<1))throw Error('Revisão histórica inválida');
      const query=new URLSearchParams({line,snapshot_id:String(snapshotId)});
      if(revision!==null)query.set('snapshot_revision',String(revision));
      const payload=await request('/local-history?'+query);
      normalizeCanonical(payload);
      if(payload.line_id!==line||String(payload.snapshot_id)!==String(snapshotId)||(revision!==null&&payload.snapshot_revision!==revision))throw Error('Revisão histórica divergente');
      return payload;
    },
    saveConfig:value=>action(async()=>{check();const scope=collectionScope(value);const cfg={configured_lines:scope.lines,performance:scope.performance};const saved=await request('/config',cfg);publish({config:publicConfig(saved?.config||saved)});}),
    collect:(type,value)=>action(async()=>{
      check();if(store.agent().job&&!['done','error','cancelled','skipped'].includes(store.agent().job.status))throw new Error('Aguarde ou cancele o job atual.');
      const scope=['sn','component','retry_pending'].includes(type)?null:collectionScope(value);let path,body;
      if(type==='deep'){
        path='/deep-trace';body={...scope};
        if(store.agent().capabilities?.exact_trace_targets!==true)throw Error('Atualize o agente para rastrear o snapshot exato do período selecionado.');
        // A previous-day snapshot can be shown through a shared-history
        // presentation even when it is physically stored in this workstation.
        // Do NOT relax traceTargetForLine's synchronous foreign-source guard.
        // A candidate is eligible ONLY after two authenticated loopback reads:
        // (1) the exact immutable revision and content hash that were displayed;
        // (2) the latest local revision of THAT SAME source/snapshot/period.
        // Both are read-only; a failed comparison prevents any MES POST.
        const prepared={},missing=[];
        for(const line of scope.lines){
          const state=traceTargetForLine(store,line);
          if(state.available){prepared[line]=state.target;continue;}
          const shown=store.read(line)?.snapshot?.canonical;
          const period=store.readingPeriod?.();
          const ownSource=store.agent()?.capabilities?.source_id;
          const eligible=state.reason==='Revisão não pertence ao agente local conectado'&&
            shown&&shown.source_id&&shown.source_id===ownSource&&
            Number.isSafeInteger(Number(shown.snapshot_id))&&Number(shown.snapshot_id)>0&&
            Number.isSafeInteger(shown.snapshot_revision)&&shown.snapshot_revision>0&&
            typeof shown.content_hash==='string'&&!!shown.content_hash&&
            shown.summary?.period?.start_at&&shown.summary?.period?.end_at&&
            matchesReadingPeriod(shown,period);
          if(!eligible){missing.push(`${line}: ${state.reason}`);continue;}
          try{
            const query=new URLSearchParams({snapshot_id:String(shown.snapshot_id),line,
              snapshot_revision:String(shown.snapshot_revision)});
            const exact=await request('/local-history?'+query);
            normalizeCanonical(exact);
            if(exact.source_id!==shown.source_id||exact.line_id!==line||
               String(exact.snapshot_id)!==String(shown.snapshot_id)||
               exact.snapshot_revision!==shown.snapshot_revision||
               exact.content_hash!==shown.content_hash||
               JSON.stringify(exact.summary?.period||null)!==JSON.stringify(shown.summary.period))
              throw Error('A revisão exibida não corresponde à revisão imutável do agente local');
            // A later revision can enrich the same 3028 snapshot, never change
            // the operational period or source. The ordinary loop below rechecks
            // the latest local head again before submission.
            const latest=await request('/local-history?'+new URLSearchParams({
              snapshot_id:String(shown.snapshot_id),line}));
            normalizeCanonical(latest);
            const target=refreshedTraceTarget({
              source_id:shown.source_id,line_id:line,
              snapshot_id:shown.snapshot_id,snapshot_revision:shown.snapshot_revision,
              content_hash:shown.content_hash,period:shown.summary.period
            },latest);
            delete target.line_id;
            prepared[line]=target;
          }catch(error){missing.push(`${line}: revisão não comprovada no agente local (${error.message})`);}
        }
        if(missing.length)throw Error('Coleta não iniciada: '+missing.join(' · '));
        body.snapshot_targets=prepared;
        // Read the most recent immutable export of the SAME local 3028
        // snapshot before dispatch. Partial 3074/2114/3022 captures may have
        // advanced its revision since the previous screen render. This local
        // read is not another MES collection and cannot retarget the period.
        for(const line of scope.lines){
          const selected=body.snapshot_targets[line];
          const query=new URLSearchParams({snapshot_id:String(selected.snapshot_id),line});
          const latest=await request('/local-history?'+query);
          normalizeCanonical(latest); // Reject incomplete/mixed canonical data.
          body.snapshot_targets[line]=refreshedTraceTarget({...selected,line_id:line},latest);
          delete body.snapshot_targets[line].line_id;
        }
        if(value.trace_mode!==undefined){
          if(!['full','process_only','reuse_only','history_only'].includes(value.trace_mode))throw Error('Modo de rastreabilidade inválido.');
          if(value.trace_mode==='process_only'&&store.agent().capabilities?.process_timeline!==true)throw Error('process_only exige coleta 3022 em lote. Conecte um agente 3022-R12+ ou aguarde a incorporação do coletor 3022 no agente canônico.');
          body.trace_mode=value.trace_mode;
          // Historical 3012 is opt-in during Full/Reuso. The independent
          // history_only mode always runs 3012 and never repeats other views.
          body.include_3012=value.trace_mode==='history_only'||
            (['full','reuse_only'].includes(value.trace_mode)&&value.include_3012===true);
        }
        if(value.repair_partials===true)body.repair_partials=true;
        if(value.force_new_run===true)body.force_new_run=true;
        if(typeof value.continuation_job_id==='string'&&value.continuation_job_id)body.continuation_job_id=value.continuation_job_id;
      }
      else if(type==='retry_pending'){
        const job=store.agent().job;
        if(job?.kind!=='analysis'||job.stage!=='partial'||!job.collection_summary?.pending_lines.length)
          throw Error('Nenhuma linha pendente neste job.');
        path='/runs';body={preset:'retry_pending',job_id:job.id};
      }
      else if(type==='today'||type==='previous_day'){path='/runs';body={preset:type,lines:scope.lines,performance:scope.performance};}
      else if(type==='custom'){path='/runs';body={preset:'custom',mode:'custom',lines:scope.lines,performance:scope.performance,start_at:value.start_at,end_at:value.end_at,shift:value.shift||null};if(!body.start_at||!body.end_at||body.start_at>=body.end_at)throw Error('Informe período válido.');}
      else if(type==='sn'){path='/sn-lookup';body={sn:String(value.sn||'').trim(),include_3022:true};if(!body.sn)throw Error('Informe o SN.');}
      else if(type==='component'){
        if(store.agent().capabilities?.component_history!==true)throw Error('O agente conectado precisa oferecer Histórico do componente.');
        path='/sn-lookup';
        body={sn:String(value.sn||'').trim(),lookup_mode:'component',include_3012:value.include_3012===true};
        if(!body.sn||body.sn.length>128)throw Error('Informe um SN de componente válido.');
      }
      else if(type==='imported'){path='/runs';body={mode:'manual',source_path:value.source_path,lines:scope.lines,shift:value.shift||null};if(!body.source_path)throw Error('Envie o arquivo antes de iniciar.');}
      else throw new Error('Coleta inválida.');
      // A response timeout may be followed by a publication refresh. Retrying the
      // same selected snapshot must replay its original revision/request identity.
      const retryScope=type==='deep'?{...body,snapshot_targets:Object.fromEntries(Object.entries(body.snapshot_targets).map(([line,{snapshot_revision,content_hash,...target}])=>[line,target]))}:body;
      const signature=JSON.stringify([path,retryScope]);
      if(pendingSubmission&&pendingSubmission.signature!==signature)throw Error('Confirme a solicitação anterior repetindo o mesmo escopo antes de iniciar outra.');
      pendingSubmission ||= {signature,id:crypto.randomUUID(),body};body={...pendingSubmission.body,request_id:pendingSubmission.id};
      if(type==='deep')publish({submitting:true,error:''});
      let job;try{job=await request(path,body);if(!job?.id)throw Error('O agente não retornou um job.');}finally{if(type==='deep')publish({submitting:false});}
      pendingSubmission=null;publish({job:{id:job.id,kind:job.kind,status:job.status,stage:job.stage,message:job.message,
        scope:{trace_mode:value.trace_mode,include_3012:type==='deep'?body.include_3012:undefined,
          ...(type==='component'?{lookup_mode:'component'}:{})}},error:''});
      lastPartial=-1;unschedule(timer);const token=generation;timer=schedule(()=>poll(job.id,token),850);
    }),
    cancel:()=>action(async()=>{check();const job=store.agent().job;if(job)await request('/jobs/'+encodeURIComponent(job.id)+'/cancel',{});}),
    monitor:(enabled,value)=>action(async()=>{check();const scope=collectionScope(value),interval=Number(value.interval_minutes);if(enabled&&(!Number.isInteger(interval)||interval<5))throw new Error('Intervalo mínimo do monitor: 5 minutos.');const result=await request(enabled?'/monitor/start':'/monitor/stop',enabled?{mode:'today',lines:scope.lines,performance:scope.performance,interval_minutes:interval}:{});publish({monitor:{enabled:!!result.enabled,interval_minutes:result.interval_minutes,next_run_at:result.next_run_at||null}});}),
    auxiliary:(name,value={})=>action(async()=>{
      check();const line=value.line;if(line&&!LINE_IDS.includes(line))throw Error('Linha inválida');let result;
      if(name==='catalog')result=await request('/base/catalog?'+new URLSearchParams(value.snapshot_id?{snapshot_id:value.snapshot_id}:{}));
      else if(name==='trends')result=await request('/trends?'+new URLSearchParams({line,limit:boundedLimit(value.limit,500,500)}));
      else if(name==='dataset'){
        const params={dataset:value.dataset,line,limit:boundedLimit(value.limit,100000,100000),offset:boundedOffset(value.offset)};
        if(value.snapshot_id)params.snapshot_id=value.snapshot_id;
        result=await request('/base?'+new URLSearchParams(params));
      }
      else if(name==='map3012')result=await request('/diagnostics/3012/map',{});
      else if(name==='backup')result=await request('/backup',{reason:'native_console'});
      else if(name==='autostartStatus')result=await request('/workstation/autostart');
      else if(name==='autostartSet'){
        if(typeof value.enabled!=='boolean')throw Error('Estado de inicialização inválido');
        result=await request('/workstation/autostart',{enabled:value.enabled});
      }
      else if(name==='repairs')result=await request('/repairs/refresh',{snapshot_id:value.snapshot_id,line,unresolved_only:!!value.unresolved_only});
      else if(name==='chrome')result=await request('/chrome/start',{});
      else if(name==='upload')result=await request('/upload/3028',{filename:value.filename,data_b64:value.data_b64});
      else if(name==='import')result=await request('/import/integrated',{payload:value.payload,source_name:value.filename});
      else if(name==='search')result=await request('/cora/search?'+new URLSearchParams({line,q:value.q}));
      else if(name==='config')result=await request('/config');
      else if(name==='setup')result=await request('/config',value.config);
      else if(name==='jobs')result=await request('/jobs');
      else if(name==='monitor')result=await request('/monitor');
      else throw Error('Operação desconhecida');
      if(name==='backup')result={...result,backup:publicBackup(result?.backup)};
      const configPatch=name==='config'?publicConfig(result):name==='setup'?publicConfig(result?.config||result):undefined;
      publish({auxiliary:{name,result,line},resultSource:'auxiliary',...(configPatch?{config:configPatch}:{})});if(['repairs','import'].includes(name))await refresh();return result;
    }),
    async tracePending(){
      check();
      const result=await request('/deep-trace/pending');
      return Array.isArray(result?.jobs)?result.jobs:[];
    },
    // Read-only local SQLite history: no A-MES automation, snapshot write or
    // 3012 collection is started when the operator opens a reuse detail.
    cachedReuseTechnicianNames:async({source_id,users})=>{
      check();
      if(!source_id||source_id!==store.agent().capabilities?.source_id)return [];
      const rows=[];
      for(let offset=0;offset<users.length;offset+=64){
        const params=new URLSearchParams({source_id});
        for(const user of users.slice(offset,offset+64))params.append('user',user);
        const response=await request('/3012/technician-names?'+params);
        if(!Array.isArray(response?.rows))throw Error('Histórico de técnico inválido');
        rows.push(...response.rows);
      }
      return rows;
    },
    cachedRepairHistory:async({sn='',line='',start_at='',limit=5000}={})=>{
      check();const exact=String(sn).trim(),start=String(start_at).trim();
      if(exact.length>128||(line&&!LINE_IDS.includes(line))||
         (start&&!/^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$/.test(start))||
         (!exact&&!line&&!start))return [];
      const params={limit:String(boundedLimit(limit,5000,5000))};
      if(exact)params.sn=exact;
      if(line)params.line=line;
      if(start)params.start_at=start;
      const data=await request('/3012/history?'+new URLSearchParams(params));
      return Array.isArray(data?.rows)?data.rows:[];
    },
    // Recover 3022's explicit Tran User Id/Tran User pair from old SQLite
    // raw_json via the already-existing read-only SN route. No MES navigation,
    // new collection, or write to the sensitive 3012 cache is required.
    cached3022Operators:async({sn='',limit=5000}={})=>{
      check();const exact=String(sn).trim();
      if(!exact||exact.length>128)return [];
      const data=await request('/local/sn?'+new URLSearchParams({sn:exact,limit:String(boundedLimit(limit,5000,5000))}));
      return Array.isArray(data?.process_events)?data.process_events.filter(row=>
        String(row?.pcba_sn||'').trim()===exact):[];
    },
    excel:()=>action(async()=>{check();const blob=await request('/export/excel/download?team=1',undefined,true);const header=new Uint8Array(await blob.slice(0,2).arrayBuffer());if(header[0]!==80||header[1]!==75)throw new Error('Resposta Excel inválida.');return blob;}),
    clear(){generation++;unschedule(timer);controller.abort();controller=new AbortController();busy=false;refreshing=false;refreshSettled=null;lastPartial=-1;lastRefresh=0;lastLiveRefreshAttempt=0;pendingSubmission=null;store.setLocalConnected(false);store.updateAgent({status:'disconnected',connection_error:null,config:null,job:null,readiness:null,runtime:null,monitor:null,capabilities:null,auxiliary:null,resultSource:null,upload_path:null,agent_build:'',error:''});}
  });
}
