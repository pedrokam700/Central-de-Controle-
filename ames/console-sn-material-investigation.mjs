import {escapeHtml as esc} from './evidence-view.mjs';
import {formatFactoryDateTime as factoryTime} from './data/time-display.mjs';
import {provenRepairUserName} from './console-sn-repair-evidence.mjs';

const txt=value=>String(value??'').trim();
const t=(locale,pt,en)=>String(locale||'').startsWith('en')?en:pt;
const fmt=value=>value===null||value===undefined||value===''?'—':String(value);
const dt=value=>value?factoryTime(value):'—';

function failureLine(entry,locale){
  const h=entry.history||{},pcba=entry.pcba_sn||entry.cycle?.pcba_sn;
  const repairs=entry.repairs||[];
  return '<article class="ames-evidence-card"><div class="ames-evidence-card-head"><b>'+esc(pcba||'—')+'</b>'+
    '<button class="button secondary" type="button" data-sn-open-pcba="'+esc(pcba||'')+'">'+
    t(locale,'Consultar PCBA','Query PCBA')+'</button></div><p><b>'+esc(fmt(h['Defect Code']))+'</b> · '+
    esc(fmt(h['Defect Description']))+' · 2114 '+esc(dt(h['Defect Time']))+'</p>'+
    '<p class="mes-context">'+esc(entry.reason||'')+' · 3074 + 2114 · '+
    t(locale,'Associação temporal; causa não confirmada','Temporal association; cause unproven')+'</p>'+
    (repairs.length?'<details><summary>3012 · '+repairs.length+' '+t(locale,'registros','records')+'</summary><ul>'+
      repairs.map(r=>'<li>'+esc(fmt(r.repair_time||r['Repair Time']))+' · '+
      esc(fmt(r.repair_user||r['Repair User']))+' · '+esc(fmt(r.repair_comment||r['Repair Comment']))+
      ' · '+t(locale,'associação candidata à ocorrência','candidate occurrence association')+'</li>').join('')+
      '</ul></details>':'')+'</article>';
}

