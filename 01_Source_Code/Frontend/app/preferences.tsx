'use client';
import {useState,useEffect} from 'react';
import {tr} from '../lib/i18n';
import {PwaControls} from './pwa-provider';
export default function Preferences({lang}:{lang:string}){
 const [dark,D]=useState(false),[large,L]=useState(false);
 useEffect(()=>{try{D(localStorage.getItem('jansahayak.theme')==='dark');L(localStorage.getItem('jansahayak.text-size')==='large')}catch{}},[]);
 useEffect(()=>{document.documentElement.dataset.serviceTheme=dark?'dark':'light';document.documentElement.dataset.serviceText=large?'large':'normal';},[dark,large]);
 function change(key:string,value:string){try{localStorage.setItem(key,value)}catch{}}
 return <div className="experience-preferences"><button type="button" className="civic-outline" aria-pressed={dark} onClick={()=>{D(!dark);change('jansahayak.theme',dark?'light':'dark')}}><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d={dark?'M12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6 7 7m10 10 1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z':'M20 15a8 8 0 0 1-11-11 9 9 0 1 0 11 11Z'}/></svg>{tr(lang,dark?'Light theme':'Dark theme')}</button><button type="button" className="civic-outline" aria-pressed={large} onClick={()=>{L(!large);change('jansahayak.text-size',large?'normal':'large')}}><span aria-hidden="true">Aa</span>{tr(lang,'Large text')}</button><PwaControls lang={lang}/></div>
}
