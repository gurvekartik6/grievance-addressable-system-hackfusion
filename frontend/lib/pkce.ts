export function base64url(bytes: Uint8Array): string {
 return btoa(String.fromCharCode(...bytes)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
}
export async function challenge(verifier:string):Promise<string>{return base64url(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier))));}
export function trustedEndpoint(value:string):URL{const u=new URL(value);if(u.protocol!=='https:'||u.username||u.password||u.hash)throw new Error('Invalid identity endpoint');return u;}
export function randomValue(){return base64url(crypto.getRandomValues(new Uint8Array(32)));}

export function validateCallback(query:URLSearchParams,saved: any,redirect:string,issuer:string|undefined,now=Date.now()):void {
 if(!saved||typeof saved.verifier!=='string'||! /^[A-Za-z0-9_-]{43}$/.test(saved.verifier)||typeof saved.state!=='string'||! /^[A-Za-z0-9_-]{43}$/.test(saved.state)||!Number.isFinite(saved.created)||saved.created>now||!query.get('code')?.trim()||query.getAll('code').length!==1||query.getAll('state').length!==1||query.get('state')!==saved.state||now-saved.created>600000||saved.redirect!==redirect||(query.has('iss')&&query.get('iss')!==issuer))throw new Error('Invalid login response');
}
