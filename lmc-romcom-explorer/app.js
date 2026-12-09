import {Sky,kind,cssColors} from './sky.js';
import { archiveOrigin } from './config.js';
function archiveUrl(path) {
 if (!archiveOrigin && location.hostname.endsWith('.github.io')) throw Error('Live archive access requires the Worker URL in config.js.');
 return new URL(path, archiveOrigin || location.origin);
}
function readerWorker() {
 const url = new URL('./reader.js', import.meta.url);
 url.searchParams.set('archive', archiveUrl('/').origin);
 return new Worker(url);
}
const $=id=>document.getElementById(id),get=async path=>{const r=await fetch(path);if(!r.ok)throw Error('Request failed ('+r.status+').');return r.json()};
const classNames=['Eclipsing binary','RR Lyrae','Classical Cepheid','Sky position'];
const favorites=['OGLE-LMC-ECL-13595','OGLE-LMC-RRLYR-12580','OGLE-LMC-ECL-13266'];
let catalog=[],allReady=false,allPromise,tiles=[],matches=[],page=0,target=null,field=null,si=0,fold=true,worker=null,epoch=0,searchSeq=0,activeFrames=[],blink=0,pixTask=0,pixWorkers=[],peer=-1,points=[];
const cache=new Map(),sky=new Sky($('gpu'),$('sky'),r=>choose(r,{center:false}));sky.onview=(ra,dec,f)=>$('readout').textContent='RA '+ra.toFixed(3)+'°  Dec '+dec.toFixed(3)+'°  ·  '+(f<1?(f*60).toFixed(1)+'′':f.toFixed(2)+'°')+' wide';
const text=(id,s)=>$(id).textContent=s,med=v=>{const a=v.filter(Number.isFinite).sort((x,y)=>x-y);return a.length?(a[(a.length-1)>>1]+a[a.length>>1])/2:NaN},pct=x=>Number.isFinite(x)?(x*100).toFixed(1)+'%':'—';
function option(select,label,value){select.add(new Option(label,value))}
function coverage(r){return ['Outside Roman tiles','1006','1018','1006 + 1018'][r[5]]||'Check position'}
function norm(s){return s.toUpperCase().trim().replace(/[\s_]+/g,'-')}
function matchList(reset=true){if(reset)page=0;const q=norm($('query').value),k=+$('class').value,c=$('coverage').value;
 matches=catalog.filter(r=>(!q?r[5]||c==='all':norm(r[0]).includes(q))&&(q||k<0||kind(r[0])===k)&&(q||c==='all'||(c==='both'?r[5]===3:r[5]>0)));
 page=Math.min(page,Math.max(0,Math.ceil(matches.length/5)-1));const list=$('results');list.replaceChildren();
 for(const row of matches.slice(page*5,page*5+5)){const b=document.createElement('button');b.className='result'+(target?.[0]===row[0]?' sel':'');const label=document.createElement('span');label.textContent=row[0];const tag=document.createElement('i');tag.textContent=row[5]?coverage(row):classNames[kind(row[0])];b.append(label,tag);b.onclick=()=>choose(row,{center:true});list.append(b)}
 text('searchInfo',q?'Matching names across indexed classes and regions':'Browse by class and Roman tile coverage');text('pageText',matches.length?(page*5+1)+'–'+Math.min(matches.length,page*5+5)+' of '+matches.length.toLocaleString():'No indexed matches');$('prev').disabled=!page;$('next').disabled=(page+1)*5>=matches.length;
}
function syncSky(){const k=+$('class').value,c=$('coverage').value;sky.filters=[0,1,2,3].map(v=>k===-1||v===k);sky.setRows(c==='all'?catalog:catalog.filter(r=>c==='any'?r[5]>0:r[5]===3))}
async function loadAll(){if(allReady)return;if(!allPromise)allPromise=get('./catalog.json').then(rows=>{catalog=catalog.concat(rows);allReady=true;text('catalogCount',catalog.length.toLocaleString()+' indexed');syncSky();matchList()}).catch(e=>{allPromise=null;throw e});return allPromise}
$('query').oninput=()=>{searchSeq++;matchList();if($('query').value.trim())loadAll().catch(()=>text('searchInfo','Full index unavailable. Try Find to retry.'))};
$('class').onchange=()=>{syncSky();matchList()};$('coverage').onchange=async()=>{if($('coverage').value==='all')try{await loadAll()}catch{ text('searchInfo','Full index unavailable. Retry with Find.');return }syncSky();matchList()};
$('prev').onclick=()=>{page--;matchList(false)};$('next').onclick=()=>{page++;matchList(false)};
function custom(name,ra,dec){if(!Number.isFinite(ra)||!Number.isFinite(dec)||ra<0||ra>=360||Math.abs(dec)>90)throw Error('Enter decimal RA from 0 to <360 and Dec from −90 to +90.');const mask=tiles.reduce((m,t)=>ra>=t[3]-.001&&ra<=t[4]+.001&&dec>=t[5]-.001&&dec<=t[6]+.001?m|(t[0]===1006?1:2):m,0);return [name,ra,dec,null,null,mask]}
async function findInput(){const raw=$('query').value.trim(),seq=++searchSeq;if(!raw)return;const co=raw.match(/^(?:(OGLE[-\w.+ ]+?)\s*@\s*)?([+\-\d.]+)[,\s]+([+\-\d.]+)$/i);
 try{if(co){await choose(custom(co[1]||'Coordinates',+co[2],+co[3]),{center:true});return}
 await loadAll();if(seq!==searchSeq)return;const id=norm(raw);let row=catalog.find(r=>r[0]===id);if(!row&&matches.length===1)row=matches[0];
 if(row){await choose(row,{center:true});return}if(!/^OGLE-[A-Z0-9.+-]{4,70}$/.test(id)){text('searchInfo','Choose a result, enter a complete OGLE ID, or enter RA, Dec.');return}
 text('searchInfo','Resolving '+id+'…');const r=await fetch(archiveUrl('/lookup?id='+encodeURIComponent(id)));if(!r.ok)throw Error('Name resolver unavailable. Enter the target as ID @ RA, Dec.');const found=await r.json();if(seq!==searchSeq)return;if(!Number.isFinite(found.ra)||!Number.isFinite(found.dec))throw Error('No position returned. Enter the target as ID @ RA, Dec.');await choose(custom(id,found.ra,found.dec),{center:true})
 }catch(e){if(seq===searchSeq)text('searchInfo',e.message)}}
