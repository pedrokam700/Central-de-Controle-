import {buildReuseHistoryTimeline,buildReuseOperationalRows} from './data/reuse-history-timeline.mjs';
import {analysisScope2114} from './data/reuse-cohorts.mjs';
import {formatFactoryDateTime} from './data/time-display.mjs';
import {escapeHtml as esc} from './evidence-view.mjs';
const t=(pt,en)=>globalThis.document?.documentElement?.lang?.startsWith('en')?en:pt;
const clock=value=>value?esc(formatFactoryDateTime(value)):'—';
const scopes=()=>({board_disassembly:t('Desmontagem da placa registrada','Board disassembly recorded'),phone_disassembly:t('Desmontagem do telefone registrada','Phone disassembly recorded'),battery_cover_only:t('Somente tampa da bateria','Battery cover only'),not_recorded:t('Análise não informada','Analysis not recorded'),other:t('Outra análise','Other analysis')});
const role=(kind,source)=>({defect_author:t('Autor do registro da falha','Defect record author'),
 repair_user:'Repair User · '+source,process_operator:t('Operador observado · 3022','Observed operator · 3022')})[kind];
function visiblePerson(a,source,{audit=false}={}){
 const name=a.name_conflict&&!audit?null:a.name;
 return `<div class="ames-reuse-visible-value">${esc(name||a.id||'—')}<small>${esc(role(a.role,source))}${name&&a.id?' · '+esc(a.id):''}${a.name_conflict?' · '+t('Nomes conflitantes; autoria não comprovada','Conflicting names; authorship unproven'):!name?' · '+t('nome não comprovado','name unproven'):''}</small></div>`;
}
function bindingText(bindings){
 return [...new Set(bindings.map(b=>`<div>${['Y','N'].includes(b.usage_status)?`${t('Vínculo','Binding')} 3074 · ${esc(b.usage_status)}`:t('Histórico 3074 · Y/N não comprovado','3074 history · Y/N unproven')}${b.role==='previous'?` · ${t('Anterior','Previous')}`:b.role==='investigated'?` · ${t('PCBA investigada','Investigated board')}`:''}
  ${b.bind_time_utc?`<small>Bind Time: ${clock(b.bind_time_utc)}</small>`:''}${b.unbind_time_utc?`<small>Unbind Time: ${clock(b.unbind_time_utc)}</small>`:''}</div>`))].join('')||'—';
}
function provenance(e){
 const fields=[['source_id',e.source_id],[t('Linha','Line'),e.line_id],['snapshot',e.snapshot_id],
  [t('revisão','revision'),e.snapshot_revision],['record',e.record_id||e.event_id||e.row_key||e.defect_key],
  [t('período','period'),e.period&&typeof e.period==='object'?JSON.stringify(e.period):e.period],['raw_ref',e.raw_ref]];
 return fields.filter(([,v])=>v!==null&&v!==undefined&&v!=='').map(([k,v])=>`<small>${esc(k)}: ${esc(v)}</small>`).join('')||t('Origem/revisão não comprovadas','Source/revision unproven');
}
const historicalRelation=e=>e.current_comparison==='EXACT'?t('Mesma falha','Same defect'):
 e.current_comparison==='SIMILAR'?t('Mesma família','Same family'):
 e.current_comparison==='OTHER'?t('Outra falha','Different defect'):t('Indeterminada','Undetermined');
