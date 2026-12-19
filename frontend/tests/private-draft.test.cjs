const test=require('node:test');
const assert=require('node:assert/strict');
const {draftSlot,sealDraft,openDraft}=require('../lib/private-draft.ts');
test('offline copies are encrypted and bound to an account and passphrase',async()=>{
 const token=sub=>'x.'+Buffer.from(JSON.stringify({iss:'test',sub})).toString('base64url')+'.x';
 const id=await draftSlot(token('one')),other=await draftSlot(token('two'));
 const data={answer:'Private landmark',stage:'issue'},phrase='local test phrase';
 const record=await sealDraft(id,phrase,data);
 assert.ok(!record.includes(data.answer));
 assert.deepEqual(await openDraft(id,phrase,record),data);
 await assert.rejects(openDraft(other,phrase,record));
 await assert.rejects(openDraft(id,'a different phrase',record));
 await assert.rejects(sealDraft(id,'short',data));
});
test('visual comparison ignores small changes and identifies distinct regions',()=>{
 const {differenceMask}=require('../lib/photo-difference.ts');
 const blank=new Uint8ClampedArray(16);
 assert.deepEqual([...differenceMask(blank,blank)],[0,0,0,0]);
 const after=Uint8ClampedArray.from([0,0,0,255,3,3,3,255,230,210,200,255,255,255,255,255]);
 assert.deepEqual([...differenceMask(blank,after)],[0,0,1,1]);
 assert.throws(()=>differenceMask(blank,after.slice(4)));
});
