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
import {caseHistoryCatalog} from './locales/case-history.ts';

type SupportedLanguage = 'en'|'hi'|'mr'|'gu'|'te';
type TranslationRow = readonly string[];

const normalizeKey = (key:string) => key.normalize('NFKC').trim().toLocaleLowerCase('en');
const normalizeLanguage = (language:string):SupportedLanguage => {
  const value = String(language||'en').trim().toLowerCase().replace('_','-').split('-')[0];
  if (value==='hindi') return 'hi';
  if (value==='marathi') return 'mr';
  if (value==='gujarati') return 'gu';
  if (value==='telugu') return 'te';
  return (['en','hi','mr','gu','te'].includes(value)?value:'en') as SupportedLanguage;
};

const allRegionalCatalogs:Record<string,TranslationRow> = {
  ...devopsCatalog,
  ...pwaCatalog,
  ...civicAccessCatalog,
  ...communityCatalog,
  ...caseHistoryCatalog,
  ...staffCatalog,
  ...insightsCatalog,
  ...m45Catalog,
  ...m46Catalog,
};
const regionalByKey = new Map<string,TranslationRow>(
  Object.entries(allRegionalCatalogs).map(([key,value])=>[normalizeKey(key),value])
);
const hindiMarathiByKey = new Map<string,TranslationRow>(
  Object.entries(catalog).map(([key,value])=>[normalizeKey(key),value])
);
const gujaratiTeluguByKey = new Map<string,TranslationRow>(
  Object.entries(regionalCatalog).map(([key,value])=>[normalizeKey(key),value])
);

export function tr(language:string,key:string):string {
  const lang=normalizeLanguage(language);
  if (lang==='en') return key;
  const normalized=normalizeKey(key);
  const index=({hi:0,mr:1,gu:2,te:3} as const)[lang];
  const rows=regionalByKey.get(normalized);
  const regional=rows?.[index];
  if (typeof regional==='string'&&regional.trim()) return regional;
  if (lang==='gu'||lang==='te') {
    const value=gujaratiTeluguByKey.get(normalized)?.[lang==='gu'?0:1];
    return typeof value==='string'&&value.trim()?value:key;
  }
  const value=hindiMarathiByKey.get(normalized)?.[lang==='hi'?0:1];
  return typeof value==='string'&&value.trim()?value:key;
}

export function hasTranslation(language:string,key:string):boolean {
  const lang=normalizeLanguage(language);
  if (lang==='en') return true;
  const normalized=normalizeKey(key);
  const index=({hi:0,mr:1,gu:2,te:3} as const)[lang];
  const regional=regionalByKey.get(normalized)?.[index];
  if (typeof regional==='string'&&regional.trim()) return true;
  if (lang==='gu'||lang==='te') {
    const value=gujaratiTeluguByKey.get(normalized)?.[lang==='gu'?0:1];
    return typeof value==='string'&&!!value.trim();
  }
  const value=hindiMarathiByKey.get(normalized)?.[lang==='hi'?0:1];
  return typeof value==='string'&&!!value.trim();
}