export function renderMaterialSnInvestigation(result={},locale='pt-BR'){
  const model=result.material_investigation;
  if(result.detected_type!=='MATERIAL_SN'||!model)return '';
  const cycles=model.observed_cycles||[],links=model.failure_links||{},proven=links.proven||[],
    candidates=links.candidates||[],excluded=links.excluded||[],recurrences=model.recurrences||[];
  const repairRows=result.trace_3012?.rows||[],processRows=result.trace_3022?.process_passages||[];
  const forPcba=pcba=>repairRows.filter(r=>txt(r.pcba_sn||r['PCBA'])===txt(pcba)).slice(0,8);
  const renderFailure=item=>failureLine({...item,repairs:forPcba(item.pcba_sn)},locale);
  const isPartial=model.coverage==='partial',omitted=Number(model.omitted_pcba_count)||0;
  return '<section class="mes-context-panel ames-material-investigation" data-material-sn-investigation data-no-i18n>'+
    '<div class="section-head"><div><h3>'+t(locale,'Rastreabilidade do Material SN','Material SN traceability')+'</h3><p>'+esc(fmt(model.query_material_sn))+
    ' · 3074 → PCBA → 2114 → 3012/3022</p></div><span class="status '+(isPartial?'warn':'ok')+'">'+
    (isPartial?t(locale,'Cobertura parcial','Partial coverage'):t(locale,'Registros observados','Observed records'))+'</span></div>'+
    '<div class="ames-summary-grid"><div class="stat"><small>'+t(locale,'Vínculos temporais observados','Observed binding intervals')+'</small><strong>'+cycles.length+'</strong></div>'+
    '<div class="stat"><small>'+t(locale,'Usos com Bind Time','Uses with Bind Time')+'</small><strong>'+esc(fmt(model.known_use_count))+'</strong></div>'+
    '<div class="stat"><small>'+t(locale,'PCBAs distintas','Distinct PCBAs')+'</small><strong>'+esc(fmt(model.distinct_pcba_count))+'</strong></div>'+
    '<div class="stat"><small>'+t(locale,'Falhas temporalmente associadas','Temporally linked failures')+'</small><strong>'+proven.length+'</strong></div></div>'+
    '<p class="mes-context">'+t(locale,'As contagens representam o retorno investigado; vínculos ou falhas não consultados permanecem desconhecidos. Y/N descreve o vínculo atual, não o passado. Nenhuma correlação prova causa ou erro do AT.',
      'Counts represent investigated evidence; unqueried links and failures remain unknown. Y/N describes current linkage, not the past. No correlation proves cause or technician error.')+
    (omitted?' · '+omitted+' '+t(locale,'PCBAs não investigadas pelo limite seguro','PCBAs beyond the safe query limit'):'')+'</p>'+
    (recurrences.length?'<p class="mes-context">'+recurrences.length+' '+t(locale,'recorrência(s) histórica(s) detalhada(s) no alerta principal; aqui permanecem os registros técnicos.','historical recurrence(s) detailed in the primary alert; source records remain available below.')+'</p>':'')+
    '<details open><summary>'+t(locale,'Ciclos de vínculo na 3074','3074 binding cycles')+' ('+cycles.length+')</summary>'+
    '<div class="ames-reuse-list">'+cycles.map(c=>'<article class="ames-evidence-card"><b>'+esc(fmt(c.pcba_sn))+'</b> · '+
      esc(fmt(c.iss_status_now))+' · '+t(locale,'Vínculo','Bind')+': '+esc(dt(c.bind_time_utc))+
      ' · '+t(locale,'Desvínculo','Unbind')+': '+esc(dt(c.unbind_time_utc))+
      (Number(c.event_count)>1?' · '+esc(c.event_count)+' '+t(locale,'registros do mesmo intervalo','same-interval rows'):'')+
      ' <button type="button" class="button secondary" data-sn-open-pcba="'+esc(c.pcba_sn)+'">'+
      t(locale,'Consultar PCBA','Query PCBA')+'</button></article>').join('')+'</div></details>'+
    '<details open><summary>'+t(locale,'Falhas comprovadas dentro dos vínculos','Failures proven inside binding intervals')+
    ' ('+proven.length+')</summary>'+ (proven.length?proven.map(renderFailure).join(''):
      '<p class="mes-context">'+t(locale,'Nenhuma associação temporal confirmada nesta cobertura; isso não comprova ausência de defeitos.',
        'No confirmed temporal association in this coverage; this does not prove an absence of defects.')+'</p>')+'</details>'+
    (candidates.length?'<details><summary>'+t(locale,'Falhas candidatas · intervalo insuficiente','Candidate failures · uncertain interval')+
      ' ('+candidates.length+')</summary>'+candidates.map(renderFailure).join('')+'</details>':'')+
    '<p class="mes-context">'+excluded.length+' '+t(locale,'registros 2114 fora do período de vínculo, excluídos da relação com o material.',
      '2114 records outside binding periods excluded from material correlation.')+'</p>'+
    '<p class="mes-context">3022 · '+processRows.length+' '+t(locale,'passagens retornadas (contexto de processo, não associação automática à falha).',
      'returned process passages (process context, not automatic failure attribution).')+'</p></section>';
}

export const COMPONENT_CYCLES_PER_PAGE=10;

