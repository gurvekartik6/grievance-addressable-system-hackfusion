const {test}=require('node:test');const assert=require('node:assert/strict');const {ApiError,errorMessage,request}=require('../lib/api.ts');
test('API business errors and request references are safe',async()=>{
 const old=global.fetch;try{
  const id='12345678-1234-1234-1234-123456789abc';
  global.fetch=async()=>new Response(JSON.stringify({detail:'Officer designation and acknowledgement required'}),{status:409,headers:{'X-Request-ID':id}});
  await assert.rejects(request('test','/case'),e=>e.status===409&&e.message==='Officer designation and acknowledgement required'&&errorMessage(e).endsWith(id));
  global.fetch=async()=>new Response(JSON.stringify({detail:'private-secret'}),{status:503});
  await assert.rejects(request('test','/case'),e=>!e.message.includes('private-secret'));
 }finally{global.fetch=old}
});
test('network timeout, invalid JSON and no-content responses',async()=>{const old=global.fetch;try{
 global.fetch=async()=>{throw new DOMException('private','TimeoutError')};
 await assert.rejects(request('test','/case'),/Request timed out/);
 global.fetch=async()=>{throw new TypeError('private')};
 await assert.rejects(request('test','/case'),/Network unavailable/);
 global.fetch=async()=>new Response('not json',{status:200});
 await assert.rejects(request('test','/case'),/Invalid service response/);
 global.fetch=async()=>new Response(null,{status:204});
 assert.equal(await request('test','/case'),undefined);
 }finally{global.fetch=old}});
test('concurrent reads share only within one identity and never span writes',async()=>{
 const old=global.fetch, win=global.window;
 global.window={}; let count=0;
 global.fetch=async()=>Response.json({n:++count});
 try{
  const [one,two,other]=await Promise.all([request('a','/cases'),request('a','/cases'),request('b','/cases')]);
  assert.deepEqual(one,two);assert.notEqual(one,two);assert.notDeepEqual(one,other);
  assert.equal(count,2);
  await Promise.all([request('a','/cases'),request('a','/cases','POST',{}),request('a','/cases')]);
  assert.equal(count,5);
 }finally{global.fetch=old;if(win===undefined)delete global.window;else global.window=win}
});


test('deduplicated callers receive independently mutable nested responses',async()=>{
 const old=global.fetch, win=global.window;
 global.window={};let count=0;
 global.fetch=async()=>{count++;return Response.json({nested:{value:1}})};
 try{
  const first=request('a','/cases').then(value=>{value.nested.value=2;return value});
  const second=request('a','/cases');
  const [one,two]=await Promise.all([first,second]);
  assert.equal(count,1);assert.equal(one.nested.value,2);assert.equal(two.nested.value,1);
 }finally{global.fetch=old;if(win===undefined)delete global.window;else global.window=win}
});
test('JSON content type is sent only with a request body',async()=>{
 const old=global.fetch;const seen=[];
 global.fetch=async(_url,options)=>{seen.push(new Headers(options.headers));return Response.json({ok:true})};
 try{
  await request('a','/cases');
  await request('a','/cases','POST',{value:1},'test-key');
  assert.equal(seen[0].get('content-type'),null);
  assert.equal(seen[0].get('authorization'),'Bearer a');
  assert.equal(seen[1].get('content-type'),'application/json');
  assert.equal(seen[1].get('idempotency-key'),'test-key');
 }finally{global.fetch=old}
});


test('invalid and fractional timeout inputs do not prevent requests',async()=>{
 const old=global.fetch;
 global.fetch=async()=>Response.json({ok:true});
 try{
  for(const timeout of [NaN,Infinity,-Infinity,1000.5,-1,100000]){
   assert.deepEqual(await request('a','/cases','GET',undefined,undefined,timeout),{ok:true});
  }
 }finally{global.fetch=old}
});
