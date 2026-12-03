import {formatFactoryDateTime} from './data/time-display.mjs';
import {escapeHtml as esc} from './evidence-view.mjs';

const sourceState=value=>String(value||'').trim().toUpperCase();
const t=(pt,en)=>typeof document!=='undefined'&&document.documentElement?.lang?.startsWith('en')?en:pt;
const SOURCE_PROOF=Object.freeze({
  done:['Completa','Complete'],preserved:['Preservada','Preserved'],pending:['Pendente','Pending'],partial:['Parcial','Partial'],
  error:['Falhou','Failed'],not_run:['Não coletada','Not collected'],
});
const sourceProofLabel=value=>{
  const pair=SOURCE_PROOF[String(value||'').toLowerCase()];
  return pair?t(...pair):t('Não comprovada','Unverified');
};

const stageLabel=x=>({'3074':'3074 · Vínculos físicos','2114':'2114 · Histórico PCBA','3022':'3022 · Processo','3012':'3012 · Reparo e horários históricos'})[x]||x;
const friendlyLine=id=>({'TAN10101':'Linha 1','TAN10102':'Linha 2','TAN10103':'Linha 3'})[id]||id||'Linha não informada';
const pair=(a,b)=>a!=null&&b!=null&&b>0?`${a}/${b}`:'';
export function liveTraceFeed(job={}){
  if(!['deep_trace','trace','deep'].includes(String(job.kind||'')))return '';
  const rows=Array.isArray(job.live_events)?job.live_events.slice(-12).reverse():[];
  const proof=job.result?.stages;
  const incomplete=proof&&Object.values(proof).some(value=>['pending','partial','error'].includes(value));
  const status=String(job.stage==='partial'||(job.status==='done'&&incomplete)?'partial':job.status||'').toLowerCase();
  const busy=['queued','running','starting','in_progress'].includes(status);
  const heading=busy?'Rastreando ao vivo':status==='done'?'Últimas etapas da execução':status==='error'?'Execução interrompida':'Últimas evidências da execução';
  return `<section class="ames-live-feed" data-trace-live-feed aria-label="Evolução da rastreabilidade">
    <div class="section-head"><div><h4>${heading}</h4><p>As leituras aparecem conforme o próprio job informa. Dados parciais não comprovam conclusão.</p></div><span class="status ${status==='error'?'bad':busy?'warn':status==='done'?'ok':'unknown'}">${esc(status||'aguardando')}</span></div>
    ${rows.length?`<div class="ames-live-feed-list" role="log" aria-label="Últimos eventos da coleta">${rows.map(e=>{
      const ref=e.stage==='3074'?e.sn||e.pcba:e.pcba||e.sn;
      const item=e.kind==='component'?[e.item_type,e.item_sn].filter(Boolean).join(' · '):'';
      const failure=pair(e.defect_index,e.defect_total),component=pair(e.component_index,e.component_total),progress=pair(e.current,e.total);
      return `<div class="ames-live-feed-row"><b>${esc(stageLabel(e.stage))}</b><span>${esc(friendlyLine(e.line))}</span>
        <span class="ames-live-feed-target">${esc(ref||'PCBA não informada')}${item?` · ${esc(item)}`:''}</span>
        <small>${failure?`Falha ${esc(failure)}`:''}${component?` · Componente ${esc(component)}`:''}${progress?` · ${esc(progress)}`:''}${e.status?` · ${esc(e.status)}`:''}</small>
      </div>`;
    }).join('')}</div>`:`<p class="mes-context" role="status">${busy?'Aguardando eventos detalhados do agente local.':'Nenhum evento detalhado disponível neste job.'}</p>`}
    <small>Exibição local limitada aos 12 eventos mais recentes. Não adiciona coleta nem envia SNs ao Firebase.</small>
  </section>`;
}

