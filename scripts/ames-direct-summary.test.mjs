import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import vm from 'node:vm';
import test from 'node:test';

const base=new URL('../tools/mes-3028-edge/',import.meta.url);
const worker=await fs.readFile(new URL('posto.js',base),'utf8');
const mes=await fs.readFile(new URL('mes.js',base),'utf8');
const query={type:'summary3028',line:'TAN10102',start:'2026-01-01T07:00',end:'2026-01-02T07:00'};
const createRow=n=>({lineId:query.line,prodModel:'test-'+n,workShift:'ALL',qty:'10',totalDefectQty:1,fpy:'90%',privateColumn:'excluded'});

function loadReader(handler) {
  const chrome={runtime:{onMessage:{addListener(){}}}};
  return vm.runInNewContext(mes+'\nsummary3028',{chrome,fetch:handler,URL,AbortSignal,location:new URL('http://172.29.185.215/asymes/home')});
}
test('pages the fixed MES endpoint and returns only summary fields for the exact line',async()=>{
  const requests=[];
  const read=loadReader(async(url,init)=>{
    assert.equal(url.pathname,'/asymes/service/AwipViewFpyInquireList.json');
    assert.equal(init.credentials,'same-origin');
    const body=JSON.parse(init.body);
    requests.push(body);
    return Response.json({success:true,total:11,list:Array.from({length:body.page===1?10:1},(_,i)=>createRow(body.start+i))});
  });
  const {rows}=await read(query);
  assert.equal(rows.length,11);
  assert.deepEqual(Object.keys(rows[10]),['model','shift','qty','defects','fpy']);
  assert.deepEqual(requests.map(r=>[r.lineId,r.dateFrom,r.startTimeZone,r.start]),[[query.line,'20260101','07',0],[query.line,'20260101','07',10]]);
});
test('rejects mixed-line results and expired sessions',async()=>{
  const read=loadReader(async()=>Response.json({success:true,total:1,list:[{...createRow(0),lineId:'TAN10101,TAN10102'}]}));
  await assert.rejects(read(query),/fora da linha/);
  await assert.rejects(loadReader(async()=>new Response('login'))(query),/sessão/);
});
test('routes messages only from the official Central to the MES home in the same window',async()=>{
  let listener;
  const sent=[];
  const chrome={runtime:{onMessage:{addListener(fn){listener=fn;}}},tabs:{
    query:async filters=>{assert.equal(filters.windowId,7);return [{id:11,url:'http://172.29.185.215/asymes/home'}];},
    sendMessage:async(id,body,options)=>{sent.push([id,body.line,options.frameId]);return {rows:[]};}
  }};
  vm.runInNewContext(worker,{chrome,URL});
  const sender={frameId:0,tab:{windowId:7},url:'https://pedrokam700.github.io/Central-de-Controle-/'};
  assert.equal(listener(query,{...sender,url:'https://example.com/'},()=>assert.fail()),undefined);
  await new Promise(resolve=>listener(query,sender,resolve));
  assert.deepEqual(sent,[[11,query.line,0]]);
});
