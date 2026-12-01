// Runs only on the published Central. Use the same applied line and period as its Monitor.
let panel, output, status, scopeKey='', revision=0, nextRead=0;
function detach() {
  if (panel?.nextElementSibling?.hasAttribute('data-mes-3028-install')) panel.nextElementSibling.hidden=false;
  panel?.remove(); panel=null; scopeKey=''; revision++; nextRead=0;
}
function mount(anchor) {
  panel=document.createElement('section');
  panel.className='mes-context-panel';
  panel.setAttribute('aria-label','Resumo 3028 ao vivo');
  anchor.after(panel);
  if (panel.nextElementSibling?.hasAttribute('data-mes-3028-install')) panel.nextElementSibling.hidden=true;
  const ui=panel.attachShadow({mode:'closed'});
  ui.innerHTML=`<style>:host{display:block;margin-block:1rem}h3{margin:0}p{margin:.4em 0}
    table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:.35rem;border-bottom:1px solid #9997}
    button{font:inherit;cursor:pointer}</style>
    <h3>Resumo 3028 ao vivo</h3><p role="status"></p><div></div><button type="button">Atualizar resumo</button>`;
  status=ui.querySelector('p');output=ui.querySelector('div');
  ui.querySelector('button').onclick=()=>tick(true);
}
async function tick(force=false) {
  const anchor=document.querySelector('#mesConsole [data-console-pane="monitor"] [data-monitor-lines]');
  if (document.hidden || !anchor?.getClientRects().length) {
    if (panel) detach(); return;
  }
  if (!panel?.isConnected || panel.previousElementSibling!==anchor) { detach();mount(anchor); }
  const line=anchor.querySelector('[data-line-tab][aria-pressed=true]')?.dataset.lineTab;
  const range=anchor.querySelector('[data-reading-range]');
  const start=range?.elements.start?.defaultValue, end=range?.elements.end?.defaultValue;
  if (!line || !start || !end) {
    if (scopeKey) { revision++;scopeKey='';nextRead=0; }
    output.replaceChildren();status.textContent='Aguardando a linha e o período da Central.';return;
  }
  const key=[line,start,end].join('|');
  if (!force && key===scopeKey && Date.now()<nextRead) return;
  scopeKey=key; nextRead=Infinity;
  const current=++revision;
  output.replaceChildren();
  const interval=line+' · '+start.replace('T',' ')+' → '+end.replace('T',' ');
  status.textContent='Consultando '+interval;
  try {
    const data=await chrome.runtime.sendMessage({type:'summary3028',line,start,end});
    if (current!==revision) return;
    if (!Array.isArray(data?.rows)) throw Error(data?.error || 'Conexão com o posto indisponível.');
    if (data.rows.length) {
      const table=document.createElement('table');
      const header=table.createTHead().insertRow();
      for (const label of ['Modelo','Turno','Quantidade','Defeitos','FPY']) {
        const th=document.createElement('th');th.textContent=label;header.append(th);
      }
      const body=table.createTBody();
      for (const row of data.rows) {
        const tr=body.insertRow();
        for (const field of ['model','shift','qty','defects','fpy']) tr.insertCell().textContent=row[field];
      }
      output.append(table);
    }
    status.textContent=interval+' · '+(data.rows.length?'Atualizado às '+new Date().toLocaleTimeString('pt-BR'):'Sem registros neste período.');
  } catch (err) {
    if (current===revision) status.textContent=interval+' · '+err.message;
  } finally {
    if (current===revision) nextRead=Date.now()+60000;
  }
}
setInterval(()=>tick(),1000);
document.addEventListener('visibilitychange',()=>tick());
tick();
