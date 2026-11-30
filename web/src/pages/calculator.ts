// @ts-nocheck
// Calculator: the static prototype (claude/site/calculator.html), moved into a module.
// Two changes only: the protocol rows come from GET /api/protocols, and the link model is
// src/lib/linkModel.ts (checked against link/model.py by the parity test) instead of the
// inline copy. The Handshake card takes its evidence tag from the API labels.
import { forward } from '../lib/linkModel'

let DATA = []
const PROFILES={"2.4 kbps · GEO":{R:2400,T:.27},"9.6 kbps · GEO":{R:9600,T:.27},"2.4 kbps · LEO":{R:2400,T:.02},"9.6 kbps · LEO":{R:9600,T:.02}};
const S={view:'bytes',mu:'kb',R:2400,T:.27,p:0,P:1000,h:28,r:24,unit:'packet',framing:'variable',auth:'mutual',setting:'post-id',met:'svp',shrink:0,sel:null,hide:{},lim:{key:[false,20],hs:[false,30],air:[false,600],bits:[false,100]}};
const COL={'MLKEM-AKE':'#3B82E0','MLKEM-UAKE':'#3B82E0','DAKE':'#E0592A','DUAKE':'#E0592A','pMAKE|ML-KEM':'#1FA67A','pUAKE|ML-KEM':'#1FA67A','pMAKE|AFS-MLKEM':'#1FA67A','pUAKE|AFS-MLKEM':'#1FA67A'};
const isAFS=d=>d.params==='AFS-MLKEM',isDK=d=>d.protocol==='DAKE'||d.protocol==='DUAKE',isStd=d=>d.protocol.startsWith('MLKEM');
const $=id=>document.getElementById(id);
const ckey=d=>COL[d.protocol+'|'+d.params]||COL[d.protocol];
const FAM=d=>d.protocol==='MLKEM-AKE'||d.protocol==='MLKEM-UAKE'?'Standard ML-KEM':(d.protocol==='DAKE'||d.protocol==='DUAKE')?'DAKE (Maul)':d.params==='AFS-MLKEM'?(d.protocol==='pMAKE'?'pMAKE · AFS':'pUAKE · AFS'):(d.protocol==='pMAKE'?'pMAKE · ML-KEM':'pUAKE · ML-KEM');
// ---- link model v1: src/lib/linkModel.ts, adapted to the field names the page uses
function fwd(d){
 const r=forward(d,{R:S.R,t_p:S.T,P:S.P,h:S.h,p:S.p,r:S.r,resend_unit:S.unit,framing:S.framing});
 return{bound:r.bound==='exact'?'exact':'lb',packets:r.packets,bytes:r.unpaddedBytes,air:r.airtime,tkey:r.tKey,ths:r.tHs,
  per:r.per?r.per.map(m=>({i:m.i,a:m.airtime,p:m.delay,b:m.b})):null,day:r.airtimePerDay,duty:r.duty};
}
const st=(v,l,ex,ls)=>ex?(ls&&v>l?'fail':ls?'lb':(v<=l?'pass':'fail')):(v>l?'fail':'unk');
function verdict(d,r){const L=S.lim,o=[],ex=r.bound==='exact',ls=S.p>0;
 if(L.key[0])o.push(r.tkey!=null?st(r.tkey,L.key[1],true,ls):(d.split?'fail':'unk'));
 if(L.hs[0])o.push(st(r.ths,L.hs[1],ex,ls));
 if(L.air[0])o.push(ex?(r.day<=L.air[1]?'pass':'fail'):(r.day>L.air[1]?'fail':'unk'));
 if(L.bits[0])o.push(ybits(d)>=L.bits[1]?'pass':'fail');
 return !o.length?'no':o.includes('fail')?'fail':o.includes('unk')?'unk':o.includes('lb')?'lb':'pass'}