function stageDetail(stage,p){
  if(!p)return '';
  const bits=[`${p.current??'—'}/${p.total??'—'}`];
  if(p.status)bits.push(String(p.status));
  if(p.phase)bits.push(p.phase==='mes'?'leitura A-MES':p.phase==='local'?'processamento dos dados já coletados (sem nova consulta A-MES)':String(p.phase));
  if(p.detail)bits.push(String(p.detail));
  return bits.join(' · ');
}
function trace3074Summary(row){
 const src=row?.['3074']||{},state=sourceState(src.source_status||src.status);
 const diag=src.coverage_diagnostic||{};
 const requested=Number(diag.requested_pcbas??src.requested_pcba_count??0);
 const processed=Number(diag.processed_pcbas??src.processed_pcba_count??0);
 const errors=Number(diag.pcba_errors??src.pcba_error_count??0);
 const partialPages=Number(diag.partial_page_count??0);
 if(state==='COMPLETE')return `3074 · ${esc(processed)}/${esc(requested)} PCBAs · cobertura de extração comprovada (não comprova ausência de falha)`;
 if(state==='PARTIAL'||state==='ERROR'){
  const reasons=Array.isArray(diag.reasons)?diag.reasons.slice(0,6):[];
  // Every candidate here comes from the SAME completed local job, never
  // a guessed SN from another day/snapshot or an additional MES request.
  const itemRows=Array.isArray(src.items)?src.items:[];
  const badSn=new Set();
  for(const item of itemRows){
   if(item&&String(item.status||'').toUpperCase()!=='COMPLETE'&&item.pcba_sn)
    badSn.add(String(item.pcba_sn));
  }
  for(const page of (Array.isArray(diag.partial_pages)?diag.partial_pages:[])){
   const idx=Number(page.pcba_index);
   const item=Number.isInteger(idx)&&idx>0?itemRows[idx-1]:null;
   if(item?.pcba_sn)badSn.add(String(item.pcba_sn));
  }
  const unverified=[...badSn].slice(0,8);
  const details=reasons.map(reason=>({
   pcba_errors:t('PCBAs com erro de consulta','Boards with query errors'),
   pcba_not_complete:t('Consultas de PCBAs não concluídas','Board queries not completed'),
   extjs_pagination_incomplete:t('Páginas da 3074 não comprovadas','Unverified 3074 pages'),
   pcba_count_mismatch:t('Quantidade de PCBAs divergente','Board count mismatch'),
   totals_not_verified:t('Totais da coleta não comprovados','Unverified collection totals')
  })[reason]||reason);
  return `<span class="notice warn" data-trace-3074-detail><b>3074 ${state==='PARTIAL'?t('parcial','partial'):t('indisponível','unavailable')}</b> · ${esc(processed)}/${esc(requested||'—')} PCBAs concluídas · ${esc(errors)} erro(s) · ${esc(partialPages)} ${t('páginas sem cobertura comprovada','unverified pages')}${details.length?` · ${esc(details.join('; '))}`:''}${unverified.length?` · ${t('PCBAs a conferir','Boards to inspect')}: ${esc(unverified.join(', '))}${badSn.size>unverified.length?' …':''}`:''}</span>`;
 }
 return t('3074 · cobertura não comprovada','3074 · unverified coverage');
}
function trace2114Summary(row){
  const src=row?.['2114']||{};
  const state=sourceState(src.source_status||src.status);
  const requested=Number(src.requested_pcba_count||0),processed=Number(src.processed_pcba_count||0),errors=Number(src.pcba_error_count||0),noData=Number(src.pcba_no_data_count||0);
  if(state==='ERROR'){
    return `<span class="notice warn"><b>2114 indisponível</b> · ${esc(processed)}/${esc(requested)} consultadas · ${esc(errors)} erro(s)${src.source_error?`<br>${esc(src.source_error)}`:''}</span>`;
  }
  if(state==='PARTIAL'){
    return `<span class="notice warn"><b>2114 parcial</b> · ${esc(processed)}/${esc(requested)} consultadas · ${esc(errors)} erro(s) · ${esc(noData)} sem dados confirmados${src.source_error?`<br>${esc(src.source_error)}`:''}</span>`;
  }
  if(state==='COMPLETE'){
    return `2114 · históricos no snapshot: ${esc(row.enrichment?.history_rows??'—')} · PCBAs consultadas: ${esc(processed)}/${esc(requested)} · sem dados confirmados: ${esc(noData)}`;
  }
  // Backward-compatible display for older/synthetic jobs that predate the
  // explicit source_status contract. A real current source error always carries
  // source_status and is handled above, so UNKNOWN is never converted to zero.
  if(row?.enrichment && Object.hasOwn(row.enrichment,'history_rows'))return `2114 · históricos no snapshot: ${esc(row.enrichment.history_rows)}`;
  return '2114 · fonte não executada / estado desconhecido';
}
function trace3022Summary(row){
  const src=row?.['3022']||{};
  if(!Object.keys(src).length)return '3022 · fonte não executada';
  const state=String(src.status||'unknown').toLowerCase();
  const timing=src.timing||{};
  return `3022 · eventos coletados: ${esc(src.events??'—')} · contextos: ${esc(src.contexts??'—')} · ${esc(state)} · ${esc(src.processed??'—')}/${esc(src.requested??'—')} PCBAs processadas · ${esc(src.errors??0)} erro(s)${timing.query_avg_ms!=null?` · média MES ${esc(timing.query_avg_ms)} ms`:''}`;
}
function trace3012Summary(row){
  const src=row?.['3012'];
  if(!src)return '';
  const scope=src.current_target_count!=null?` · ${esc(src.current_target_count)} ${t('atuais','current')} + ${esc(src.historical_target_count??0)} ${t('anteriores','prior')}`:'';
  const failures=(Array.isArray(src.failed)?src.failed:[]).slice(0,3);
  return `<br>3012 · ${t('PCBAs do escopo consultadas','In-scope boards queried')}: ${esc(src.completed??0)}/${esc(src.target_count??'—')}${scope} · ${t('janela solicitada','requested window')}: ${esc(src.window_start||'—')} → ${esc(String(src.window_end||'—').slice(0,10))} · ${t('registros encontrados','records found')}: ${esc(src.records_count??0)}${src.omitted?` · ${esc(src.omitted)} ${t('pendentes por limite/erro','pending due to limit/error')}`:''} · ${t('cobertura','coverage')}: ${esc(sourceProofLabel(src.status))}${src.warning?`<br>${esc(src.warning)}`:''}${failures.map(f=>`<br><strong>3012 · ${t('falha na consulta','query failure')}</strong> · ${esc(f.sn||'—')} · ${esc(f.error||'sem diagnóstico')}`).join('')}`;
}

