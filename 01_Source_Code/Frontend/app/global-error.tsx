'use client';
import {useEffect,useState} from 'react';
import {tr} from '../lib/i18n';

export default function GlobalError({reset}:{error:Error&{digest?:string};reset:()=>void}){
 const [lang,L]=useState('en');
 useEffect(()=>{try{const value=localStorage.getItem('jansahayak.language');if(value&&['en','hi','mr','gu','te'].includes(value))L(value)}catch{}},[]);
 return <html lang={lang}><body style={{margin:0,fontFamily:'system-ui,sans-serif',background:'#f6f8fa',color:'#17212b'}}>
 <main style={{minHeight:'100vh',display:'grid',placeItems:'center',padding:24,boxSizing:'border-box'}}>
 <section role="alert" style={{maxWidth:460,width:'100%',background:'#fff',padding:24,borderRadius:12,boxSizing:'border-box'}}>
 <h1>{tr(lang,'Something went wrong')}</h1><p>{tr(lang,'Service temporarily unavailable. Try again later.')}</p>
 <button type="button" onClick={reset} style={{font:'inherit',padding:'10px 16px',cursor:'pointer',marginRight:12}}>{tr(lang,'Try again')}</button>
 <a href="/">{tr(lang,'Home')}</a>
 </section></main></body></html>
}