export function renderComponentHistory(result, locale='pt-BR', page=0){
  const label=(pt,en)=>t(locale,pt,en);
  const model=result?.material_investigation,p=result?.component_progress||{};
  const progress=p.identified==null
    ?label('3074 · vínculos ainda não confirmados','3074 · links not yet confirmed')
    :label('2114 · PCBAs confirmadas','2114 · boards confirmed')+' '+p.completed+'/'+p.identified+
      (p.discovery==='partial'?' · '+label('3074 parcial','Partial 3074'):'');
  if(p.discovery==='different_target')return '<p class="notice warn">'+
    label('A 3074 não confirmou o SN como componente. Confira o SN ou use a consulta de PCBA.',
      '3074 did not confirm this is a component. Check the SN or use the PCBA lookup.')+'</p>';
  if(!model)return '<p class="mes-context" role="status">'+esc(progress)+'</p>';
  const cut=model.observed_cycles.slice(page*COMPONENT_CYCLES_PER_PAGE,(page+1)*COMPONENT_CYCLES_PER_PAGE);
  const current=model.current_binding==='bound'?model.active_pcba:model.current_binding==='unbound'
    ?label('Desvinculado','Unbound'):label('Indeterminado','Undetermined');
  const stats=[
    [label('Identificação do componente','Component identity'),model.material_type],
    [label('Utilizações identificadas','Identified uses'),model.known_use_count],
    [label('PCBAs distintas','Distinct boards'),p.identified],
    [label('Falhas durante o vínculo','Failures during binding'),model.during_count],
    [label('Modos recorrentes comprovados','Proven recurring modes'),model.recurrences.length||(
       model.coverage==='complete'&&!model.unknown_count?0:null)],
    [label('Vínculo atual','Current binding'),current],
  ];
  const relation={before:label('Antes da montagem','Before binding'),during:label('Durante vínculo comprovado','During proven binding'),
                  after:label('Após remoção','After removal'),unknown:label('Indeterminada','Undetermined')};
  const columns=[label('Falha registrada','Failure recorded'),label('Modo de falha','Failure mode'),label('Posto','Station'),
                 label('Técnico · 3012','Technician · 3012'),label('Comentário · 3012','Comment · 3012'),
                 label('Associação temporal','Temporal association')];
  const cycles=cut.map(cycle=>{
    const coverage={
      unavailable:label('Histórico 2114 indisponível','2114 history unavailable'),
      partial:label('Histórico 2114 parcial','Partial 2114 history'),
      pending:label('Histórico 2114 pendente','2114 history pending'),
      complete:cycle.failures.length?'2114':label('2114 confirmou ausência de falhas no retorno','2114 confirmed an empty history'),
    }[cycle.history_coverage];
    const rows=cycle.failures.flatMap(f=>(f.repairs.length?f.repairs:[{}]).map(repair=>{
      const name=provenRepairUserName(repair);
      const user=esc(fmt(name||repair.repair_user))+
        (name&&repair.repair_user?'<small>'+esc(repair.repair_user)+'</small>':'');
      const note=Object.keys(repair).length
        ?'<small>'+(repair.repair_time?esc(dt(repair.repair_time))+' · ':'')+
          label('Candidato por identidade exata','Exact-identity candidate')+'</small>':'';
      return '<tr><td>'+esc(dt(f.defect_time))+(f.hist_seq!=null?'<small>Hist Seq '+esc(f.hist_seq)+'</small>':'')+
        '</td><td>'+esc([f.defect_code,f.defect_desc].filter(Boolean).join(' · ')||'—')+
        '</td><td>'+esc(fmt(f.station))+'</td><td>'+user+
        '</td><td>'+esc(fmt(repair.repair_comment))+note+'</td><td>'+esc(relation[f.temporal_relation])+
        (f.recurrence?'<br><span class="status ok" data-component-recurrence>'+label('Recorrência','Recurrence')+'</span>':'')+
        '</td></tr>';
    })).join('');
    return '<article class="mes-context-panel"><h4>'+label('Uso','Use')+' '+esc(fmt(cycle.use_number))+
      ' · '+esc(cycle.pcba_sn)+'</h4><p class="mes-context">'+label('Linha','Line')+' '+esc(fmt(cycle.line))+
      ' · '+label('Modelo','Model')+' '+esc(fmt(cycle.model))+
      (!cycle.model&&cycle.board_model_2114?' · '+label('Modelo informado pela 2114','Model reported by 2114')+' '+esc(cycle.board_model_2114):'')+
      ' · '+label('Montagem','Binding')+' '+esc(dt(cycle.bind_time_utc))+
      ' · '+label('Desmontagem','Unbinding')+' '+esc(dt(cycle.unbind_time_utc))+' · '+esc(coverage||'')+'</p>'+
      (rows?'<div class="table-wrap"><table><thead><tr>'+columns.map(column=>'<th scope="col">'+esc(column)+'</th>').join('')+
      '</tr></thead><tbody>'+rows+'</tbody></table></div>':'')+'</article>';
  }).join('');
  const pages=Math.ceil(model.observed_cycles.length/COMPONENT_CYCLES_PER_PAGE);
  return '<section class="mes-context-panel" data-component-history><div class="section-head"><h3>'+
    label('Histórico do componente','Component history')+' · '+esc(model.query_material_sn)+'</h3></div>'+
    '<div class="ames-summary-grid">'+stats.map(([term,value])=>'<div class="stat"><small>'+esc(term)+
      '</small><strong>'+esc(fmt(value))+'</strong></div>').join('')+'</div>'+
    '<p class="mes-context" role="status">'+esc(progress)+' · '+(model.coverage==='complete'?label('Leitura 3074/2114 concluída','3074/2114 completed'):
      label('Cobertura parcial','Partial coverage'))+(p.repairs_pending?.length?' · 3012 '+label('pendente','pending')+' '+p.repairs_pending.length:'')+'</p>'+
    (cycles?'<p class="mes-context">'+label('Recorrência indica o mesmo modo em PCBAs distintas durante vínculos comprovados. A causa permanece em aberto.',
      'Recurrence means the same mode on distinct boards during proven bindings. The cause remains open.')+'</p>':'')+
    cycles+(pages>1?'<div class="mes-pagination"><button class="button secondary" type="button" data-component-page="-1"'+
      (page===0?' disabled':'')+'>'+label('Anterior','Previous')+'</button><span>'+esc((page+1)+' / '+pages)+'</span>'+
      '<button class="button secondary" type="button" data-component-page="1"'+(page+1===pages?' disabled':'')+'>'+
      label('Próxima','Next')+'</button></div>':'')+'</section>';
}

