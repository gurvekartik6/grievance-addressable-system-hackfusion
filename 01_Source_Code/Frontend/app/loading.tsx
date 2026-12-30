'use client';
import {useEffect,useState} from 'react';
import {Feedback} from './feedback';
export default function Loading(){const [lang,L]=useState('en');useEffect(()=>{try{const saved=localStorage.getItem('jansahayak.language');if(saved&&['en','hi','mr','gu','te'].includes(saved))L(saved)}catch{}},[]);return <main className="civic-route-state"><Feedback busy lang={lang} label="Loading page…"/><div className="civic-skeleton" aria-hidden="true"><span/><span/><span/></div></main>}
