import {challenge,randomValue,trustedEndpoint,validateCallback} from './pkce';
const client=process.env.NEXT_PUBLIC_OIDC_CLIENT_ID;
const authorization=process.env.NEXT_PUBLIC_OIDC_AUTHORIZATION_URL;
const endpoint=process.env.NEXT_PUBLIC_OIDC_TOKEN_URL;
const issuer=process.env.NEXT_PUBLIC_OIDC_ISSUER;
const audience=process.env.NEXT_PUBLIC_OIDC_AUDIENCE;
const storage='jansahayak.pkce';
export const loginEnabled=!!(client&&authorization&&endpoint&&issuer&&audience);
export type Portal='citizen'|'officer'|'department'|'admin';
export async function beginLogin(portal:Portal='citizen',signup=false,renewal=false){
 if(!loginEnabled)throw new Error('Login not configured');
 const url=trustedEndpoint(authorization!), verifier=randomValue(), state=randomValue();
 const redirect=location.origin+'/';
 trustedEndpoint(endpoint!);trustedEndpoint(issuer!);
 sessionStorage.setItem(storage,JSON.stringify({verifier,state,redirect,portal,created:Date.now()}));
 url.search=new URLSearchParams({client_id:client!,audience:audience!,response_type:'code',prompt:renewal?'none':'login',scope:Array.from(new Set([...(process.env.NEXT_PUBLIC_OIDC_SCOPE||'').split(/\s+/).filter(Boolean),'openid','email'])).join(' '),redirect_uri:redirect,state,code_challenge:await challenge(verifier),code_challenge_method:'S256'}).toString();
 if(signup)url.searchParams.set('screen_hint','signup');
 location.assign(url.toString());
}
export async function finishLogin():Promise<{token:string;portal:Portal}|null>{
 const query=new URLSearchParams(location.search);
 if(!query.has('code')&&!query.has('error')&&!query.has('state'))return null;
 // Remove the authorization code from the address bar even if browser storage is blocked.
 history.replaceState(null,'',location.pathname);
 const raw=sessionStorage.getItem(storage);sessionStorage.removeItem(storage);
 if(!raw||!loginEnabled||query.has('error'))throw new Error('Login failed');
 const saved=JSON.parse(raw);
 validateCallback(query,saved,location.origin+'/',issuer);
 const response=await fetch(trustedEndpoint(endpoint!),{method:'POST',body:new URLSearchParams({grant_type:'authorization_code',client_id:client!,code:query.get('code')!,redirect_uri:saved.redirect,code_verifier:saved.verifier}),credentials:'omit',redirect:'error',cache:'no-store',signal:AbortSignal.timeout(15000)});
 if(!response.ok)throw new Error('Login failed');const data=await response.json();
 if(typeof data.access_token!=='string'||String(data.token_type).toLowerCase()!=='bearer')throw new Error('Invalid token response');return {token:data.access_token,portal:['citizen','officer','department','admin'].includes(saved.portal)?saved.portal:'citizen'};
}

export function providerLogout(){
 try{sessionStorage.removeItem(storage)}catch{}
 if(!loginEnabled)return;
 try{
  const url=trustedEndpoint(new URL('/v2/logout',issuer!).toString());
  url.search=new URLSearchParams({client_id:client!,returnTo:location.origin+'/'}).toString();
  location.assign(url.toString());
 }catch{location.assign('/')}
}
