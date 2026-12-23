import {m46Catalog} from './locales/m46.ts';
import {m45Catalog} from './locales/m45.ts';
import {insightsCatalog} from './locales/insights.ts';
/** Stable localization API; language catalogs are maintained independently. */
import {staffCatalog} from './locales/staff.ts';
import {catalog} from './locales/hindi-marathi.ts';
import {regionalCatalog} from './locales/gujarati-telugu.ts';
import {devopsCatalog} from './locales/devops.ts';
import {pwaCatalog} from './locales/pwa.ts';
import {civicAccessCatalog} from './locales/civic-access.ts';
import {communityCatalog} from './locales/community.ts';
const devopsNormalized=Object.fromEntries(Object.entries({...devopsCatalog,...pwaCatalog,...civicAccessCatalog,...communityCatalog,...staffCatalog,...insightsCatalog,...m45Catalog,...m46Catalog}).map(([k,v])=>[k.toLowerCase(),v]));
const normalizedCatalog=Object.fromEntries(Object.entries(catalog).map(([key,value])=>[key.toLowerCase(),value]));
export function tr(lang:string,key:string):string{const i=['hi','mr','gu','te'].indexOf(lang);if(i>=0&&devopsNormalized[key.toLowerCase()])return devopsNormalized[key.toLowerCase()][i];if(lang==='gu'||lang==='te')return regionalCatalog[key.toLowerCase()]?.[lang==='gu'?0:1]??key;if(lang!=='hi'&&lang!=='mr')return key;return (catalog[key]||normalizedCatalog[key.toLowerCase()])?.[lang==='hi'?0:1]??key}

export function hasTranslation(lang:string,key:string):boolean{const i=['hi','mr','gu','te'].indexOf(lang);if(i>=0&&devopsNormalized[key.toLowerCase()]?.[i])return true;if(lang==='en')return true;if(lang==='gu'||lang==='te')return Boolean(regionalCatalog[key.toLowerCase()]?.[lang==='gu'?0:1]);return Boolean((catalog[key]||normalizedCatalog[key.toLowerCase()])?.[lang==='hi'?0:1])}
