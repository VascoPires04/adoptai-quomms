// @ts-nocheck
import { startLattice } from '../shared/lattice'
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
startLattice(document.getElementById('cv'));
