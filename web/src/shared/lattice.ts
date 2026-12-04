// @ts-nocheck
// The 3D lattice with travelling beams of the landing page, shared with the Evidence page.
// cx, cy: centre of the lattice as a fraction of the canvas; scale: size factor.
export function startLattice(cv: HTMLCanvasElement, { cx = 0.60, cy = 0.46, scale = 1 } = {}) {

const ctx=cv.getContext('2d');
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
/* as deep as it is wide, so it fills the screen at every angle while it turns */
const NX=15,NY=11,NZ=15;
const B=[[1,0,.16],[.34,1,0],[0,.22,1]]; /* a skewed basis, so it reads as a lattice and not a cube grid */
const nodes=[];const id=(i,j,k)=>(i*NY+j)*NZ+k;
for(let i=0;i<NX;i++)for(let j=0;j<NY;j++)for(let k=0;k<NZ;k++){
 const a=i-(NX-1)/2,b=j-(NY-1)/2,c=k-(NZ-1)/2;
 nodes.push({i,j,k,x:a*B[0][0]+b*B[1][0]+c*B[2][0],y:a*B[0][1]+b*B[1][1]+c*B[2][1],z:a*B[0][2]+b*B[1][2]+c*B[2][2],flash:0})}
const edges=[];const nb=nodes.map(()=>[]);
nodes.forEach(n=>{[[1,0,0],[0,1,0],[0,0,1]].forEach(d=>{const i=n.i+d[0],j=n.j+d[1],k=n.k+d[2];if(i<NX&&j<NY&&k<NZ){const a=id(n.i,n.j,n.k),b=id(i,j,k);edges.push([a,b]);nb[a].push(b);nb[b].push(a)}})});
let W=0,H=0,dpr=1;
function size(){dpr=Math.min(2,devicePixelRatio||1);const r=cv.getBoundingClientRect();W=r.width;H=r.height;cv.width=W*dpr;cv.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0)}
size();addEventListener('resize',size);let stopped=false;
let mx=0,my=0,tmx=0,tmy=0;
const onMove=e=>{const r=cv.getBoundingClientRect();tmx=((e.clientX-r.left)/r.width-.5);tmy=((e.clientY-r.top)/r.height-.5)};addEventListener('pointermove',onMove);
const beams=[];
let lastP=null;
function newBeam(){let s=Math.floor(Math.random()*nodes.length);if(lastP){for(let t=0;t<60;t++){const c=Math.floor(Math.random()*nodes.length),p=lastP[c];if(p.x>W*.12&&p.x<W*.96&&p.y>H*.08&&p.y<H*.92&&p.k>.6){s=c;break}}}return{path:[s],cur:s,prev:-1,t:0,speed:.9+Math.random()*1.1,trail:[],life:4+Math.floor(Math.random()*5),hops:0,ac:Math.random()<.5}}
for(let b=0;b<9;b++){const x=newBeam();x.hops=Math.floor(Math.random()*3);beams.push(x)}
let rotY=.5,tilt=.42;
function proj(p,cy,sy,ct,st,S,ox,oy){
 let x=p.x*cy+p.z*sy,z=-p.x*sy+p.z*cy,y=p.y;
 const y2=y*ct-z*st,z2=y*st+z*ct;
 /* the camera sits far enough back that no node ever passes behind it */
 const f=9,d=f+z2+6.5,k=f/Math.max(d,1.2);
 return{x:ox+x*S*k,y:oy+y2*S*k,k,z:z2,near:d<1.2}}
