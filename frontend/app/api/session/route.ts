import {NextRequest,NextResponse} from 'next/server';

export const dynamic='force-dynamic';
export const runtime='nodejs';
const cookie='jansahayak_session';
const maxAge=8*60*60;
const headers={'Cache-Control':'no-store, private','Pragma':'no-cache','X-Content-Type-Options':'nosniff','Vary':'Cookie'};
const reply=(body:unknown,status=200)=>NextResponse.json(body,{status,headers});
function allowed(req:NextRequest){
 // Browser-controlled same-origin check plus a non-simple header: no cross-site
 // form writes or cross-origin reads. No CORS is enabled for this endpoint.
 const origin=req.headers.get('origin');
 const site=req.headers.get('sec-fetch-site');
 return req.headers.get('x-jansahayak-session')==='1'
   &&(!site||site==='same-origin')
   &&(!origin||origin===req.nextUrl.origin||(site==='same-origin'&&origin===`${req.nextUrl.protocol}//${req.headers.get('host')}`));
}
function remaining(token:unknown):number{
 if(typeof token!=='string'||token.length>3500||!/^[-_A-Za-z0-9]+\.[-_A-Za-z0-9]+\.[-_A-Za-z0-9]+$/.test(token))return 0;
 try{
   const exp=JSON.parse(Buffer.from(token.split('.')[1],'base64url').toString('utf8')).exp;
   if(typeof exp!=='number'||!Number.isFinite(exp))return 0;
   return Math.max(0,Math.min(maxAge,Math.floor(exp-Date.now()/1000)));
 }catch{return 0}
}
function attributes(req:NextRequest,age:number){
 const local=['localhost','127.0.0.1','[::1]'].includes(req.nextUrl.hostname);
 return {httpOnly:true,secure:!local||req.nextUrl.protocol==='https:',sameSite:'strict' as const,path:'/',maxAge:age};
}
export async function GET(req:NextRequest){
 if(!allowed(req))return reply({error:'Forbidden'},403);
 const token=req.cookies.get(cookie)?.value;
 // GET never mutates a cookie: a delayed read must not erase a newer sign-in.
 if(!remaining(token))return reply({token:null});
 // The existing client API uses a memory-only bearer token. Its signature,
 // issuer, expiry and permissions are revalidated by FastAPI before use.
 return reply({token});
}
export async function POST(req:NextRequest){
 if(!allowed(req)||!req.headers.get('content-type')?.startsWith('application/json'))return reply({error:'Forbidden'},403);
 if(Number(req.headers.get('content-length')||0)>4096)return reply({error:'Invalid session'},400);
 let token:unknown;
 try{
  const reader=req.body?.getReader();if(!reader)return reply({error:'Invalid session'},400);
  const decoder=new TextDecoder('utf-8',{fatal:true});let raw='',size=0;
  try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>4096){await reader.cancel();return reply({error:'Invalid session'},400)}raw+=decoder.decode(value,{stream:true})}raw+=decoder.decode()}finally{reader.releaseLock()}
  token=JSON.parse(raw).token;
 }catch{return reply({error:'Invalid session'},400)}
 const age=remaining(token);
 if(!age||typeof token!=='string')return reply({error:'Invalid session'},400);
 const res=reply({saved:true});res.cookies.set(cookie,token,attributes(req,age));return res;
}
export async function DELETE(req:NextRequest){
 if(!allowed(req))return reply({error:'Forbidden'},403);
 const res=reply({cleared:true});res.cookies.set(cookie,'',attributes(req,0));return res;
}
