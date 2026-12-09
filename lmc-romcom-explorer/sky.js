const D=Math.PI/180;
const CLASS_COLORS=[[.48,.85,.78],[.95,.66,.40],[.66,.62,.97]];
export const cssColors=['#79d9c7','#f2ab68','#aaa0f8'];
export const kind=s=>s.includes('-ECL-')?0:s.includes('-RRLYR-')?1:s.includes('-CEP-')?2:3;
function basis(ra,dec){const a=ra*D,b=dec*D;return [[-Math.sin(a),Math.cos(a),0],[-Math.sin(b)*Math.cos(a),-Math.sin(b)*Math.sin(a),Math.cos(b)],[Math.cos(b)*Math.cos(a),Math.cos(b)*Math.sin(a),Math.sin(b)]]}
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
function vector(ra,dec){const a=ra*D,b=dec*D;return [Math.cos(b)*Math.cos(a),Math.cos(b)*Math.sin(a),Math.sin(b)]}
function program(gl,v,f){const p=gl.createProgram();for(const [type,src] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));gl.attachShader(p,s)}gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error('Sky renderer link failed');return p}
const header='#version 300 es\nprecision highp float;\n';
export class Sky{
 constructor(canvas,overlay,pick){
  this.c=canvas;this.o=overlay;this.ctx=overlay.getContext('2d');this.pick=pick;this.ra=80.4;this.dec=-69.56;this.fov=1.65;this.rows=[];this.lines=[];this.pointers=new Map();this.filters=[true,true,true,true];this.photo=true;
  this.gl=canvas.getContext('webgl2',{alpha:true,antialias:false,powerPreference:'low-power'});
  if(this.gl)try{this.setup()}catch{this.gl=null}
  this.img=new Image();this.img.onload=()=>{if(this.gl){const g=this.gl;g.bindTexture(g.TEXTURE_2D,this.tex);g.texImage2D(g.TEXTURE_2D,0,g.RGB,g.RGB,g.UNSIGNED_BYTE,this.img)}this.draw()};this.img.src='./lmc.webp';
  this.events();new ResizeObserver(()=>this.draw()).observe(canvas.parentElement);
 }
 setup(){const g=this.gl;this.p=program(g,header+`in vec3 xyz;in float cls;uniform vec3 east,north,center;uniform vec2 scale;uniform float pointSize;uniform vec4 flags;out vec3 color;void main(){float z=dot(xyz,center);int k=int(cls);vec3 pal[4]=vec3[4](vec3(.45,.86,.77),vec3(.96,.64,.36),vec3(.69,.61,.98),vec3(.94));color=pal[k];gl_Position=z>0.&&flags[k]>.5?vec4(-dot(xyz,east)*scale.x,dot(xyz,north)*scale.y,0.,z):vec4(2.,2.,0.,1.);gl_PointSize=pointSize;}`,header+`in vec3 color;out vec4 pixel;void main(){float r=length(gl_PointCoord-.5);if(r>.5)discard;pixel=vec4(color,1.-smoothstep(.25,.5,r)*.75);}`);
 this.bg=program(g,header+`out vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;uv=p;gl_Position=vec4(p,0.,1.);}`,header+`in vec2 uv;uniform vec3 east,north,center,ie,inn,ic;uniform vec2 scale;uniform sampler2D sky;out vec4 pixel;void main(){vec3 v=normalize(center-east*uv.x/scale.x+north*uv.y/scale.y);float z=dot(v,ic);vec2 xy=vec2(-dot(v,ie),-dot(v,inn))/(z*2.*tan(radians(1.3)))+.5;if(z<=0.||any(lessThan(xy,vec2(0)))||any(greaterThan(xy,vec2(1))))discard;pixel=vec4(texture(sky,xy).rgb*.54,1.);}`);
 this.buf=g.createBuffer();this.tex=g.createTexture();g.bindTexture(g.TEXTURE_2D,this.tex);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE);
 }
 setRows(rows){this.rows=rows;this.vec=rows.map(r=>vector(r[1],r[2]));this.types=rows.map(r=>kind(r[0]));if(this.gl){const data=new Float32Array(rows.length*4);this.vec.forEach((v,i)=>{data.set(v,i*4);data[i*4+3]=this.types[i]});this.gl.bindBuffer(this.gl.ARRAY_BUFFER,this.buf);this.gl.bufferData(this.gl.ARRAY_BUFFER,data,this.gl.STATIC_DRAW)}this.draw()}
 center(ra,dec,fov){this.ra=(ra+360)%360;this.dec=Math.max(-89.99,Math.min(89.99,dec));if(fov)this.fov=Math.max(.007,Math.min(95,fov));this.draw()}
 project(v){const [e,n,c]=this.axes,z=dot(c,v);if(z<=0)return null;return [this.w/2-this.k*dot(e,v)/z,this.h/2-this.k*dot(n,v)/z]}
 inverse(x,y){const [e,n,c]=this.axes,a=(this.w/2-x)/this.k,b=(this.h/2-y)/this.k,v=c.map((t,i)=>t+a*e[i]+b*n[i]);return [(Math.atan2(v[1],v[0])/D+360)%360,Math.atan2(v[2],Math.hypot(v[0],v[1]))/D]}
 draw(){if(this.pending)return;this.pending=requestAnimationFrame(()=>{this.pending=0;this.paint()})}
 paint(){const {width:w,height:h}=this.o.getBoundingClientRect();if(!w||!h)return;const d=Math.min(devicePixelRatio||1,2);this.w=w;this.h=h;this.k=w/2/Math.tan(this.fov*D/2);this.axes=basis(this.ra,this.dec);
 for(const c of [this.c,this.o])if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}
 const ctx=this.ctx;ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
 const g=this.gl;if(g){g.viewport(0,0,this.c.width,this.c.height);g.clearColor(.026,.049,.068,1);g.clear(g.COLOR_BUFFER_BIT);const setup=p=>{g.useProgram(p);['east','north','center'].forEach((s,i)=>g.uniform3fv(g.getUniformLocation(p,s),this.axes[i]));g.uniform2f(g.getUniformLocation(p,'scale'),2*this.k/w,2*this.k/h)};
 if(this.photo&&this.img?.complete&&this.img.naturalWidth){setup(this.bg);basis(80.4,-69.56).forEach((a,i)=>g.uniform3fv(g.getUniformLocation(this.bg,['ie','inn','ic'][i]),a));g.drawArrays(g.TRIANGLES,0,3)}
 if(this.rows.length){setup(this.p);g.bindBuffer(g.ARRAY_BUFFER,this.buf);for(const [name,len,off] of [['xyz',3,0],['cls',1,12]]){const i=g.getAttribLocation(this.p,name);g.enableVertexAttribArray(i);g.vertexAttribPointer(i,len,g.FLOAT,false,16,off)}g.uniform4fv(g.getUniformLocation(this.p,'flags'),this.filters.map(Number));g.uniform1f(g.getUniformLocation(this.p,'pointSize'),Math.min(8,Math.max(1.8,3/Math.sqrt(this.fov)))*d);g.enable(g.BLEND);g.blendFunc(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA);g.drawArrays(g.POINTS,0,this.rows.length)}}
 else{ctx.fillStyle='#08131a';ctx.fillRect(0,0,w,h);if(this.photo&&this.img?.naturalWidth&&Math.abs(this.ra-80.4)<9&&Math.abs(this.dec+69.56)<5){const cc=this.project(vector(80.4,-69.56)),q=2*this.k*Math.tan(1.3*D);ctx.globalAlpha=.46;ctx.drawImage(this.img,cc[0]-q/2,cc[1]-q/2,q,q);ctx.globalAlpha=1}this.vec?.forEach((v,i)=>{if(!this.filters[this.types[i]])return;const p=this.project(v);if(p&&p[0]>0&&p[0]<w&&p[1]>0&&p[1]<h){ctx.fillStyle=cssColors[this.types[i]]||'white';ctx.fillRect(p[0],p[1],2,2)}})}
 if(this.foot!==false)this.lines.forEach((group,i)=>{ctx.beginPath();ctx.strokeStyle=i?'#ffcf83':'#82c4f2';ctx.lineWidth=i?1.4:1;for(const [a,b] of group){const p=this.project(a),q=this.project(b);if(p&&q){ctx.moveTo(...p);ctx.lineTo(...q)}}ctx.stroke()});
 if(this.selected){const p=this.project(vector(this.selected[1],this.selected[2]));if(p){const [x,y]=p;ctx.strokeStyle='#ffdf96';ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(x,y,9,0,2*Math.PI);ctx.stroke();ctx.font='12px system-ui';const label=this.selected[0],tw=ctx.measureText(label).width,tx=Math.max(4,Math.min(w-tw-8,x+13)),ty=Math.max(20,Math.min(h-18,y-12));if(x>=0&&x<w&&y>=0&&y<h){ctx.fillStyle='#0a141de0';ctx.fillRect(tx-3,ty-13,tw+7,19);ctx.fillStyle='#ffdf96';ctx.fillText(label,tx,ty)}}}
 this.onview?.(this.ra,this.dec,this.fov);
 }
 setLines(lines){this.lines=lines.map(group=>group.map(([a,b,c,d])=>[vector(a,b),vector(c,d)]));this.draw()}
 events(){const el=this.o,xy=e=>{const r=el.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]};const gap=()=>{const a=[...this.pointers.values()];return Math.hypot(a[0][0]-a[1][0],a[0][1]-a[1][1])};
 el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);const p=xy(e);this.pointers.set(e.pointerId,p);if(this.pointers.size===1){this.start=p;this.moved=false}else{this.moved=true;this.gap=gap()}};
 el.onpointermove=e=>{if(!this.pointers.has(e.pointerId)||!this.axes)return;const last=this.pointers.get(e.pointerId),p=xy(e);this.pointers.set(e.pointerId,p);if(this.pointers.size===2){const n=gap();if(this.gap>0&&n>0)this.center(this.ra,this.dec,this.fov*this.gap/n);this.gap=n;return}if(Math.hypot(p[0]-this.start[0],p[1]-this.start[1])>3)this.moved=true;if(this.moved){const before=this.inverse(...last),after=this.inverse(...p);this.center(this.ra+before[0]-after[0],this.dec+before[1]-after[1])}};
 el.onpointerup=e=>{const p=xy(e);this.pointers.delete(e.pointerId);if(!this.moved&&this.axes){let best=13,idx=-1;this.vec?.forEach((v,i)=>{if(!this.filters[this.types[i]])return;const q=this.project(v);if(q){const dist=Math.hypot(q[0]-p[0],q[1]-p[1]);if(dist<best){best=dist;idx=i}}});if(idx>=0)this.pick(this.rows[idx])}};
 el.onpointercancel=e=>this.pointers.delete(e.pointerId);
 el.addEventListener('wheel',e=>{e.preventDefault();const p=xy(e),a=this.inverse(...p);this.fov=Math.min(95,Math.max(.007,this.fov*Math.exp(Math.max(-1,Math.min(1,e.deltaY*.002)))));this.k=this.w/2/Math.tan(this.fov*D/2);const b=this.inverse(...p);this.center(this.ra+a[0]-b[0],this.dec+a[1]-b[1])},{passive:false});
 el.onkeydown=e=>{if(['+','=','-','Home','ArrowUp','ArrowDown','ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();if(e.key==='Home')this.center(80.4,-69.56,1.65);else if(e.key.startsWith('Arrow'))this.center(this.ra+(e.key==='ArrowRight'?-1:e.key==='ArrowLeft'?1:0)*this.fov*.15/Math.max(.02,Math.cos(this.dec*D)),this.dec+(e.key==='ArrowUp'?1:e.key==='ArrowDown'?-1:0)*this.fov*.15);else this.center(this.ra,this.dec,this.fov*(e.key==='-'?1.6:1/1.6))}};
 }
}