$('search').onsubmit=e=>{e.preventDefault();findInput()};
$('region').onchange=async()=>{const v=$('region').value;if(v!=='roman'){$('coverage').value='all';try{await loadAll()}catch{ text('searchInfo','Full catalog unavailable. Retry with Find.') }syncSky();matchList()}const pos={roman:[80.4,-69.56,1.65],lmc:[80.8,-69.3,12],smc:[13,-72.8,7],both:[47,-72.8,33]};sky.center(...pos[v])};
$('home').onclick=()=>{sky.center(80.4,-69.56,1.65);$('region').value='roman'};$('zoomIn').onclick=()=>sky.center(sky.ra,sky.dec,sky.fov/1.7);$('zoomOut').onclick=()=>sky.center(sky.ra,sky.dec,sky.fov*1.7);$('foot').onchange=()=>{sky.foot=$('foot').checked;sky.draw()};$('back').onchange=()=>{sky.photo=$('back').checked;sky.draw()};
$('center').onclick=()=>target&&sky.center(target[1],target[2],.075);
function urlFor(r){const u=new URL(location.href);u.search='';u.hash='';u.searchParams.set('target',r[0]);u.searchParams.set('ra',r[1]);u.searchParams.set('dec',r[2]);return u}
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(urlFor(target).href);text('copy','Copied');setTimeout(()=>text('copy','Copy target link'),1000)}catch{prompt('Target link',urlFor(target).href)}};
function stopPixels(){pixTask++;pixWorkers.forEach(w=>w.terminate());pixWorkers=[];clearInterval(blink);blink=0;activeFrames=[];$('pixelPanel').hidden=true;$('pixTools').hidden=true}
function resetField(){worker?.terminate();worker=null;stopPixels();field=null;si=0;points=[];$('inspection').hidden=true}
function DB(){return new Promise((resolve,reject)=>{let r=indexedDB.open('roman-atlas-v1-fields',1);r.onupgradeneeded=()=>r.result.createObjectStore('fields');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)})}
async function stored(key,val){try{const db=await DB();return await new Promise((resolve,reject)=>{const tx=db.transaction('fields',val?'readwrite':'readonly'),os=tx.objectStore('fields');const req=val?os.put(val,key):os.get(key);tx.oncomplete=()=>{db.close();resolve(req.result)};tx.onerror=()=>{db.close();reject(tx.error)}})}catch{return null}}
const keyOf=t=>[t[0],t[1],t[2]].join('|');
async function choose(r,{center=false,link=true}={}){
 const run=++epoch;searchSeq++;resetField();resetOptical(r);target=r;sky.selected=r;if(center)sky.center(r[1],r[2],.075);else sky.draw();if(link)history.replaceState(null,'',urlFor(r));matchList(false);
 text('type',classNames[kind(r[0])].toUpperCase());text('name',r[0]);text('coords',r[1].toFixed(6)+'°, '+r[2].toFixed(6)+'° · '+(r[5]?'Indexed Roman tiles '+coverage(r):'Outside the two Roman tile footprints'));
 if(!r[5]){text('status','This position is outside the indexed areas of programs 1006 and 1018. The star remains selectable on the sky atlas.');return}
 text('status','Loading the Roman neighborhood…');
 const key=keyOf(r);let data=cache.get(key)||await stored(key);if(run!==epoch)return;
 try{if(!data&&favorites.includes(r[0])&&catalog.find(a=>a[0]===r[0]&&a[1]===r[1]&&a[2]===r[2]))data=await get('./'+r[0]+'.json');
 if(!data){data=await new Promise((resolve,reject)=>{worker=readerWorker();worker.onmessage=({data:m})=>{if(run!==epoch)return;if(m.progress)text('status',m.progress);else if(m.error)reject(Error(m.error));else resolve(m.field)};worker.onerror=e=>reject(Error(e.message||'Catalog reader failed to start.'));worker.postMessage({target:r})});if(run===epoch)stored(key,data)}
 if(run!==epoch)return;worker?.terminate();worker=null;if(cache.size>=12)cache.delete(cache.keys().next().value);cache.set(key,data);field=data;
 if(!field.stars.length){text('status','The indexed tiles returned no matched, quality-filtered reference sources in this cone.');return}
 $('component').replaceChildren();field.stars.forEach((s,i)=>option($('component'),s.id+' · '+Math.hypot(s.e,s.n).toFixed(2)+'″',i));
 $('inspection').hidden=false;text('status',field.stars.length+' Roman reference sources within 3″. Select a component to inspect its own measurements.');selectSource(0);
 }catch(e){if(run!==epoch)return;worker?.terminate();worker=null;text('status','Roman data could not be loaded. '+e.message);const b=document.createElement('button');b.textContent='Retry this star';b.onclick=()=>choose(r);$('status').append(b)}
}
function selectSource(i){stopPixels();si=i;$('component').value=i;const s=field.stars[i];$('reduction').replaceChildren();field.reductions.forEach(([p,c],k)=>{if(s.rows.some(r=>r[0]===k))option($('reduction'),p+' · romancal '+c,k)});setBands()}
function setBands(){stopPixels();const ri=+$('reduction').value,bands=[...new Set(field.stars[si].rows.filter(r=>r[0]===ri).map(r=>r[1]))].sort();$('band').replaceChildren();bands.forEach(b=>option($('band'),b,b));if(bands.includes('F146'))$('band').value='F146';render()}
$('component').onchange=()=>selectSource(+$('component').value);$('reduction').onchange=setBands;$('band').onchange=()=>{stopPixels();render()};$('est').onchange=render;$('compare').onchange=render;$('aper').oninput=render;$('fold').onclick=()=>{fold=true;render()};$('time').onclick=()=>{fold=false;render()};
function selectedRows(s){return s.rows.filter(r=>r[0]===+$('reduction').value&&r[1]===$('band').value)}
function prepare(id){const c=$(id),box=c.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);c.width=Math.max(1,Math.round(box.width*d));c.height=Math.max(1,Math.round(box.height*d));const ctx=c.getContext('2d');ctx.scale(d,d);return [ctx,box.width,box.height]}
function drawNear(){const [c,w,h]=prepare('neigh'),k=(Math.min(w,h)-26)/6,px=e=>w/2-k*e,py=n=>h/2-k*n;c.fillStyle='#0b171e';c.fillRect(0,0,w,h);c.strokeStyle='#334950';c.lineWidth=1;c.beginPath();c.moveTo(w/2,8);c.lineTo(w/2,h-8);c.moveTo(12,h/2);c.lineTo(w-12,h/2);c.stroke();c.strokeStyle='#f1be7d';c.setLineDash([4,4]);c.beginPath();c.arc(w/2,h/2,k*+$('aper').value,0,2*Math.PI);c.stroke();c.setLineDash([]);field.stars.forEach((s,i)=>{const x=px(s.e),y=py(s.n),flux=med(selectedRows(s).map(r=>r[3]));c.beginPath();c.arc(x,y,Math.max(2.5,Math.min(8,Math.log10(flux>0?flux:100)*1.2-1)),0,2*Math.PI);c.fillStyle=i===si?'#ffc684':i===peer&&$('compare').checked?'#81e2bf':'#77909c';c.fill();if(i===si){c.strokeStyle='#ffd6a5';c.beginPath();c.arc(x,y,10,0,2*Math.PI);c.stroke();c.fillStyle='#ffe1b3';c.font='12px monospace';c.fillText(s.id,x+11,Math.max(13,y-7))}});c.fillStyle='#a4b7c1';c.font='11px monospace';c.fillText('N ↑   E ←',8,15);
 $('neigh').onclick=e=>{const rect=$('neigh').getBoundingClientRect(),dist=field.stars.map((s,i)=>[Math.hypot(px(s.e)-e.clientX+rect.left,py(s.n)-e.clientY+rect.top),i]).sort((a,b)=>a[0]-b[0]);if(dist[0][0]<14)selectSource(dist[0][1])}}
