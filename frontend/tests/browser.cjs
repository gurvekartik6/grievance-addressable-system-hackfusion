const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async () => {
 const browser = await chromium.launch({headless:true});
 try {
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:3000/');
  await page.getByRole('heading',{name:'Public grievance services'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  await page.goto('http://127.0.0.1:3000/officer');
  await page.getByRole('heading',{name:'Officer workspace'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Refresh queue'}).count(),0);
  await page.goto('http://127.0.0.1:3000/?code=invalid&state=invalid');
  await page.waitForFunction(()=>location.search==='');
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  const state='s'.repeat(43), verifier='v'.repeat(43);
  const token='e30.'+Buffer.from(JSON.stringify({exp:Math.floor(Date.now()/1000)+120})).toString('base64url')+'.synthetic';
  await page.route('https://identity.example.test/oauth/token',route=>route.fulfill({json:{access_token:token,token_type:'Bearer'}}));
  await page.route('https://api.example.test/api/v1/**',async route=>{
   const path=new URL(route.request().url()).pathname;
   assert.equal(route.request().headers().authorization,'Bearer '+token);
   if(path.endsWith('/workspace/access')) return route.fulfill({json:{citizen:true,officer:false,department:false,admin:false}});
   if(path.endsWith('/categories')) return route.fulfill({json:[{id:'synthetic-category',code:'TEST',name:'Synthetic category'}]});
   return route.fulfill({status:401,json:{}});
  });
  await page.evaluate(({state,verifier})=>sessionStorage.setItem('jansahayak.pkce',JSON.stringify({state,verifier,redirect:location.origin+'/',created:Date.now()})),{state,verifier});
  await page.goto('http://127.0.0.1:3000/?code=synthetic&state='+state);
  await page.getByRole('button',{name:'Sign out'}).waitFor();
  assert.equal(await page.getByRole('link',{name:'Officer workspace'}).count(),0);
  await page.getByRole('link',{name:'Citizen portal'}).click();
  await page.getByRole('button',{name:'Load categories'}).click();
  await page.getByRole('option',{name:'TEST · Synthetic category'}).waitFor({state:'attached'});
  await page.getByRole('button',{name:'Refresh notifications'}).click();
  await page.getByRole('button',{name:'Sign in with identity provider'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  console.log('Browser anonymous, callback, citizen role isolation and 401 session clearing checks passed');
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
