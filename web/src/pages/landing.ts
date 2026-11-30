// @ts-nocheck
// Landing page: the dependency carousel and the 3D lattice of the static prototype
// (claude/site/index.html), moved unchanged into a module.
const DEP=[["Operational constraints","Bit rate, delay, loss and the hardware on board.","Calculator · Link"],
["Message sensitivity","How long the data must stay confidential.","Scenario panel"],
["Decision-makers","Risk appetite, budget and mission lifetime.","Scenario panel"],
["Evaluation model","The cost model and the attack set move the answer by 20 to 25 bits.","Calculator · Evaluation"],
["State of the art","A new attack can shift a margin overnight. HAWK was withdrawn in 2026.","Margin slider"],
["Quantum assumptions","Free QRAM, error correction and hardware decide whether any gain exists.","Lab · Quantum"],
["Assumptions","Every assumed input is visible, labelled and editable.","Evidence"],
["Protocol and keys","Standard, DAKE or pMAKE. Static keys sent or pre-installed.","Calculator · Protocol"],
["Updatability","Can the system be updated, and how long does a migration take?","Scenario panel"],
["Policy and standards","Level and hybrid requirements set by national agencies.","Evidence"],
["What is not covered","Implementation, side channels and decryption failures.","Evidence"]];
const track=document.getElementById('track'),dots=document.getElementById('dots'),cnt=document.getElementById('cnt'),prev=document.getElementById('prev'),next=document.getElementById('next');
DEP.forEach((d,i)=>{const n=String(i+1).padStart(2,'0');const c=document.createElement('div');c.className='dc';c.style.setProperty('--d',(-(i*1.3)%7)+'s');c.innerHTML='<div class="fl"><div class="dn">'+n+'</div><h4>'+d[0]+'</h4><p>'+d[1]+'</p><div class="dl">→ '+d[2]+'</div></div>';track.appendChild(c);const t=document.createElement('i');dots.appendChild(t)});
const cards=[...track.children],dts=[...dots.children];
function idx(){const m=track.scrollLeft+track.clientWidth/2;let b=0,bd=1e9;cards.forEach((c,i)=>{const d=Math.abs(c.offsetLeft+c.offsetWidth/2-m);if(d<bd){bd=d;b=i}});return b}
function depth(){const m=track.scrollLeft+track.clientWidth/2,w=track.clientWidth;cards.forEach(c=>{const d=Math.min(1,Math.abs(c.offsetLeft+c.offsetWidth/2-m)/(w*.5));const e=d*d*(3-2*d);c.style.setProperty('--s',(1-.1*e).toFixed(3));c.style.setProperty('--o',(1-.55*e).toFixed(3));c.style.setProperty('--y',(16*e).toFixed(1)+'px')})}
function upd(){depth();const i=idx();cnt.textContent=String(i+1).padStart(2,'0')+' / 11';dts.forEach((d,k)=>d.classList.toggle('on',k===i));prev.disabled=i===0;next.disabled=i===cards.length-1}
function scrollToCard(j){const c=cards[j];track.scrollTo({left:c.offsetLeft+c.offsetWidth/2-track.clientWidth/2,behavior:'smooth'})}
function go(dir){const i=idx(),j=Math.max(0,Math.min(cards.length-1,i+dir));scrollToCard(j)}
prev.onclick=()=>go(-1);next.onclick=()=>go(1);track.addEventListener('scroll',upd,{passive:true});window.addEventListener('resize',upd);upd();requestAnimationFrame(()=>{track.scrollLeft=0;upd()});
let down=false,sx=0,sl=0,moved=false;
track.addEventListener('pointerdown',e=>{if(e.pointerType!=='mouse')return;down=true;moved=false;sx=e.clientX;sl=track.scrollLeft});
window.addEventListener('pointermove',e=>{if(!down)return;const dx=e.clientX-sx;if(Math.abs(dx)>4){moved=true;track.classList.add('drag')}track.scrollLeft=sl-dx});
window.addEventListener('pointerup',()=>{if(!down)return;down=false;track.classList.remove('drag');if(moved){scrollToCard(idx())}});
/* ---------- 3D lattice with travelling beams ---------- */
(function(){
const cv=document.getElementById('cv'),ctx=cv.getContext('2d');
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const NX=23,NY=13,NZ=7;
const B=[[1,0,.16],[.34,1,0],[0,.22,1]]; /* a skewed basis, so it reads as a lattice and not a cube grid */
const nodes=[];const id=(i,j,k)=>(i*NY+j)*NZ+k;
for(let i=0;i<NX;i++)for(let j=0;j<NY;j++)for(let k=0;k<NZ;k++){
 const a=i-(NX-1)/2,b=j-(NY-1)/2,c=k-(NZ-1)/2;
 nodes.push({i,j,k,x:a*B[0][0]+b*B[1][0]+c*B[2][0],y:a*B[0][1]+b*B[1][1]+c*B[2][1],z:a*B[0][2]+b*B[1][2]+c*B[2][2],flash:0})}
const edges=[];const nb=nodes.map(()=>[]);
nodes.forEach(n=>{[[1,0,0],[0,1,0],[0,0,1]].forEach(d=>{const i=n.i+d[0],j=n.j+d[1],k=n.k+d[2];if(i<NX&&j<NY&&k<NZ){const a=id(n.i,n.j,n.k),b=id(i,j,k);edges.push([a,b]);nb[a].push(b);nb[b].push(a)}})});
let W=0,H=0,dpr=1;
function size(){dpr=Math.min(2,devicePixelRatio||1);const r=cv.getBoundingClientRect();W=r.width;H=r.height;cv.width=W*dpr;cv.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0)}
size();addEventListener('resize',size);
let mx=0,my=0,tmx=0,tmy=0;
addEventListener('pointermove',e=>{const r=cv.getBoundingClientRect();tmx=((e.clientX-r.left)/r.width-.5);tmy=((e.clientY-r.top)/r.height-.5)});
const beams=[];
let lastP=null;
function newBeam(){let s=Math.floor(Math.random()*nodes.length);if(lastP){for(let t=0;t<60;t++){const c=Math.floor(Math.random()*nodes.length),p=lastP[c];if(p.x>W*.12&&p.x<W*.96&&p.y>H*.08&&p.y<H*.92&&p.k>.6){s=c;break}}}return{path:[s],cur:s,prev:-1,t:0,speed:.9+Math.random()*1.1,trail:[],life:4+Math.floor(Math.random()*5),hops:0,ac:Math.random()<.5}}
for(let b=0;b<9;b++){const x=newBeam();x.hops=Math.floor(Math.random()*3);beams.push(x)}
let rotY=.5,tilt=.42;
function proj(p,cy,sy,ct,st,S,ox,oy){
 let x=p.x*cy+p.z*sy,z=-p.x*sy+p.z*cy,y=p.y;
 const y2=y*ct-z*st,z2=y*st+z*ct;
 const f=9,k=f/(f+z2+4.6);
 return{x:ox+x*S*k,y:oy+y2*S*k,k,z:z2}}
let last=performance.now();
function frame(now){
 const dt=Math.min(.05,(now-last)/1000);last=now;
 if(!reduce)rotY+=dt*.07;
 mx+=(tmx-mx)*.04;my+=(tmy-my)*.04;
 const ry=rotY+mx*.5,tl=tilt+my*.25;
 const cy=Math.cos(ry),sy=Math.sin(ry),ct=Math.cos(tl),st=Math.sin(tl);
 const S=Math.max(W*.125,H*.18),ox=W*.60,oy=H*.46;
 ctx.clearRect(0,0,W,H);
 const P=nodes.map(n=>proj(n,cy,sy,ct,st,S,ox,oy));lastP=P;
 /* edges, batched by alpha */
 const bk=[[],[],[],[]];
 for(const [a,b] of edges){const p=P[a],q=P[b];if((p.x<-80&&q.x<-80)||(p.x>W+80&&q.x>W+80)||(p.y<-80&&q.y<-80)||(p.y>H+80&&q.y>H+80))continue;const al=.05+.17*((p.k+q.k)/2-.55)/.6;const i=Math.max(0,Math.min(3,Math.floor((al-.03)/.045)));bk[i].push(p,q)}
 ctx.lineWidth=1;
 for(let i=0;i<4;i++){ctx.strokeStyle='rgba(155,178,124,'+(.05+i*.05).toFixed(3)+')';ctx.beginPath();const L=bk[i];for(let j=0;j<L.length;j+=2){ctx.moveTo(L[j].x,L[j].y);ctx.lineTo(L[j+1].x,L[j+1].y)}ctx.stroke()}
 /* nodes */
 for(let n=0;n<nodes.length;n++){const p=P[n],f=nodes[n].flash;nodes[n].flash=Math.max(0,f-dt*1.4);const r=1.1+1.6*(p.k-.5)+f*2.4;const al=.25+.5*(p.k-.55)/.6+f*.7;ctx.fillStyle=f>.05?'rgba(201,161,91,'+Math.min(1,al).toFixed(2)+')':'rgba(155,178,124,'+Math.max(.12,Math.min(.8,al)).toFixed(2)+')';ctx.beginPath();ctx.arc(p.x,p.y,Math.max(.8,r),0,6.283);ctx.fill()}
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
})();