function ybits(d){return (S.met==='svp'?d.svp:S.met==='adps'?d.adps:d.lo)-S.shrink}
function yspan(d){return S.met==='svp'?[d.svp_q,d.svp_p]:S.met==='band'?[d.lo,d.hi]:null}
// ---- formatting
const fT=s=>s==null?'—':s>=600?(s/60).toFixed(1)+' min':s>=100?s.toFixed(0)+' s':s.toFixed(1)+' s';
const fB=b=>b.toLocaleString('en-US'),fR=r=>r>=1000?(r/1000).toFixed(r>=10000?0:1)+' kbps':Math.round(r)+' bps';
const ge=()=>S.p>0?'≥ ':'';
const rOf=v=>Math.round(Math.pow(10,2.4+v/1000*2.7)/10)*10,vOf=r=>(Math.log10(r)-2.4)/2.7*1000;
const NAME=d=>FAM(d);
const LT={sourced:'s',estimated:'e',measured:'m',assumed:'a'};
// ---- controls
function sync(){
 $('R').value=vOf(S.R);$('vR').textContent=fR(S.R);$('T').value=Math.round(S.T*1000);$('vT').textContent=Math.round(S.T*1000)+' ms';
 $('L').value=Math.round(S.p*100);$('vL').textContent=Math.round(S.p*100)+' %';$('P').value=S.P;$('vP').textContent=S.P+' B';
 $('H').value=S.h;$('vH').textContent=S.h+' B';$('K').value=S.r;$('vK').textContent=S.r+' /day';$('M').value=S.shrink;$('vM').textContent=S.shrink+' bits';
 const on=(id,key,val)=>document.querySelectorAll('#'+id+' button').forEach(b=>b.classList.toggle('on',String(b.dataset.v)===String(val)));
 on('sgU','',S.unit);on('sgF','',S.framing);on('sgA','',S.auth);on('sgS','',S.setting);on('sgO','',S.T);$('met').value=S.met;
 const m=Object.entries(PROFILES).find(([k,v])=>v.R===S.R&&v.T===S.T&&S.p===0&&S.P===1000&&S.h===28&&S.r===24&&S.unit==='packet'&&S.framing==='variable');
 $('prof').value=m?m[0]:'custom';
}
function build(){
 $('prof').innerHTML=Object.keys(PROFILES).map(k=>`<option>${k}</option>`).join('')+'<option value="custom">Custom</option>';
 $('prof').onchange=e=>{const q=PROFILES[e.target.value];if(q){Object.assign(S,{R:q.R,T:q.T,p:0,P:1000,h:28,r:24,unit:'packet',framing:'variable'});render()}};
 const bind=(id,k,f)=>{$(id).oninput=e=>{S[k]=f(+e.target.value);render()}};
 bind('R','R',rOf);bind('T','T',v=>v/1000);bind('L','p',v=>v/100);bind('P','P',v=>v);bind('H','h',v=>v);bind('K','r',v=>v);bind('M','shrink',v=>v);
 const seg=(id,k,num)=>document.querySelectorAll('#'+id+' button').forEach(b=>b.onclick=()=>{S[k]=num?+b.dataset.v:b.dataset.v;render()});
 seg('sgU','unit');seg('sgF','framing');seg('sgA','auth');seg('sgS','setting');seg('sgO','T',1);
 $('met').onchange=e=>{S.met=e.target.value;render()};
 const L=[['key','Time to key ≤','s'],['hs','Handshake ≤','s'],['air','Airtime / day ≤','s'],['bits','Security ≥','bit']];
 $('lims').innerHTML=L.map(l=>`<div class="lim"><input type="checkbox" id="c_${l[0]}"><label for="c_${l[0]}">${l[1]}</label><span><input type="number" id="n_${l[0]}" value="${S.lim[l[0]][1]}" disabled> ${l[2]}</span></div>`).join('');
 L.forEach(l=>{const c=$('c_'+l[0]),n=$('n_'+l[0]);c.onchange=()=>{S.lim[l[0]][0]=c.checked;n.disabled=!c.checked;render()};n.oninput=()=>{S.lim[l[0]][1]=+n.value;render()}});
}
const tip=$('tip');
// touch screens have no hover: no tooltip (it would stay on top after a tap); a tap selects
const NOHOVER=matchMedia('(hover: none)').matches;
addEventListener('scroll',()=>tip.style.opacity=0,{passive:true});
function tipOn(e,h){if(NOHOVER)return;tip.innerHTML=h;tip.style.opacity=1;tip.style.left=Math.min(e.clientX+14,innerWidth-310)+'px';tip.style.top=(e.clientY+14)+'px'}
const tipOff=()=>tip.style.opacity=0;
function niceTicks(lo,hi,n){const raw=(hi-lo)/n,p=Math.pow(10,Math.floor(Math.log10(raw))),f=raw/p,s=(f<1.5?1:f<3?2:f<7?5:10)*p;const o=[];for(let v=Math.ceil(lo/s)*s;v<=hi+1e-9;v+=s)o.push(+v.toFixed(6));return o}
// narrow screens: the numbers sit above the chart, so bring them into view after a pick
function showNumbers(){if(innerWidth>1180)return;const t=$('ttl').getBoundingClientRect();if(t.top<0||t.top>innerHeight*.5)$('ttl').scrollIntoView({behavior:'smooth',block:'start'})}
// ---- render
function render(){
 sync();
 const rowsAll=DATA.filter(d=>d.setting===S.setting&&d.auth===S.auth).map(d=>({d,r:fwd(d)}));
 if(!rowsAll.find(x=>x.d.id===S.sel))S.sel=null;
 const cur=rowsAll.find(x=>x.d.id===S.sel),NO=!cur,D=(cur||rowsAll.find(x=>x.d.level===3)||rowsAll[0]).d,R=(cur||rowsAll.find(x=>x.d.level===3)||rowsAll[0]).r;
 // the title row is always there (no jump when a point is picked); placeholder until then
 $('ttl').textContent=NO?'No protocol selected':`${NAME(D)} · level ${D.level}`;$('ttl').style.color=NO?'var(--mu)':'';$('meta').textContent='';
 // baseline: standard L1 in the same group only
 const base=rowsAll.find(x=>x.d.level===1&&(x.d.protocol==='MLKEM-AKE'||x.d.protocol==='MLKEM-UAKE'));
 const hi14=Math.round(.12*D.svp);
 const kv=[
  ['Handshake',fB(D.total),'B',`${fB(R.bytes)} B on the wire with headers`+(base?(D.id===base.d.id?' · the standard L1 baseline':` · standard L1 ${fB(base.d.total)} B`):''),LT[D.labels?.total]||'s'],
  ['Time to key',R.tkey!=null?ge()+fT(R.tkey).replace(' s',''):ge()+fT(R.ths).replace(' s',''),R.tkey!=null?'s':'s',R.tkey!=null?(base&&D.id===base.d.id?'':base&&base.r.tkey==null?`standard L1 ≥ ${fT(base.r.ths)} (total handshake)`:base?`standard L1 ${ge()}${fT(base.r.tkey)}`:'until the key is confirmed'):'key point unknown: total handshake, lower bound','e'],
  ['Security',ybits(D).toFixed(D.lo&&S.met!=='svp'?1:0),'bits',(S.met==='svp'?'Core-SVP, classical':S.met==='adps'?'ADPS16, cheapest attack':'lower end of the MATZOV/BDGL16/GJ21 band')+(S.shrink?` · −${S.shrink} margin`:''),'e'],
  ['Quantum band',`0 – ${hi14}`,'bits',D.level===1?'idealised ceiling · realistic ≈ 0–4':'idealised ceiling · realistic band not computed','e'],
  ['Failure rate',`2<sup style="font-size:14px">${D.fail}</sup>`,'',(()=>{const m=rowsAll.find(x=>x.d.level===D.level&&x.d.params==='ML-KEM'&&x.d.protocol.startsWith('MLKEM'));return m&&m.d.fail<D.fail?`higher than ML-KEM 2<sup>${m.d.fail}</sup>`:`${D.fail_label}`})(),LT[D.fail_label]||'e']
 ];
 $('kp').innerHTML=kv.map((k,i)=>`<div class="k ${i===1?'sel':''}"><div class="cap"><span>${k[0]}</span><span class="tg t-${k[4]}">${{e:'est',m:'meas',s:'src',a:'ass'}[k[4]]}</span></div><div class="kv">${k[1]}<small>${k[2]}</small></div><div class="ks">${k[3]}</div></div>`).join('');
 // nothing selected yet: the same five cards with their titles, no numbers. Handshake and
 // failure tags depend on the protocol (sourced or estimated), so they appear once a point is chosen.
 if(NO)$('kp').innerHTML=kv.map((k,i)=>`<div class="k"><div class="cap"><span>${k[0]}</span>${i===0||i===4?'':'<span class="tg t-e">est</span>'}</div><div class="kv" style="color:var(--mu);opacity:.45">—<small>${k[2]}</small></div><div class="ks">${i===0?'Click a point in the chart to see its numbers':''}</div></div>`).join('');
 // ---- chart
 // phones: a narrower drawing, so axis text stays readable once scaled to the screen
 const NARROW=innerWidth<600,W=NARROW?430:760,H=NARROW?420:400,pl=NARROW?44:50,pr=NARROW?14:22,pt=18,pb=48;
 const fams=[...new Set(rowsAll.map(x=>FAM(x.d)))];
 $('leg').innerHTML=fams.map(f=>{const d=rowsAll.find(x=>FAM(x.d)===f).d;return `<span class="${S.hide[f]?'off':''}" data-f="${f}"><i style="background:${ckey(d)}"></i>${f}</span>`}).join('');
 document.querySelectorAll('#leg span').forEach(s=>s.onclick=()=>{S.hide[s.dataset.f]=!S.hide[s.dataset.f];render()});
 {
 const vis=rowsAll.filter(x=>!S.hide[FAM(x.d)]);
 const XF=({time:x=>x.r.ths,bytes:x=>x.r.bytes,fail:x=>x.d.fail})[S.view]||(x=>x.r.ths);const xs=vis.map(XF),ys=vis.flatMap(x=>{const sp=yspan(x.d);return [ybits(x.d),...(sp?[sp[0]-S.shrink,sp[1]-S.shrink]:[])]});
 const NIST=(S.met==='band'||S.view==='bytes')?[[143,'1'],[207,'3'],[272,'5']]:[];
 const bz=S.view==='bytes',mn=Math.min(...xs),mxx=Math.max(...xs);let xmin=S.view==='fail'?Math.floor(mn/10)*10-5:bz?Math.max(0,Math.floor(mn/500)*500-500):0,xmax=S.view==='fail'?Math.ceil(mxx/10)*10+5:bz?Math.ceil(mxx/500)*500+500:Math.max(...xs,1)*1.12,ymin=Math.min(...ys,...(NIST.length?[143]:[]))-12,ymax=Math.max(...ys,...(NIST.length?[272]:[]))+14;
 ymin=Math.floor(ymin/10)*10;ymax=Math.ceil(ymax/10)*10;
 const X=v=>pl+(v-xmin)/(xmax-xmin)*(W-pl-pr),Y=v=>pt+(1-(v-ymin)/(ymax-ymin))*(H-pt-pb);
 let g=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Time against estimated security">`;
 niceTicks(ymin,ymax,6).forEach(v=>g+=`<line x1="${pl}" x2="${W-pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="#26303A" stroke-width="1"/><text x="${pl-9}" y="${Y(v)+3.5}" text-anchor="end" fill="#87928D" font-size="10">${v}</text>`);
 niceTicks(xmin,xmax,NARROW?5:bz?16:7).forEach(v=>g+=`<line x1="${X(v)}" x2="${X(v)}" y1="${pt}" y2="${H-pb}" stroke="#26303A" stroke-width="1" opacity=".45"/><text x="${X(v)}" y="${H-pb+16}" text-anchor="middle" fill="#87928D" font-size="10">${v<100?+v.toFixed(1):v.toLocaleString('en-US')}</text>`);
 g+=`<line x1="${pl}" x2="${W-pr}" y1="${H-pb}" y2="${H-pb}" stroke="#3A4752"/><line x1="${pl}" x2="${pl}" y1="${pt}" y2="${H-pb}" stroke="#3A4752"/>`;
 g+=`<text x="${(pl+W-pr)/2}" y="${H-8}" text-anchor="middle" fill="#87928D" font-size="10">${S.view==='time'?(S.p>0?'≥ ':'')+'time for the full handshake, seconds':S.view==='bytes'?'handshake size on the wire, bytes (payload plus headers)':'decryption failure probability, log2 (further left is rarer)'}</text>`;
 g+=`<text transform="translate(12 ${(pt+H-pb)/2}) rotate(-90)" text-anchor="middle" fill="#87928D" font-size="10">${S.met==='svp'?'Core-SVP bits':S.met==='adps'?'log2 operations (ADPS16)':'log2 operations (band, lower end)'}</text>`;
 NIST.forEach(([b,c])=>{if(b>ymin&&b<ymax)g+=`<line x1="${pl}" x2="${W-pr}" y1="${Y(b)}" y2="${Y(b)}" stroke="#C9A15B" stroke-dasharray="2 5" opacity=".6"/><text x="${W-pr-4}" y="${Y(b)-5}" text-anchor="end" fill="#C9A15B" font-size="9.5" opacity=".85">Category ${c} · ${b}</text>`});
 const byF={};vis.forEach(x=>(byF[FAM(x.d)]=byF[FAM(x.d)]||[]).push(x));
 Object.values(byF).forEach(a=>{a.sort((p,q)=>p.d.level-q.d.level);g+=`<path d="${a.map((x,i)=>`${i?'L':'M'}${X(XF(x)).toFixed(1)},${Y(ybits(x.d)).toFixed(1)}`).join(' ')}" fill="none" stroke="${ckey(a[0].d)}" stroke-width="2" ${isAFS(a[0].d)?'stroke-dasharray="6 4"':''} opacity=".9"/>`});
 vis.forEach(x=>{const d=x.d,c=ckey(d),px=X(XF(x)),py=Y(ybits(d)),sp=yspan(d),lb=S.view==='time'&&x.r.bound==='lb';
  if(sp){const yh=Y(sp[1]-S.shrink),yl=Y(sp[0]-S.shrink),hh=Math.max(yl-yh,8),y0=yh-(hh-(yl-yh))/2;g+=`<rect x="${px-9}" y="${y0}" width="18" height="${hh}" rx="4" fill="${c}" opacity=".16" stroke="${c}" stroke-opacity=".5"/>`}
  if(S.met==='svp')g+=`<line x1="${px-9}" x2="${px+9}" y1="${Y(d.svp_q-S.shrink)}" y2="${Y(d.svp_q-S.shrink)}" stroke="${c}" stroke-width="2"/>`;
  const sel=d.id===S.sel;
  if(sel)g+=`<circle cx="${px}" cy="${py}" r="11" fill="none" stroke="#DDE2DE" stroke-width="1" stroke-dasharray="2 3"/>`;
  g+=`<g class="pt" data-id="${d.id}"><circle cx="${px}" cy="${py}" r="14" fill="transparent"/>${(()=>{const f=(lb||isAFS(d))?'#12181D':c;return isDK(d)?`<rect x="${px-6}" y="${py-6}" width="12" height="12" fill="${f}" stroke="${c}" stroke-width="2"/>`:isStd(d)?`<circle cx="${px}" cy="${py}" r="7" fill="${f}" stroke="${c}" stroke-width="2"/>`:`<polygon points="${px},${py-8} ${px-8},${py+6} ${px+8},${py+6}" fill="${f}" stroke="${c}" stroke-width="2" stroke-linejoin="round"/>`})()}</g>`;
  g+=`<text x="${px+11}" y="${py+3.5}" fill="#DDE2DE" font-size="10" opacity=".85">L${d.level}</text>`;
 });
 g+='</svg>';$('chart').innerHTML=g;}
 const VT={time:['Time on the link against estimated security'],bytes:['Handshake size against estimated security'],fail:['Decryption failure against estimated security']}[S.view];$('ctit').textContent=VT[0];$('csub').textContent='';
 document.querySelectorAll('#sgV button').forEach(b=>{b.classList.toggle('on',b.dataset.v===S.view);b.onclick=()=>{S.view=b.dataset.v;render()}});
 document.querySelectorAll('#chart .pt').forEach(el=>{const x=rowsAll.find(y=>y.d.id===el.dataset.id);el.onclick=()=>{S.sel=x.d.id;tipOff();render();showNumbers()};
  el.onmousemove=e=>tipOn(e,`<b>${NAME(x.d)}</b> · level ${x.d.level}<div>${ge()}${fT(x.r.ths)} full handshake · ${x.r.bound==='lb'?'lower bound, split unknown':'exact split'}</div><div>${fB(x.d.total)} B payload · ${fB(x.r.bytes)} B on the wire · ${x.r.packets} packets</div><div>${S.met==='svp'?`Quantum Core-SVP tick ${x.d.svp_q} bits · `:''}${ybits(x.d).toFixed(0)} bits (${S.met==='svp'?'Core-SVP':S.met==='adps'?'ADPS16':'band low'})${S.shrink?` after −${S.shrink}`:''}</div><div>Failure 2^${x.d.fail} (${x.d.fail_label})</div><div style="color:#C9A15B">click to select</div>`);el.onmouseleave=tipOff});
 // ---- where the time goes
 $('wsub').innerHTML=`${NAME(D)} L${D.level} · airtime <span style="color:#C9A15B">■</span> and propagation <span style="color:#7FA7B0">■</span>`;
 if(R.per){const tot=R.ths;let t=0;$('where').innerHTML=R.per.map(m=>{const s=`<div class="mr"><span>Msg ${m.i} →</span><div class="mb"><i class="a" style="left:${t/tot*100}%;width:${m.a/tot*100}%"></i><i class="p" style="left:${(t+m.a)/tot*100}%;width:${m.p/tot*100}%"></i></div><span style="text-align:right;color:#DDE2DE">${(m.a+m.p).toFixed(1)} s</span></div>`;t+=m.a+m.p;return s}).join('')}
 else $('where').innerHTML=`<div class="mr"><span>All ${D.n}</span><div class="mb"><i class="u" style="left:0;width:100%"></i></div><span style="text-align:right;color:#DDE2DE">≥ ${R.ths.toFixed(1)} s</span></div><p class="small">The paper gives only the number of messages, not which item goes in which one. Per-message times are unknown, so only a lower bound for the whole handshake is shown.</p>`;
 if(NO){$('wsub').textContent='';$('where').innerHTML='<p class="small" style="margin:0">Click a point in the chart to see where the time goes.</p>'}
 // ---- table
 const lv=rowsAll.filter(x=>x.d.level===D.level);const anyL=Object.values(S.lim).some(v=>v[0]);
 $('tt').textContent=`Level ${D.level}, all protocols`;
 const lab={pass:'pass',fail:'fail',unk:'unknown',lb:'lower',no:''};const cc={pass:'t-m',fail:'',unk:'t-a',lb:'t-e'};
 $('tbl').innerHTML=`<tr><th>Protocol</th><th>Bytes</th><th>Time</th><th>Bits</th><th>${anyL?'Limits':'Bound'}</th></tr>`+lv.map(x=>{const v=verdict(x.d,x.r);const lbT=x.r.bound==='lb'||S.p>0;
  return `<tr class="${x.d.id===S.sel?'sel':''}" data-id="${x.d.id}"><td>${NAME(x.d)}</td><td>${fB(x.d.total)}</td><td>${lbT?'≥ ':''}${fT(x.r.ths)}</td><td>${ybits(x.d).toFixed(0)}</td><td>${anyL?`<span class="tg ${cc[v]}" ${v==='fail'?'style="color:var(--bad)"':''}>${lab[v]||'—'}</span>`:`<span class="tg ${lbT?'t-e':'t-m'}">${lbT?'lower':'exact'}</span>`}</td></tr>`}).join('');
 if(NO){$('tt').textContent='Compare protocols';$('tbl').innerHTML=`<tr><th>Protocol</th><th>Bytes</th><th>Time</th><th>Bits</th><th>${anyL?'Limits':'Bound'}</th></tr>`+[...new Set(rowsAll.map(x=>NAME(x.d)))].map(n=>`<tr style="cursor:default"><td>${n}</td><td style="color:var(--ln2)">—</td><td style="color:var(--ln2)">—</td><td style="color:var(--ln2)">—</td><td style="color:var(--ln2)">—</td></tr>`).join('')+'<tr style="cursor:default"><td colspan="5" style="text-align:left;color:var(--mu);white-space:normal;border:0;padding-top:10px">Click a point in the chart to compare the protocols at that level.</td></tr>'}
 document.querySelectorAll('#tbl tr[data-id]').forEach(tr=>tr.onclick=()=>{S.sel=tr.dataset.id;render()});
}
let rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(()=>DATA.length&&render(),150)});
// ---- start: protocol rows from the API
fetch('/api/protocols').then(r=>{if(!r.ok)throw new Error('HTTP '+r.status);return r.json()}).then(b=>{DATA=b.rows;build();render()}).catch(e=>{
 $('main').innerHTML=`<div class="err">Could not load the protocol data from the API (${e.message}). Start the backend (docker/README.md) and reload.</div>`;
});
