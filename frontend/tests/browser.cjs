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
  console.log('Browser anonymous isolation and invalid callback checks passed');
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