export function elapsedJobTime(job={},clockMs=Date.now()){
  const begun=Date.parse(job.started_at||job.created_at||'');
  const finished=Date.parse(job.finished_at||'');
  if(!Number.isFinite(begun))return '—';
  const ending=Number.isFinite(finished)?finished:clockMs;
  const seconds=Math.max(0,Math.floor((ending-begun)/1000));
  const hours=Math.floor(seconds/3600),minutes=Math.floor(seconds%3600/60),remaining=seconds%60;
  return hours?`${hours}h ${String(minutes).padStart(2,'0')}min ${String(remaining).padStart(2,'0')}s`:
    `${minutes}min ${String(remaining).padStart(2,'0')}s`;
}

export function collectionStatus(state,{continuation=false}={}){
  const job=state.job;
  const error=state.error?`<div role="alert" class="notice warn">${esc(state.error)}</div>`:'';
  if(state.submitting)return error+'<p role="status">Iniciando rastreabilidade...</p>';
  if(!job)return error||'<p>Nenhuma coleta iniciada nesta sessão.</p>';
  if(job.kind==='analysis'&&job.collection_summary){
    const receipt=job.collection_summary,lines=Object.keys(receipt.snapshot_ids),pending=receipt.pending_lines;
    const heading=(pending.length?t('Concluída parcialmente','Partially completed'):t('Coleta concluída','Collection completed'))+' — '+lines.length+
      t(' de ',' of ')+(lines.length+pending.length)+t(' linhas salvas',' lines saved');
    const counts=[['summary_quantity','Produzidas','Produced'],['summary_defective_units','Unidades defeituosas','Defective units'],
      ['native_grouped_total','Agrupamento','Grouped'],['native_detail_occurrences','Ocorrências','Occurrences'],['unique_pcbas','PCBAs distintas','Distinct boards']];
    const gridNames={summary:t('resumo','summary'),classification:t('classificação','classification'),
      grouped:t('agrupamento','grouped'),detail:t('detalhe','detail')};
    return `${error}<div class="ames-job-head" role="status"><b>${heading}</b><span>Job ${esc(job.id)}</span></div>
      <p>${esc(formatFactoryDateTime(receipt.period_start))} → ${esc(formatFactoryDateTime(receipt.period_end))} ·
        ${t('Origem local','Local source')} ${esc(receipt.source_id||'—')} · ${esc(formatFactoryDateTime(receipt.started_at))}
        · ${receipt.instance_verified?t('Instância atual confirmada','Current instance verified'):t('Instância do recibo não confirmada','Receipt instance unverified')}</p>
      <ul>${lines.map(line=>`<li>${esc(friendlyLine(line))} · snapshot ${esc(receipt.snapshot_ids[line])}${receipt.revisions?.[line]?' / r'+esc(receipt.revisions[line].revision):''}${receipt.line_counts?.[line]?'<br><small>'+counts
        .map(([key,pt,en])=>t(pt,en)+' '+esc(receipt.line_counts[line][key]??'—')).join(' · ')+'</small>':''}
        ${Object.keys(receipt.line_counts?.[line]?.grid_pages||{}).length?`<br><small>${t('Páginas verificadas','Verified pages')} ·
          ${esc(Object.entries(receipt.line_counts[line].grid_pages).map(([grid,pages])=>gridNames[grid]+' '+pages).join(' · '))}</small>`:''}
        ${receipt.line_counts?.[line]?.varied_group_comment?`<br><small>${t('O texto do agrupamento variou. Uma resposta integral foi preservada.',
          'Grouped text changed. One complete response was retained.')}</small>`:''}</li>`).join('')}
      ${pending.map(line=>`<li>${esc(friendlyLine(line))} · ${esc(receipt.line_errors[line])}</li>`).join('')}</ul>
      `;
  }
  if(job.kind==='analysis'&&job.status==='error'){
    return `${error}<div class="ames-job-head" role="alert"><b>${t('Coleta encerrada sem linhas salvas','Collection ended without saving any lines')}</b><span>Job ${esc(job.id)}</span></div>
      <p>${esc(job.message||job.error||t('Falha sem diagnóstico disponível','Failure without available diagnostics'))}</p>
      <small>${t('Tempo decorrido','Elapsed time')}: ${esc(elapsedJobTime(job))}</small>`;
  }
  const mode=job.scope?.trace_mode||job.result?.scope?.trace_mode||'full';
  const progress=job.stage_progress||{};
  const result=job.result?.deep_trace;
  // A newer Full/Reuso job may explicitly exclude historical 3012. Never
  // display an intentionally skipped source as an incomplete collection.
  // Legacy jobs with no include_3012 flag did include it by default.
  const include3012=job.scope?.include_3012??job.result?.scope?.include_3012;
  const has3012=mode==='history_only'||include3012===true||
    (include3012==null&&['full','reuse_only'].includes(mode));
  const stages=job.kind!=='deep_trace'?Object.keys(progress):mode==='history_only'?['3012']:mode==='process_only'?['3022']:mode==='reuse_only'?(has3012?['3074','2114','3012']:['3074','2114']):has3012?['3074','2114','3022','3012']:['3074','2114','3022'];
  const completedTrace=job.kind==='deep_trace'&&['done','error','cancelled','skipped'].includes(job.status);
  const sourceStages=job.result?.stages||{};
  const pending=job.result?.recovery?.pending||{};
  const unverified=completedTrace?stages.filter(stage=>Object.hasOwn(pending,stage)||!['done','preserved'].includes(sourceStages[stage])):[];
  const continuationAction=continuation&&unverified.length?`<p><button type="button" class="button primary" data-trace-continue>${t('Concluir coleta pendente','Finish pending collection')}</button>
    <small>${unverified.map(stage=>esc(stage)+' · '+(Number.isSafeInteger(pending[stage])?pending[stage]+' '+t('pendentes','pending'):t('quantidade a confirmar','count unverified'))).join(' · ')}</small></p>`:'';
  const sourceWarning=unverified.length?`<div class="notice warn" data-trace-source-coverage role="status"><b>${t('Cobertura não comprovada','Coverage not verified')}</b> · ${unverified.map(stage=>`${esc(stage)}: ${esc(sourceProofLabel(sourceStages[stage]||(Object.hasOwn(pending,stage)?'pending':null)))}`).join(' · ')}. ${t('Job finalizado não significa fontes completas.','Finished job does not mean complete sources.')}</div>`:'';
  const resumeNotice=job.scope?.resumed_from_job?`<div class="notice warn" data-trace-recovery-active><b>${t('Recuperação seletiva automática','Automatic selective recovery')}</b> · ${t('job anterior','previous job')} ${esc(job.scope.resumed_from_job)}. ${t('Lê apenas lacunas verificadas na mesma revisão de origem; dados já comprovados são preservados.','Reads only verified gaps from the same source revision; previously proven data is preserved.')}</div>`:'';
  const failures3012=completedTrace?Object.entries(result||{}).flatMap(([line,row])=>(Array.isArray(row?.['3012']?.failed)?row['3012'].failed:[]).map(f=>({line,...f}))):[];
  const periodWarning=failures3012.length?`<div class="notice warn" data-trace-3012-failures role="alert"><b>3012 ${t('interrompida — histórico não coberto até hoje','interrupted — history not covered through today')}</b> · ${esc(failures3012.length)} ${t('consulta(s) com erro','query failure(s)')}. ${failures3012.slice(0,2).map(f=>`<p>${esc(f.line)} · ${esc(f.sn)} · ${esc(f.error||'sem diagnóstico')}</p>`).join('')}${failures3012.length>2?`<small>+${failures3012.length-2} ${t('erro(s) no resultado detalhado','additional errors in details')}</small>`:''}</div>`:'';
  const terminal=['done','error','cancelled','skipped'].includes(job.status);
  const overall=job.status==='done'?100:Math.min(terminal?100:99,Math.max(0,Math.round(Number(job.progress)||0)));
  const mesWait=job.status==='queued'||job.mes_state==='waiting_mes'
    ?`<div class="notice warn" data-mes-waiting role="status">${t('Aguardando a sessão A-MES ficar livre. O job está na fila; isso não significa que uma PCBA esteja sendo consultada neste momento.','Waiting for the A-MES session. This job is queued, not currently querying a board.')}</div>`:'';
  const statusLabel=completedTrace?(unverified.length?t('Encerrada com pendências','Ended with pending sources'):
    t('Encerrada','Ended')):job.status;
  return `${error}${mesWait}<div class="ames-job-head"><b>Job ${esc(job.id)}</b><span>${esc(statusLabel)}</span></div><p>${esc(job.message||job.error||(completedTrace?statusLabel:'Aguardando execução.'))}</p>
    ${completedTrace?'':`    <section class="ames-overall-progress" data-trace-overall-progress><div class="ames-overall-progress-head"><strong>${t('Progresso geral estimado','Estimated overall progress')} · ${overall}%</strong><span>${t('Tempo decorrido','Elapsed time')}: <b data-trace-elapsed>${esc(elapsedJobTime(job))}</b></span></div><progress max="100" value="${overall}" aria-label="${t('Progresso geral da coleta','Overall collection progress')}"></progress><small>${t('Progresso das etapas, não porcentagem de dados comprovados nem previsão de tempo restante.','Stage progress, not a verified-data percentage or remaining-time estimate.')}</small></section>`}
    ${resumeNotice}${sourceWarning}${periodWarning}${continuationAction}
    ${job.kind==='deep_trace'?`<p>${stages.join(' → ')}</p>`:''}
    <div class="ames-progress-list">${stages.map(stage=>{const p=progress[stage];const disabled=stage==='3012'&&job.scope?.include_3012===false;return `<article><b>${stage}</b> · <span>${esc(p?.line||(completedTrace?'—':'Linha aguardando informação'))}</span>${p?`${completedTrace?'':`<progress max="100" value="${Math.max(0,Math.min(100,Number(p.line_percent)||0))}"></progress>`}<small>${esc(stageDetail(stage,p))}</small>`:completedTrace?'':` · ${disabled?t('Não programada pelo agente','Not scheduled by agent'):esc(job.stage===stage?'Em execução':'Aguardando')}`}${completedTrace?`<small data-trace-source-stage="${esc(stage)}"> · ${t('Cobertura','Coverage')}: ${esc(sourceProofLabel(sourceStages[stage]||(Object.hasOwn(pending,stage)?'pending':null)))}</small>`:''}</article>`;}).join('')}</div>
    ${liveTraceFeed(job)}
    ${completedTrace&&result?`<section data-trace-result><h4>Resultado da coleta</h4><p>Valores informados pelo job; erro/indisponibilidade de uma fonte nunca é convertido em zero.</p>${Object.entries(result).map(([line,r])=>`<article><b>${esc(line)}</b>${r.skipped?`<p>${esc(r.reason||'Linha sem ocorrências no escopo.')}</p>`:`<p>Escopo consultado: ${esc(r.scope?.records??'—')} ocorrências · ${esc(r.scope?.unique_pcbas??'—')} PCBAs</p><p>${mode==='history_only'?'':`${trace3074Summary(r)}<br>3074 · ${t('materiais salvos no snapshot','materials stored in snapshot')}: ${esc(r.enrichment?.material_rows??'—')}<br>${trace2114Summary(r)}<br>${trace3022Summary(r)}`}${trace3012Summary(r)}</p>${(r['3022']?.warnings||[]).map(w=>`<p class="notice warn">${esc(w)}</p>`).join('')}`}</article>`).join('')}</section>`:''}`;
}
