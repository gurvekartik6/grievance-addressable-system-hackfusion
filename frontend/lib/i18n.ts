/** Stable localization API; language catalogs are maintained independently. */
import {catalog} from './locales/hindi-marathi.ts';
import {regionalCatalog} from './locales/gujarati-telugu.ts';
const normalizedCatalog=Object.fromEntries(Object.entries(catalog).map(([key,value])=>[key.toLowerCase(),value]));
export function tr(lang:string,key:string):string{if(lang==='gu'||lang==='te')return regionalCatalog[key.toLowerCase()]?.[lang==='gu'?0:1]??key;if(lang!=='hi'&&lang!=='mr')return key;return (catalog[key]||normalizedCatalog[key.toLowerCase()])?.[lang==='hi'?0:1]??key}

export function hasTranslation(lang:string,key:string):boolean{if(lang==='en')return true;if(lang==='gu'||lang==='te')return Boolean(regionalCatalog[key.toLowerCase()]?.[lang==='gu'?0:1]);return Boolean((catalog[key]||normalizedCatalog[key.toLowerCase()])?.[lang==='hi'?0:1])}
