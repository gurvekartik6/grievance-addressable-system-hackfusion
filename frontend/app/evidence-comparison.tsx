'use client';
import {useRef,useState,useEffect,type Dispatch,type SetStateAction} from 'react';
import {differenceMask} from '../lib/photo-difference';
import {tr} from '../lib/i18n';
import {request,errorMessage} from '../lib/api';
export type PhotoInput={before_photo?:string;after_photo?:string};
export type Observation={order_id:string;observation:string;before_observation?:string;after_observation?:string;photo_pair?:{before_id:string;after_id:string}};
export async function compress(file:File):Promise<string>{
 if(!['image/jpeg','image/png'].includes(file.type)||file.size>8*1024*1024)throw new Error('Invalid image');
 const image=await createImageBitmap(file);
 try{
  if(image.width*image.height>20000000)throw new Error('Image too large');
  const canvas=document.createElement('canvas');
  const context=canvas.getContext('2d');if(!context)throw new Error('Image unavailable');
  // Keep room for server-side JPEG sanitization. Redraw from the original each time.
  for(const edge of [1000,850,700,540,400,320]){
   const scale=Math.min(1,edge/Math.max(image.width,image.height));
   canvas.width=Math.max(1,Math.round(image.width*scale));canvas.height=Math.max(1,Math.round(image.height*scale));
   context.fillStyle='#fff';context.fillRect(0,0,canvas.width,canvas.height);context.drawImage(image,0,0,canvas.width,canvas.height);
   const url=canvas.toDataURL('image/jpeg',.68);
   const value=url.split(',')[1];
   if(url.startsWith('data:image/jpeg;base64,')&&value&&value.length<=170000)return value;
  }
  throw new Error('Image too large');
 }finally{image.close()}
}
export function PhotoPairInput({lang,value,onChange,onBusy}:{lang:string;value:PhotoInput;onChange:Dispatch<SetStateAction<PhotoInput>>;onBusy:(busy:boolean)=>void}){
 const [error,E]=useState(''),[busy,B]=useState(false);const mounted=useRef(true);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;onBusy(false)}},[onBusy]);
 async function choose(key:keyof PhotoInput,file:File|undefined){
  if(busy||!file)return;E('');B(true);onBusy(true);onChange(old=>({...old,[key]:undefined}));
  try{const image=await compress(file);if(mounted.current)onChange(old=>({...old,[key]:image}))}
  catch{if(mounted.current)E('Choose a smaller JPEG or PNG image.')}
  finally{if(mounted.current){B(false);onBusy(false)}}
 }
 return <section><p>{tr(lang,'Optional photos: include only the reported public-service issue, not faces or personal information.')}</p><div className="evidence-pair">{(['before_photo','after_photo'] as const).map(key=><div key={key}><label>{tr(lang,key==='before_photo'?'Before photo':'After photo')}<input type="file" accept="image/jpeg,image/png" disabled={busy} onChange={e=>{const file=e.target.files?.[0];e.target.value='';void choose(key,file)}}/></label><label>{tr(lang,'Use camera')}<input type="file" accept="image/jpeg,image/png" capture="environment" disabled={busy} onChange={e=>{const file=e.target.files?.[0];e.target.value='';void choose(key,file)}}/></label>{value[key]&&<><img alt={tr(lang,key==='before_photo'?'Before photo':'After photo')} src={'data:image/jpeg;base64,'+value[key]}/><button type="button" disabled={busy} onClick={()=>onChange(old=>({...old,[key]:undefined}))}>{tr(lang,'Remove evidence')}</button></>}</div>)}</div>{busy&&<p role="status">{tr(lang,'Loading…')}</p>}{error&&<p role="alert">{tr(lang,error)}</p>}</section>
}
export function ObservationText({item,lang}:{item:Pick<Observation,'observation'|'before_observation'|'after_observation'>;lang:string}){
 return <><p>{item.observation}</p>{item.before_observation&&<p>{tr(lang,'Before observation (optional)')}: {item.before_observation}</p>}{item.after_observation&&<p>{tr(lang,'After observation (optional)')}: {item.after_observation}</p>}</>
}
function VisualChange({photos,lang}:{photos:{image_base64:string}[];lang:string}){
 const ref=useRef<HTMLCanvasElement>(null);
 const [ratio,R]=useState<number|null>(null),[failed,F]=useState(false);
 const t=(key:string)=>tr(lang,key);
 useEffect(()=>{
  let active=true;R(null);F(false);
  async function draw(){
   const images=await Promise.all(photos.map(async p=>{
    const img=new Image();img.src='data:image/jpeg;base64,'+p.image_base64;await img.decode();return img
   }));
   if(!active||!ref.current)return;
   const canvas=ref.current,ctx=canvas.getContext('2d');
   if(!ctx)throw Error();
   const w=canvas.width=160,h=canvas.height=Math.max(1,Math.min(240,Math.round(w*images[1].height/images[1].width)));
   const [before,after]=images.map(img=>{ctx.drawImage(img,0,0,w,h);return ctx.getImageData(0,0,w,h)});
   const mask=differenceMask(before.data,after.data);
   let changed=0;
   mask.forEach((flag,i)=>{
    if(!flag)return;
    changed++;
    const offset=i*4;
    after.data[offset]=255;after.data[offset+1]*=.5;after.data[offset+2]*=.2
   });
   ctx.putImageData(after,0,0);R(changed/mask.length)
  }
  draw().catch(()=>{if(active)F(true)});
  return()=>{active=false}
 },[photos]);
 return <figure><figcaption>{t('Visual differences')} · {failed?t('Image unavailable'):ratio===null?t('Loading…'):new Intl.NumberFormat(lang,{style:'percent',maximumFractionDigits:1}).format(ratio)}</figcaption>
 <canvas ref={ref} hidden={ratio===null} aria-label={t('Visual differences')} style={{maxWidth:'100%',width:320}}/>
 <p>{t('Orange marks visible changes. Lighting and camera angle can affect results. Verify the work manually.')}</p></figure>
}
export function RecordedObservation({item,lang,token,gid}:{item:Observation;lang:string;token:string;gid:string}){
 const [photos,P]=useState<{image_base64:string;recorded_at?:string}[]>([]),[busy,B]=useState(false),[error,E]=useState('');const generation=useRef(0);
 useEffect(()=>{generation.current++;P([]);E('');B(false);return()=>{generation.current++}},[gid,item.photo_pair?.before_id,item.photo_pair?.after_id,token]);
 async function load(){if(!item.photo_pair||busy)return;const n=++generation.current;B(true);E('');try{const ids=[item.photo_pair.before_id,item.photo_pair.after_id];const values=await Promise.all(ids.map(id=>request<{image_base64:string;recorded_at?:string}>(token,'/officer/grievances/'+encodeURIComponent(gid)+'/resolution/photo/'+encodeURIComponent(id))));if(n===generation.current)P(values)}catch(e){if(n===generation.current)E(errorMessage(e))}finally{if(n===generation.current)B(false)}}
 return <><ObservationText item={item} lang={lang}/>{item.photo_pair&&<section><p>{tr(lang,'Officer-reported photos; not independently verified.')}</p><button type="button" disabled={busy} onClick={()=>void load()}>{tr(lang,'Load comparison photos')}</button>{error&&<p role="alert">{tr(lang,error)}</p>}{photos.length===2&&<div className="evidence-pair">{photos.map((photo,i)=><figure key={i}><img alt={tr(lang,i===0?'Before photo':'After photo')} src={'data:image/jpeg;base64,'+photo.image_base64}/><figcaption>{tr(lang,i===0?'Before photo':'After photo')}{photo.recorded_at&&<small> · {tr(lang,'Recorded at')} <time dateTime={photo.recorded_at}>{new Date(photo.recorded_at).toLocaleString(lang)}</time></small>}</figcaption></figure>)}<VisualChange photos={photos} lang={lang}/></div>}</section>}</>
}