export function createComponentHistoryView(root,store,client){
  const label=(pt,en)=>t(root.ownerDocument.documentElement.lang,pt,en);
  root.innerHTML='<form class="ames-console-form ames-sn-search"><div class="ames-sn-grid ames-sn-grid-direct"><label class="ames-sn-input">'+
    'SN do componente<input name="component_sn" maxlength="128" autocomplete="off" required></label>'+
    '<button class="button primary" type="submit">Consultar histórico</button></div>'+
    '<label class="mes-opt-in"><input type="checkbox" name="include_3012"> Consultar a 3012 se faltarem dados de reparo</label></form>'+
    '<div class="mes-job-strip" role="status" data-component-status></div>'+
    '<div class="mes-pagination"><button class="button secondary" type="button" data-component-resume hidden>'+
    'Retomar pendências</button></div><div data-component-result data-no-i18n></div>';
  const form=root.querySelector('form'),resume=root.querySelector('[data-component-resume]');
  const input=form.elements.component_sn,results=root.querySelector('[data-component-result]');
  const status=root.querySelector('[data-component-status]');
  let page=0,jobId='',result=null,submitting=false,error='';
  async function run(sn){
    if(!sn||submitting)return;
    submitting=true;error='';render();
    try{await client.collect('component',{sn,include_3012:form.elements.include_3012.checked});}
    catch(e){error=String(e.message||e);}
    finally{submitting=false;render();}
  }
  function render(){
    const agent=store.agent(),job=agent.job;
    const component=agent.resultSource==='component'&&job?.result?.lookup_mode==='component';
    const busy=['starting','queued','running','in_progress','cancelling'].includes(job?.status);
    const capable=agent.status==='connected'&&agent.capabilities?.component_history===true;
    form.querySelector('button').disabled=!capable||busy||submitting;
    resume.disabled=!capable||busy||submitting;
    resume.hidden=!component||!job.result.resumable||busy;
    status.textContent=error||(!capable?'Conecte um agente com Histórico do componente.':(
      component||job?.scope?.lookup_mode==='component')?(
        busy?label('Consulta em andamento','Query in progress'):
          job.error?label('Consulta interrompida','Query interrupted'): ''):'');
    if(!component){result=null;results.replaceChildren();return;}
    if(job.id!==jobId){jobId=job.id;page=0;}
    result=job.result;
    results.innerHTML=renderComponentHistory(result,root.ownerDocument.documentElement.lang,page);
  }
  form.addEventListener('submit',event=>{event.preventDefault();void run(input.value.trim());});
  resume.addEventListener('click',()=>{input.value=result?.sn||input.value;void run(input.value.trim());});
  results.addEventListener('click',event=>{
    const button=event.target.closest('[data-component-page]');
    if(button){page+=Number(button.dataset.componentPage);render();}
  });
  return {render};
}