export function renderReuseHistoryTimeline(input={}, {board=false,status={}}={}){
 const rows=buildReuseHistoryTimeline(input);
 const {operational,unassociated2114}=buildReuseOperationalRows(rows,{compactComponentHistory:!board});
 const compact=operational.length?`<div class="table-wrap ames-component-comparison${board?' ames-board-comparison':''}"><table><thead><tr>
  <th>PCBA / ${t('Vínculo','Binding')} 3074</th><th>${t('Falha','Failure')}</th>
  <th>${t('Análise 2114','2114 analysis')}</th><th>${t('Hora da falha','Failure time')}</th>
  <th>${t('Técnico AT','Repair technician')}</th><th>${t('Hora do reparo','Repair time')}</th>
  <th>${t('Comentário AT','AT comment')}</th><th>${t('Relação com a falha atual','Relation to current failure')}</th></tr></thead>
  <tbody>${operational.map(e=>{
   const repair=e.source_view==='3012',visit=e.source_view==='3022',supplemental=repair||visit;
   const person=e.actors.find(a=>a.role===(visit?'process_operator':'repair_user'));
   const author=e.actors.find(a=>a.role==='defect_author');
   const relation=visit?t('Passagem observada · 3022','Observed visit · 3022'):
    repair?(e.linked_intervention?t('Falha identificada · atendimento separado','Identified failure · separate intervention'):
     t('Sem associação individual · 3012','No individual association · 3012')):
    e.source_view==='3028'?t('Falha atual','Current failure'):historicalRelation(e);
   const label=visit?e.operation_name||e.process||e.station:
    e.defect_desc||e.defect_code||(repair?t('Atendimento 3012','3012 intervention'):t('Histórico não disponível','History unavailable'));
   const chronology=({prior_clock:t('Anterior · horário comprovado','Earlier · verified time'),
    prior_sequence:t('Anterior · sequência da mesma PCBA','Earlier · same-board sequence'),
    possible_mirror:t('Pode ser o mesmo evento','May be the same event'),
    later:t('Posterior','Later'),undetermined:t('Ordem indeterminada','Order unproven')})[e.comparison_chronology];
   return `<tr data-operational-failure-row data-operational-source="${esc(e.source_view)}"><td class="ames-component-compare-pcba">${esc(e.pcba_sn)}
    ${e.bindings.length?bindingText(e.bindings):''}${e.proven_use_index?`<small>${esc(e.proven_use_index)}${t('º uso',' · use')}</small>`:''}</td>
    <td><strong>${esc(label||t('Passagem 3022','3022 visit'))}</strong>
    ${e.defect_code?`<small>${esc(e.defect_code)}</small>`:''}
    ${author?visiblePerson(author,e.source_view):''}
    ${visit?`<small>3022${e.station?' · '+esc(e.station):''}${e.event_time?' · '+t('Passagem','Visit')+' '+clock(e.event_time):''}</small>`:repair?`<small>${t('Atendimento · 3012','Intervention · 3012')}</small>`:''}</td>
    <td>${e.source_view==='2114'||e.analysis_from_2114?esc(e.defect_type||'—'):'—'}</td><td>${visit?'—':clock(e.defect_time)}</td>
    <td>${person?visiblePerson(person,e.repair_source||e.source_view):'—'}</td><td>${visit?'—':clock(e.repair_time)}</td>
    <td>${e.repair_comment?`<div class="ames-reuse-visible-comment" style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(e.repair_comment)}</div>`:'—'}</td>
    <td>${esc(relation)}${!supplemental&&chronology?`<small>${esc(chronology)} ·
      ${e.mounted_at_historical_failure?t('presença comprovada','mounting verified'):t('presença não comprovada','mounting unproven')}</small>`:''}</td></tr>`;
  }).join('')}</tbody></table>${operational.length>20?`<nav data-operational-pages aria-label="${t('Páginas de falhas','Failure pages')}"><button type="button" class="button secondary" data-page-step="-1">${t('Anterior','Previous')}</button> <span aria-live="polite"></span> <button type="button" class="button secondary" data-page-step="1">${t('Próxima','Next')}</button></nav>`:''}</div>`:'';
 const coverageText={
  error:t('Leitura local indisponível; evidências já carregadas preservadas. Ausência não comprovada.','Local read unavailable; loaded evidence preserved. Absence unproven.'),
  loaded:t('Cache local consultado; ausência de registros não comprova ausência no MES.','Local cache read; no rows does not prove MES absence.'),
  not_collected:t('Fonte não coletada nesta revisão.','Source not collected in this revision.'),
  not_loaded:t('Cache local não consultado; cobertura não comprovada.','Local cache not queried; coverage unproven.'),
  complete:t('Cobertura comprovada nesta revisão.','Coverage verified in this revision.'),
  partial:t('Há observações armazenadas com cobertura parcial.','Stored observations have partial coverage.'),
  observed_partial:t('Há observações armazenadas com cobertura parcial.','Stored observations have partial coverage.')
 };
 const warnings=Object.entries(status).map(([view,value])=>`<p class="mes-context" data-timeline-coverage="${esc(view)}">${esc(view)} · ${coverageText[value]||t('Cobertura da fonte não comprovada.','Source coverage unverified.')}</p>`).join('');
 return `<section data-reuse-history-timeline data-reuse-3012-history>
 ${compact}
 <details data-reuse-technical><summary>${t('Evidências técnicas · 2114, 3028, 3012 e 3022','Technical evidence · 2114, 3028, 3012 and 3022')}</summary>
 <p class="mes-context">${t('Registros de origem, com seus horários e papéis.','Source records with their own times and roles.')}</p>
 <div class="table-wrap ames-component-comparison${board?' ames-board-comparison':''}"><table><thead><tr>
 <th>PCBA / ${t('Vínculo','Binding')} 3074</th><th>${t('Falha / processo','Fault / process')}</th>
 <th>${t('Análise 2114 / reparo','2114 analysis / repair')}</th>
 <th>${t('Hora da falha / passagem','Fault / visit time')}</th><th>${t('Técnico / papel','Person / role')}</th>
 <th>${t('Hora do reparo','Repair time')}</th><th>${t('Comentário AT','AT comment')}</th><th>${t('Origem','Source')}</th>
 </tr></thead><tbody>${rows.map(e=>{
  const failure=['2114','3028'].includes(e.source_view);
  return `<tr data-reuse-timeline-row data-source-view="${esc(e.source_view)}" data-event-key="${esc(e.identity)}" data-pcba="${esc(e.pcba_sn)}" data-defect-code="${esc(e.defect_code||'')}" ${failure?'data-reuse-source-row':''} ${board&&failure?'data-board-failure-row':''} ${e.source_view==='3012'?'data-reuse-3012-occurrence':''}>
  <td class="ames-component-compare-pcba">${esc(e.pcba_sn)}${input.bindings?.length?bindingText(e.bindings):board&&failure?`<small>${e.source_view==='3028'?t('Atual','Current'):t('Histórico','Historical')}</small>`:'' }</td>
  <td><strong>${esc(e.defect_desc||e.operation_name||e.process||e.station||(e.source_view==='3074'?t('Histórico não disponível','History unavailable'):'—'))}</strong><small>${esc(e.defect_code||e.station||'')}</small>${e.recurrence_pcba_count>1?`<small>${t('Mesma falha em','Same fault on')} ${esc(e.recurrence_pcba_count)} PCBAs</small>`:''}</td>
  <td>${e.defect_type?`<span class="ames-reuse-time-line">${esc(e.defect_type)}</span>`:e.repair_desc||e.repair_code||e.repaired_location?'':'—'}${e.source_view==='2114'?`<small>${t('Escopo do processo','Process scope')}: ${esc(scopes()[e.analysis_scope]||scopes()[analysisScope2114(e.defect_type)])}</small><small>Repair: ${esc(e.repair_status||'—')}</small><small>${!e.history_order_proven?t('Ordem não comprovada','Order unproven'):e.repeat_exact_prior_count?t('Mesma falha anterior','Same prior defect')+' ('+e.repeat_exact_prior_count+')':e.repeat_family_prior_count?t('Mesma família anterior','Same prior family'):'—'}</small>`:esc([e.repair_status,e.repair_desc||e.repair_code,e.repaired_location].filter(Boolean).join(' · '))}</td>
  <td>${e.defect_time?`<span title="Defect Time">${clock(e.defect_time)}</span>`:''}${e.event_time?`<span title="Tran Time">${clock(e.event_time)}</span>`:e.defect_time?'':'—'}</td>
  <td>${e.actors.length?e.actors.map(a=>visiblePerson(a,e.source_view,{audit:true})).join(''):'—'}</td>
  <td title="Repair Time">${clock(e.repair_time)}</td>
  <td><div class="ames-reuse-visible-comment" style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(e.repair_comment||'—')}</div></td>
  <td><details data-event-proof><summary>${esc(e.source_view)}${e.hist_seq!==null?` · Hist Seq ${esc(e.hist_seq)}`: ''}</summary>${provenance(e)}</details>${e.sort_at===null?`<small>${t('Horário não comprovado','Timestamp unproven')}</small>`: ''}${unassociated2114.has(e)?`<small>${t('Associação com atendimento 3012 indeterminada','Association with 3012 intervention unproven')}</small>${e.current_comparison?`<small>${esc(historicalRelation(e))}</small>`:''}`:''}</td></tr>`;
 }).join('')}</tbody></table></div>
 ${rows.length>20?`<nav data-history-pages hidden aria-label="${t('Páginas do histórico','History pages')}"><button type="button" class="button secondary" data-page-step="-1">${t('Anterior','Previous')}</button> <span aria-live="polite"></span> <button type="button" class="button secondary" data-page-step="1">${t('Próxima','Next')}</button></nav>`:''}${warnings}
 ${!rows.length?`<p class="ames-reuse-unproven">${t('Eventos não disponíveis nesta leitura; ausência não comprovada.','Events unavailable in this reading; absence unproven.')}</p>`:''}
 </details></section>`;
}

export function paginateReuseHistory(section){
 if(!section)return;
 for(const [control,selector] of [['data-operational-pages','data-operational-failure-row'],['data-history-pages','data-reuse-timeline-row']]){
 const nav=section.querySelector('['+control+']');
 if(!nav)continue;
 const rows=[...section.querySelectorAll('['+selector+']')];
 let page=0;
 function paint(){
  const visible=rows;
  page=Math.max(0,Math.min(page,Math.ceil(visible.length/20)-1));
  const start=20*page,shown=new Set(visible.slice(start,start+20));
  for(const row of rows)row.hidden=!shown.has(row);
  nav.hidden=visible.length<=20;
  nav.querySelector('span').textContent=`${start+1}–${Math.min(start+20,visible.length)} ${t('de','of')} ${visible.length}`;
  nav.querySelector('[data-page-step="-1"]').disabled=page===0;
  nav.querySelector('[data-page-step="1"]').disabled=start+20>=visible.length;
 }
 nav.addEventListener('click',event=>{
  const step=event.target.closest('[data-page-step]');if(!step)return;
  page+=Number(step.dataset.pageStep);paint();
 });
 paint();
 }
}
