// The request runs on the MES origin. Only the summary columns used by the panel leave this tab.
async function summary3028({line, start, end}) {
  if (!/^TAN1010[123]$/.test(line)) throw Error('Linha da Central inválida.');
  const hour = /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):00$/;
  if (!hour.test(start) || !hour.test(end) || start >= end) throw Error('A 3028 requer um período com horas inteiras.');
  const filters = {lineId:line,area:'TA',productionType:'LC',procstep:'1',
    dateFrom:start.slice(0,10).replaceAll('-',''),dateTo:end.slice(0,10).replaceAll('-',''),
    startTimeZone:start.slice(11,13),endTimeZone:end.slice(11,13)};
  const rows = [];
  const pages = new Set();
  let total;
  for (let page=1; ; page++) {
    const url = new URL('/asymes/service/AwipViewFpyInquireList.json',location.origin);
    url.searchParams.set('_dc',Date.now());
    const res = await fetch(url,{method:'POST',credentials:'same-origin',redirect:'error',cache:'no-store',
      signal:AbortSignal.timeout(20000),headers:{'Content-Type':'application/json','Accept':'application/json'},
      body:JSON.stringify({...filters,page,start:(page-1)*10,limit:10})});
    if (res.status===401 || res.status===403 || !res.headers.get('content-type')?.includes('application/json'))
      throw Error('Verifique a sessão e a permissão para consultar a 3028 no A-MES.');
    if (!res.ok) throw Error('O A-MES respondeu com HTTP '+res.status+'.');
    const data = await res.json();
    if (data.success!==true || !Array.isArray(data.list) || !Number.isSafeInteger(data.total) || data.total<0)
      throw Error('O MES não confirmou o resumo 3028.');
    if (total!==undefined && total!==data.total) throw Error('O total mudou durante a leitura.');
    total=data.total;
    const signature=JSON.stringify(data.list);
    if (pages.has(signature) || data.list.length>10 || rows.length+data.list.length>total)
      throw Error('Paginação inconsistente na resposta do MES.');
    pages.add(signature);
    for (const row of data.list) {
      if (row?.lineId!==line) throw Error('O MES devolveu um resumo fora da linha selecionada.');
      for (const key of ['qty','totalDefectQty','fpy']) {
        if (!['number','string'].includes(typeof row[key]) || String(row[key]).trim()==='') throw Error('Resumo 3028 incompleto.');
      }
      rows.push({model:String(row.prodModel??''),shift:String(row.workShift??''),qty:row.qty,defects:row.totalDefectQty,fpy:row.fpy});
    }
    if (rows.length===total) return {rows};
    if (data.list.length!==10) throw Error('A página do MES veio incompleta.');
  }
}
chrome.runtime.onMessage.addListener((query,sender,respond) => {
  if (sender.id!==chrome.runtime.id || query?.type!=='summary3028' || location.pathname!=='/asymes/home') return;
  summary3028(query).then(respond, err=>respond({error:err instanceof TypeError || err.name==='TimeoutError'
    ? 'O A-MES não respondeu. Verifique a rede e a sessão do posto.' : err.message}));
  return true;
});
