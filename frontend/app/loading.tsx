'use client';
import {useEffect,useState} from 'react';
import {Feedback} from './feedback';
export default function Loading(){const [lang,L]=useState('en');useEffect(()=>{L(localStorage.getItem('jansahayak.language')||'en')},[]);return <main className="civic-route-state"><Feedback busy lang={lang} label="Loading page…"/><div className="civic-skeleton" aria-hidden="true"><span/><span/><span/></div></main>}
