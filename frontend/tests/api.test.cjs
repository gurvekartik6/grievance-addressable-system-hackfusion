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