function phase(mjd){
 // Low-precision solar ephemeris, Earth-center light travel time in days.
 const n=mjd-51544.5,rad=Math.PI/180,g=(357.528+.9856003*n)*rad,l=(280.46+.9856474*n+1.915*Math.sin(g)+.020*Math.sin(2*g))*rad,ob=(23.439-.0000004*n)*rad,ra=target[1]*rad,dc=target[2]*rad;
 const corr=-.00577552*(1.00014-.01671*Math.cos(g)-.00014*Math.cos(2*g))*(Math.cos(l)*Math.cos(dc)*Math.cos(ra)+Math.sin(l)*(Math.cos(ob)*Math.cos(dc)*Math.sin(ra)+Math.sin(ob)*Math.sin(dc)));
 const cycles=(mjd-49999.5+corr-target[4])/target[3];return cycles-Math.floor(cycles+.5)}
function drawCurve(){const [c,w,h]=prepare('curve'),s=field.stars[si],col=+$('est').value,phaseMode=fold&&target[3]>0&&Number.isFinite(target[4]);
 function series(st){const v=selectedRows(st).filter(r=>Number.isFinite(r[col])),base=med(v.map(r=>r[col]));return base>0?v.map(r=>({r,x:phaseMode?phase(r[2]):r[2],y:r[col]/base})):[]}
 const a=series(s),b=peer>=0&&$('compare').checked?series(field.stars[peer]):[],all=a.concat(b);points=[];if(!all.length){text('curveInfo','No usable measurements for this selection.');return}
 const xx=all.map(p=>p.x),yy=all.map(p=>p.y).sort((a,b)=>a-b),left=46,right=w-12,top=18,bottom=h-32,xmin=phaseMode?-.5:Math.min(...xx),xmax=phaseMode?.5:Math.max(...xx),ymin=Math.min(.96,yy[Math.floor((yy.length-1)*.012)]-.025),ymax=Math.max(1.04,yy[Math.floor((yy.length-1)*.988)]+.025);
 const X=x=>left+(x-xmin)/(xmax-xmin||1)*(right-left),Y=y=>bottom-(y-ymin)/(ymax-ymin)*(bottom-top);
 c.font='10px monospace';c.fillStyle='#a6bbc4';c.fillText('Relative flux',5,10);
 for(let i=0;i<4;i++){const y=ymin+i*(ymax-ymin)/3;c.strokeStyle='#2b3c45';c.beginPath();c.moveTo(left,Y(y));c.lineTo(right,Y(y));c.stroke();c.fillText(y.toFixed(2),2,Y(y)+3)}
 c.textAlign='center';for(let i=0;i<5;i++){const x=xmin+(xmax-xmin)*i/4;c.fillText(x.toFixed(phaseMode?2:1),Math.min(w-22,Math.max(23,X(x))),bottom+13)}c.fillText(phaseMode?'Orbital / pulsation phase':'Modified Julian date (UTC)',(left+right)/2,h-2);
 function dots(list,color){c.fillStyle=color;list.forEach(p=>{const x=X(p.x),y=Math.max(top,Math.min(bottom,Y(p.y)));c.beginPath();if(p.y<ymin||p.y>ymax){const d=p.y<ymin?-4:4;c.moveTo(x,y);c.lineTo(x-2.5,y+d);c.lineTo(x+2.5,y+d);c.closePath()}else c.arc(x,y,2,0,2*Math.PI);c.fill();points.push([x,y,p])})}dots(b,'#7bd9bc88');dots(a,'#f6bf80d9');
 text('curveInfo',(b.length?'Teal '+field.stars[peer].id+' comparison. ':'')+'Amber '+s.id+'. Tap a point for its visit. Triangles mark values beyond the plotted range.');
}
$('curve').onclick=e=>{const rect=$('curve').getBoundingClientRect(),a=points.map(([x,y,p])=>[Math.hypot(e.clientX-rect.left-x,e.clientY-rect.top-y),p]).sort((a,b)=>a[0]-b[0]);if(a[0]?.[0]<14){const r=a[0][1].r;text('curveInfo',field.visits[r[5]]+' · MJD '+r[2].toFixed(6)+' · '+Math.round(r[+$('est').value])+' nJy')}};
function render(){if(!field?.stars.length)return;const s=field.stars[si],rr=selectedRows(s),col=+$('est').value;const choices=field.stars.map((x,i)=>({i,n:selectedRows(x).length,dist:Math.hypot(x.e-s.e,x.n-s.n)})).filter(x=>x.i!==si&&x.n>=5&&x.dist>.35).sort((a,b)=>b.n-a.n||a.dist-b.dist);peer=choices[0]?.i??-1;
 text('visits',rr.filter(r=>Number.isFinite(r[col])).length);text('period',target[3]?target[3].toFixed(4)+' d':'—');text('offset',Math.hypot(s.e,s.n).toFixed(2)+'″');
 const ph=target[3]>0&&Number.isFinite(target[4]);$('fold').disabled=!ph;$('fold').classList.toggle('on',!!ph&&fold);$('time').classList.toggle('on',!ph||!fold);
 const R=+$('aper').value; text('apVal',R.toFixed(1)+'″');text('fieldInfo','Catalog positions · crosshair at OGLE · marker size follows median flux.');
 const inside=field.stars.filter(x=>Math.hypot(x.e,x.n)<=R),vals=inside.map(x=>med(selectedRows(x).map(r=>r[3]))),total=vals.reduce((sum,x)=>sum+(x>0?x:0),0),own=med(rr.map(r=>r[3]));text('blend',Math.hypot(s.e,s.n)>R?'Selected source is outside the trial aperture.':total>0&&own>0?s.id+' contributes '+pct(own/total)+' of the modeled light from '+vals.filter(v=>v>0).length+' matched sources.':'Insufficient photometry for a dilution estimate.');
 $('pixels').disabled=rr.length<2;$('csv').disabled=!s.rows.length;drawNear();drawCurve()
}
new ResizeObserver(()=>{if(!$('inspection').hidden)render()}).observe($('targetPanel'));
$('csv').onclick=()=>{const s=field.stars[si],rows=[['target','component','ra_deg','dec_deg','program','cal_version','filter','mjd_mean','phase_approx','psf_flux_nJy','psf_flux_err_nJy','aper02_flux_nJy','visit','skycell','label']];s.rows.forEach(r=>rows.push([target[0],s.id,s.ra,s.dec,...field.reductions[r[0]],r[1],r[2],target[3]&&Number.isFinite(target[4])?phase(r[2]).toFixed(6):'',r[3],r[4],r[10],field.visits[r[5]],field.cells[r[6]],r[7]]));const url=URL.createObjectURL(new Blob([rows.map(x=>x.join(',')).join('\n')+'\n'],{type:'text/csv'}));const a=document.createElement('a');a.href=url;a.download=target[0]+'-'+s.id+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
function frameVisit(row){const [p]=field.reductions[row[0]];return 'r0'+p+'_p_'+field.visits[row[5]]+'_'+field.cells[row[6]]+'_'+row[1].toLowerCase()}
function pixWorker(row,cx,cy){const w=readerWorker();pixWorkers.push(w);return new Promise((resolve,reject)=>{w.onmessage=({data})=>{w.terminate();if(data.error)reject(Error(data.error));else resolve({...data.cut,row})};w.onerror=e=>{w.terminate();reject(Error(e.message||'Image reader failed'))};w.postMessage({image:[frameVisit(row)+'_coadd.asdf',cx,cy]})})}
function paintFrame(i){if(!activeFrames.length)return;const d=activeFrames[i];const cv=$('cut');cv.width=d.size;cv.height=d.size;const c=cv.getContext('2d');c.putImageData(d.pixels,0,0);
 text('imageDesc',(i?'Faint':'Bright')+' visit · '+field.visits[d.row[5]]+' · MJD '+d.row[2].toFixed(5)+' · '+field.cells[d.row[6]]+' · same pixel grid and stretch. Cross marks the selected source.');c.strokeStyle='#ffcf88';c.lineWidth=.5;const x=d.cx-d.left,y=d.size-1-(d.cy-d.top);for(const [a,b,u,v] of [[x-6,y,x-2,y],[x+2,y,x+6,y],[x,y-6,x,y-2],[x,y+2,x,y+6]]){c.beginPath();c.moveTo(a,b);c.lineTo(u,v);c.stroke()}}
function showBlink(mode){clearInterval(blink);blink=0;let i=mode===1?1:0;paintFrame(i);if(mode===2)blink=setInterval(()=>{i=1-i;paintFrame(i)},780);document.querySelectorAll('[data-frame]').forEach(b=>b.classList.toggle('on',+b.dataset.frame===mode))}
document.querySelectorAll('[data-frame]').forEach(b=>b.onclick=()=>showBlink(+b.dataset.frame));$('closePix').onclick=stopPixels;
$('pixels').onclick=async()=>{stopPixels();const token=pixTask;$('pixelPanel').hidden=false;$('pixelPanel').scrollIntoView({block:'nearest'});text('pixStatus','Finding two measured visits in the same Roman skycell…');
 try{const grouped=new Map();for(const r of selectedRows(field.stars[si])){if(!Number.isFinite(r[8])||!Number.isFinite(r[9]))continue;if(!grouped.has(r[6]))grouped.set(r[6],[]);grouped.get(r[6]).push(r)}
 const rows=[...grouped.values()].sort((a,b)=>b.length-a.length)[0];if(!rows||rows.length<2)throw Error('Two visits in one skycell are required.');
 rows.sort((a,b)=>a[3]-b[3]);const bright=rows[Math.ceil((rows.length-1)*.85)],faint=rows[Math.floor((rows.length-1)*.15)],cx=bright[8],cy=bright[9];
 text('pixStatus','Reading calibrated pixels from the Roman archive…');const frames=await Promise.all([pixWorker(bright,cx,cy),pixWorker(faint,cx,cy)]);if(token!==pixTask)return;
 const values=frames.flatMap(f=>Array.from(f.im).filter(Number.isFinite)).sort((a,b)=>a-b);if(values.length<100)throw Error('The archive images have too few finite samples here.');const lo=values[Math.floor(values.length*.08)],hi=values[Math.floor(values.length*.995)];
 for(const f of frames){f.cx=cx;f.cy=cy;const pixels=new ImageData(f.size,f.size);for(let y=0;y<f.size;y++)for(let x=0;x<f.size;x++){const v=f.im[(f.size-1-y)*f.size+x],k=4*(y*f.size+x),q=Number.isFinite(v)?Math.round(255*Math.asinh(12*Math.max(0,Math.min(1,(v-lo)/(hi-lo||1))))/Math.asinh(12)):0;pixels.data.set([q,q,q,255],k)}f.pixels=pixels}
 activeFrames=frames;$('pixTools').hidden=false;text('pixStatus','Calibrated F'+bright[1].slice(1)+' mosaics · 61 × 61 native pixels');showBlink(0)
 }catch(e){if(token===pixTask)text('pixStatus','Image pair unavailable. '+e.message)}};
let optical=[],optSeq=0;
function resetOptical(r){optSeq++;optical=[];$('optical').hidden=!r[0].startsWith('OGLE');$('optControls').hidden=true;$('fetchOptical').disabled=false;text('optStatus','Ground-based measurements for '+r[0]+'.')}
$('fetchOptical').onclick=async()=>{const seq=++optSeq,id=target[0];$('fetchOptical').disabled=true;text('optStatus','Reading the OGLE archive…');try{const res=await get(archiveUrl('/optical?id='+encodeURIComponent(id)));if(seq!==optSeq)return;optical=res.rows.filter(r=>Number.isFinite(r[0])&&Number.isFinite(r[1]));if(!optical.length){text('optStatus','The archive returned no optical measurements for this ID.');return}
 $('optBand').replaceChildren();for(const band of [...new Set(optical.map(r=>r[3]))].sort())option($('optBand'),band+' band',band);if(optical.some(r=>r[3]==='I'))$('optBand').value='I';$('optControls').hidden=false;text('optStatus',optical.length.toLocaleString()+' photometry points across available passbands.'+(res.truncated?' Showing the first 20,000 by time.':''));drawOptical()}catch(e){if(seq===optSeq){text('optStatus','OGLE photometry could not be loaded. Try again.');$('fetchOptical').disabled=false}}};
function drawOptical(){if($('optControls').hidden)return;const rows=optical.filter(r=>r[3]===$('optBand').value);if(!rows.length)return;const [g,w,h]=prepare('optChart'),times=rows.map(r=>r[0]),mags=rows.map(r=>r[1]),xmin=Math.min(...times),xmax=Math.max(...times),ymin=Math.min(...mags)-.015,ymax=Math.max(...mags)+.015;
 const X=x=>46+(w-66)*(x-xmin)/(xmax-xmin||1),Y=y=>18+(h-56)*(y-ymin)/(ymax-ymin);g.font='11px monospace';g.fillStyle='#aec2cb';g.fillText('Magnitude · brighter ↑',4,11);
 for(let i=0;i<4;i++){const y=ymin+(ymax-ymin)*i/3;g.strokeStyle='#2c404a';g.beginPath();g.moveTo(46,Y(y));g.lineTo(w-20,Y(y));g.stroke();g.fillText(y.toFixed(2),2,Y(y)+3)}g.fillStyle='#9ddfce';for(const r of rows){g.fillRect(X(r[0])-1,Y(r[1])-1,2,2)}g.textAlign='center';for(let i=0;i<4;i++){const x=xmin+(xmax-xmin)*i/3;g.fillText(Math.round(x),X(x),h-17)}g.fillText('Modified Julian date',(w+26)/2,h-3)}
$('optBand').onchange=drawOptical;new ResizeObserver(drawOptical).observe($('optical'));
$('optCSV').onclick=()=>{const csv=['mjd,magnitude,magnitude_error,band',...optical.map(r=>r.join(','))].join('\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'})),a=document.createElement('a');a.href=url;a.download=target[0]+'-OGLE.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
async function init(){
 const [near,t,lines]=await Promise.all([get('./near.json'),get('./tiles.json'),get('./outlines.json')]);tiles=t;const rank=r=>{const n=favorites.indexOf(r[0]);return n<0?99:n};near.sort((a,b)=>rank(a)-rank(b)||a[0].localeCompare(b[0]));catalog=near;
 text('catalogCount',near.length.toLocaleString()+' in Roman tiles');sky.setLines(lines);syncSky();matchList();
 const u=new URL(location.href),id=u.searchParams.get('target');if(id&&!catalog.some(r=>r[0]===id))try{await loadAll()}catch{}
 let first=catalog.find(r=>r[0]===id);if(!first&&id&&u.searchParams.has('ra')&&u.searchParams.has('dec'))try{first=custom(id.slice(0,78),+u.searchParams.get('ra'),+u.searchParams.get('dec'))}catch{}
 await choose(first||catalog.find(r=>r[0]===favorites[0]),{center:!!id,link:!!id});(window.requestIdleCallback||((f)=>setTimeout(f,700)))(()=>loadAll().catch(()=>{}))
}
init().catch(e=>text('status','The atlas could not start. '+e.message));
