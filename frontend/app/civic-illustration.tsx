/** A decorative neighbourhood panorama, with no external requests in low-data mode. */
export default function CivicIllustration(){
 return <svg className="civic-illustration" viewBox="0 0 520 300" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">
  <rect width="520" height="300" rx="24" fill="#d6eee9"/>
  <circle cx="398" cy="79" r="49" fill="#ffce79"/>
  <path d="M0 161Q85 57 177 150Q222 111 296 143Q410 83 520 143V271H0Z" fill="#a1d4c1"/>
  <path d="M0 181Q80 131 181 181T361 170T520 157V243H0Z" fill="#6caf98"/>
  <path d="M48 66h96q-1-14-26-13C111 24 73 24 68 53Q48 51 48 66M281 43h60q-3-10-15-9c-6-17-25-16-31 0q-11 0-14 9" fill="#fff" opacity=".9"/>
  <path d="M0 224H520V276Q520 300 496 300H24Q0 300 0 276Z" fill="#87be87"/>
  <path d="M0 245Q126 216 280 250T520 239V276Q520 300 496 300H24Q0 300 0 276Z" fill="#439b9f"/>
  <path d="M25 267h62m18 10h30m264-5h65m-36 12h42" stroke="#a2d7ce" strokeWidth="3" strokeLinecap="round"/>
  <g fill="#f9ebc8"><path d="M31 162h90v59H31zM374 151h106v70H374z"/><path d="M134 137h215v86H134z" fill="#fff9e9"/></g>
  <path d="M15 166l60-41 61 41zM358 155l68-44 70 44z" fill="#ce7045"/>
  <path d="M47 178h19v20H47zm36 0h20v43H83zm305-9h24v52h-24zm41 0h15v20h-15zm24 0h15v20h-15z" fill="#286a60"/>
  <path d="M241 89V33" stroke="#184b4c" strokeWidth="3"/><path d="M243 35q21 7 40 0v22q-22 7-40 0z" fill="#167565"/>
  <path d="M119 138l122-59 122 59z" fill="#125651"/><path d="M147 131l94-43 94 43z" fill="#f7dfaa"/>
  <circle cx="241" cy="115" r="11" fill="#fff9ed" stroke="#246058" strokeWidth="3"/><path d="M241 108v7l6 2" stroke="#246058" strokeWidth="2" fill="none"/>
  <path d="M143 151h197v61H143z" fill="#b2d2c5"/>
  {[153,190,275,312].map(x=><g key={x}><path d={`M${x} 152h17v60h-17z`} fill="#fff9e9"/><path d={`M${x-3} 149h23v6h-23zm0 60h23v5h-23z`} fill="#dbae6c"/></g>)}
  <path d="M220 213v-32a21 21 0 0 1 42 0v32Z" fill="#1b655d"/><path d="M130 217h225m-234 7h242" stroke="#f9e6be" strokeWidth="7"/>
  <path d="M201 227h80l68 73H133Z" fill="#f3d59c"/><path d="M214 227h54l49 73H165z" fill="#fff3d6"/>
  {[26,121,366,491].map((x,i)=><g key={x} transform={`translate(${x} ${i%2?190:181})`}><path d="M0 0v48" stroke="#704a36" strokeWidth="6"/><ellipse rx="21" ry="33" fill={i%2?'#177967':'#285e51'}/><path d="M0 32V-9m0 21 11-10M0 20l-9-9" stroke="#95c898" strokeWidth="2.5" fill="none"/></g>)}
  <g transform="translate(326 233)"><circle cy="-36" r="8" fill="#8d5137"/><path d="M-5-12v19m11-19 4 19" stroke="#174944" strokeWidth="6" strokeLinecap="round"/><path d="M-11-8v-12a11 11 0 0 1 22 0v12Z" fill="#f2a438"/></g>
 </svg>
}
