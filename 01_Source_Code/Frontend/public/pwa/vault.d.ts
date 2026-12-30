export function vault(key:string,action?:'get'|'add',value?:string):Promise<string|undefined>;
export function seal(name:'draft'|'status',pass:string,body?:unknown):Promise<{id:string;text:string;place:string;landmark?:string;photo?:string}>;
