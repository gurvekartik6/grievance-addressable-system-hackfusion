// Two-means clustering on downsampled RGB distances. The minimum contrast
// floor reduces JPEG noise. This measures visual change, never completion.
export function differenceMask(a:Uint8ClampedArray,b:Uint8ClampedArray){
 if(!a.length||a.length!==b.length||a.length%4)throw new Error('Invalid pixels');
 const distances=new Float32Array(a.length/4);
 let low=255,high=0;
 for(let i=0;i<a.length;i+=4){
  const d=Math.hypot(a[i]-b[i],a[i+1]-b[i+1],a[i+2]-b[i+2])/Math.sqrt(3);
  distances[i/4]=d;low=Math.min(low,d);high=Math.max(high,d)
 }
 for(let step=0;step<12;step++){
  let left=0,right=0,n=0;
  const split=(low+high)/2;
  for(const d of distances){if(d<=split){left+=d;n++}else right+=d}
  if(!n||n===distances.length)break;
  low=left/n;high=right/(distances.length-n)
 }
 const threshold=Math.max(32,(low+high)/2);
 return Uint8Array.from(distances,d=>Number(d>=threshold-0.0001))
}
