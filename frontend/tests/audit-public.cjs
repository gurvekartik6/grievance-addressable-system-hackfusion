const {chromium}=require('playwright'),fs=require('fs');
(async()=>{
const b=await chromium.launch({headless:true});
try{
let rows=[];
for(const path of ['/','/about','/features','/how-it-works','/faq','/privacy','/contact','/track','/workspaces','/citizen','/admin','/department','/officer','/pwa/guide.html','/missing-page']){
 const p=await b.newPage({serviceWorkers:'block'}),errors=[],sizes=[];
 p.on('pageerror',e=>errors.push(e.message.slice(0,100)));
 p.on('console',e=>{if(e.type()==='error') errors.push(e.text().slice(0,120))});
 const r=await p.goto('http://127.0.0.1:3000'+path,{waitUntil:'networkidle'});
 const nav=await p.evaluate(()=>performance.getEntriesByType('navigation')[0].loadEventEnd);
 await p.addScriptTag({path:require.resolve('axe-core/axe.min.js')});
 for(const [width,height] of [[320,568],[375,667],[430,932],[768,1024],[1024,1366],[1280,720],[1366,768],[1440,900],[1920,1080]]){
  await p.setViewportSize({width,height});await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  const overflow=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
  const violations=width===320||width===1280?await p.evaluate(async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v=>[v.id,v.nodes.length,v.nodes.slice(0,3).map(n=>n.target.join(' ')),v.nodes[0].failureSummary.slice(0,190)])):[];
  sizes.push({width,height,overflow,violations});
 }
 rows.push({path,status:r.status(),nav,errors:[...new Set(errors)],sizes,title:await p.title()});fs.writeFileSync(process.argv[2],JSON.stringify(rows,null,2));console.log(path,r.status(),sizes.filter(x=>x.overflow>1).length,sizes[0].violations.map(v=>v[0]),errors.length);await p.close();
}
if(rows.some(r=>r.status!==(r.path==='/missing-page'?404:200)||r.sizes.some(s=>s.overflow>1||s.violations.length)||(r.errors.length&&r.path!=='/missing-page')))process.exitCode=1;
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