let last=performance.now();
function frame(now){
 if(stopped)return;
 const dt=Math.min(.05,(now-last)/1000);last=now;
 if(!reduce)rotY+=dt*.07;
 mx+=(tmx-mx)*.04;my+=(tmy-my)*.04;
 const ry=rotY+mx*.5,tl=tilt+my*.25;
 const cy=Math.cos(ry),sy=Math.sin(ry),ct=Math.cos(tl),st=Math.sin(tl);
 const S=Math.max(W*.125,H*.18)*scale,ox=W*cx,oy=H*cy;
 ctx.clearRect(0,0,W,H);
 const P=nodes.map(n=>proj(n,cy,sy,ct,st,S,ox,oy));lastP=P;
 /* edges, batched by alpha */
 const bk=[[],[],[],[]];
 for(const [a,b] of edges){const p=P[a],q=P[b];if((p.x<-80&&q.x<-80)||(p.x>W+80&&q.x>W+80)||(p.y<-80&&q.y<-80)||(p.y>H+80&&q.y>H+80))continue;if(p.near||q.near)continue;const kk=Math.min(1.25,(p.k+q.k)/2);const al=.05+.17*(kk-.55)/.6;const i=Math.max(0,Math.min(3,Math.floor((al-.03)/.045)));bk[i].push(p,q)}
 ctx.lineWidth=1;
 for(let i=0;i<4;i++){ctx.strokeStyle='rgba(155,178,124,'+(.05+i*.05).toFixed(3)+')';ctx.beginPath();const L=bk[i];for(let j=0;j<L.length;j+=2){ctx.moveTo(L[j].x,L[j].y);ctx.lineTo(L[j+1].x,L[j+1].y)}ctx.stroke()}
 /* nodes */
 for(let n=0;n<nodes.length;n++){const p=P[n],f=nodes[n].flash;nodes[n].flash=Math.max(0,f-dt*1.4);if(p.near)continue;const kk=Math.min(1.25,p.k);const r=1.1+1.6*(kk-.5)+f*2.4;const al=.25+.5*(kk-.55)/.6+f*.7;ctx.fillStyle=f>.05?'rgba(201,161,91,'+Math.min(1,al).toFixed(2)+')':'rgba(155,178,124,'+Math.max(.12,Math.min(.8,al)).toFixed(2)+')';ctx.beginPath();ctx.arc(p.x,p.y,Math.max(.8,r),0,6.283);ctx.fill()}
 /* beams */
 if(!reduce)for(let bi=0;bi<beams.length;bi++){
  const bm=beams[bi];bm.t+=dt*bm.speed;
  if(bm.t>=1){bm.t=0;nodes[bm.cur].flash=1;bm.prev=bm.cur;const opts=nb[bm.cur].filter(x=>x!==bm.prev);const nx=opts[Math.floor(Math.random()*opts.length)];bm.cur=nx;bm.hops++;if(bm.hops>bm.life*4){beams[bi]=newBeam();continue}}
  const from=bm.prev>=0?bm.prev:bm.cur,to=bm.cur;
  const a=nodes[from],b=nodes[to],tt=bm.prev>=0?bm.t:1;
  const w={x:a.x+(b.x-a.x)*tt,y:a.y+(b.y-a.y)*tt,z:a.z+(b.z-a.z)*tt};
  bm.trail.push(w);if(bm.trail.length>46)bm.trail.shift();
  const col=bm.ac?'201,161,91':'127,167,176';
  const T=bm.trail.map(p=>proj(p,cy,sy,ct,st,S,ox,oy));
  for(let s=1;s<T.length;s++){const al=(s/T.length);ctx.strokeStyle='rgba('+col+','+(al*al*.9).toFixed(3)+')';ctx.lineWidth=.6+al*1.8;ctx.beginPath();ctx.moveTo(T[s-1].x,T[s-1].y);ctx.lineTo(T[s].x,T[s].y);ctx.stroke()}
  const h=T[T.length-1];if(h&&(h.x<-40||h.x>W+40||h.y<-40||h.y>H+40)){beams[bi]=newBeam();continue}if(h){const g=ctx.createRadialGradient(h.x,h.y,0,h.x,h.y,14);g.addColorStop(0,'rgba('+col+',.55)');g.addColorStop(1,'rgba('+col+',0)');ctx.fillStyle=g;ctx.beginPath();ctx.arc(h.x,h.y,14,0,6.283);ctx.fill();ctx.fillStyle='rgb('+col+')';ctx.beginPath();ctx.arc(h.x,h.y,2.4,0,6.283);ctx.fill()}
 }
 if(!reduce)requestAnimationFrame(frame)
}
requestAnimationFrame(frame);
return()=>{stopped=true;removeEventListener('resize',size);removeEventListener('pointermove',onMove)}
}
