/* 剪接台介面。資料：project.json（這一集的原始設定）＋資料庫 p/<集>/items 裡「跟原始不同的地方」。計算都在 core.js。 */
{
const $=i=>document.getElementById(i),tl=$('tl'),track=$('track'),g=$('cv').getContext('2d');
const mk=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!==undefined)e.textContent=x;return e};
const ac=new(window.AudioContext||window.webkitAudioContext)();try{navigator.audioSession.type='playback'}catch(e){}
const clone=x=>JSON.parse(JSON.stringify(x)),eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),r2=x=>Math.round(x*100)/100,r3=x=>Math.round(x*1000)/1000,{clamp}=Core;
const LANE={film:[20,26],voice:[50,34],voice2:[86,34],sub:[122,24],sfx:[149,27],sfx2:[178,27],music:[207,20]},NAME=[['film','動畫'],['voice','旁白'],['sub','字幕'],['sfx','音效'],['music','音樂']];
let M,B={},I={},PL,t=0,pps=70,sel=null,seg=0,playing=false,c0=0,t0=0,rate=1,live=[],rip=false,snap=true,follow=true,solo=null,loop=null,loopOn=false,undo=[],redo=[],notes=[],vers=[],drag=null,shown='',mine=-1;
let store=null,ready=false,opened=()=>{},lastExp=null;
const BUF={},cut=new Map(),wait={},busy={},sheets=[],bm=new Map(),els={};let film=[];
const say=(m,bad)=>{$('save').textContent=m;$('save').classList.toggle('bad',!!bad)},ok=()=>{if(!ready)say('存檔還沒讀到，等一下再改',1);return ready};
const audio=()=>Object.values(I).filter(c=>c.seg&&!c.del),label=c=>c.kind==='voice'?(I['s'+c.id]?.text||'旁白').replace(/\n/g,''):c.kind==='sub'?c.text.replace(/\n/g,''):c.name;
const total=()=>PL.total,span=c=>c.kind==='sub'?Core.subT(c,I):[c.t,c.t+Core.dur(c,I.mix)];
const re=()=>{PL=Core.plan(I,M)};

/* ---- 聲音 ---- */
function piece(p){                                        // 剪一段、變速，算過的留著
  const k=[p.src,r3(p.from),r3(p.len),r3(p.v)].join('|');if(cut.has(k))return cut.get(k);
  const b=BUF[p.src];if(!b)return null;const sr=b.sampleRate,x=b.data,i=Math.round(p.from*sr),n=Math.max(Math.round(p.len*sr),1),y=new Float32Array(n);
  y.set(x.subarray(clamp(i,0,x.length),clamp(i+n,0,x.length)),Math.max(-i,0));
  const z=Core.stretch(y,p.v,sr),o=ac.createBuffer(1,z.length,sr);o.copyToChannel(z,0);if(cut.size>120)cut.delete(cut.keys().next().value);cut.set(k,o);return o}
function put(ctx,list,from,now,r=1){const out=[];
  for(const p of list){if(p.e<=from+.002)continue;const b=piece(p);if(!b)continue;
    const s=ctx.createBufferSource(),v=ctx.createGain(),st=Math.max(p.t,from),w=now+(st-from)/r;s.buffer=b;s.playbackRate.value=r;s.connect(v).connect(ctx.destination);
    v.gain.setValueAtTime(Core.at(p.env,st),w);for(const[x,y]of p.env)if(x>st)v.gain.linearRampToValueAtTime(y,now+(x-from)/r);
    s.start(w,st-p.t);s.stop(now+(p.e-from)/r);out.push(s)}return out}
const heard=()=>PL.clips.filter(p=>solo?p.id===solo:p.on);
function stop(){for(const s of live)try{s.stop()}catch(e){}live=[]}
function sched(){stop();const l=heard();l.forEach(p=>p.e>t&&p.t<t+3&&piece(p));c0=ac.currentTime+.06;t0=t;live=put(ac,l,t,c0,rate)}
async function play(){if(ac.state!=='running')await ac.resume();if(t>=total()-.05)t=0;if(loopOn&&loop&&(t<loop[0]||t>=loop[1]))t=loop[0];playing=true;$('play').textContent='暫停';sched();requestAnimationFrame(tick)}
function pause(){stop();if(!playing)return;playing=false;$('play').textContent='播放';show()}
function tick(){if(!playing)return;t=Math.max(t0,t0+(ac.currentTime-c0-(ac.outputLatency||ac.baseLatency||0))*rate);
  if(loopOn&&loop&&t>=loop[1]){t=loop[0];sched()}else if(t>=total()){t=total();pause()}show();if(playing)requestAnimationFrame(tick)}
let rt;const again=()=>{if(playing){clearTimeout(rt);rt=setTimeout(()=>playing&&sched(),80)}};

/* ---- 畫面 ---- */
function sheet(k){if(k<0||k>=sheets.length||bm.has(k))return;bm.set(k,null);createImageBitmap(sheets[k]).then(b=>{if(!bm.has(k)){b.close();return}bm.set(k,b);shown='';if(!playing)paint(drag?.at??t)})}
function paint(x){if(!sheets.length)return;
  const i=clamp(Math.floor(PL.F.S(Math.floor(x*M.fps+1e-6)/M.fps)*M.fps+1e-3),0,M.frames-1),n=M.cols*M.rows,k=Math.floor(i/n),j=i%n;
  const sub=PL.subs.find(s=>x>=s.a&&x<s.b),key=i+'|'+(sub?sub.text:'');if(key===shown)return;
  sheet(k);sheet(k+1);for(const[q,b]of bm)if(q<k-1||q>k+1){b?.close();bm.delete(q)}
  const b=bm.get(k);if(!b)return;shown=key;g.drawImage(b,j%M.cols*M.fw,Math.floor(j/M.cols)*M.fh,M.fw,M.fh,0,0,M.fw,M.fh);
  if(sub){g.font='600 22px "Noto Serif TC","Songti TC",serif';g.textAlign='center';g.fillStyle='#f4efe6';g.strokeStyle='#000';g.lineWidth=5;g.lineJoin='round';
    sub.text.split('\n').forEach((s,q)=>{g.strokeText(s,180,524+q*30);g.fillText(s,180,524+q*30)})}}
function clock(){$('time').textContent=t.toFixed(2)+'／'+total().toFixed(1)+'秒 第'+Math.min(Math.floor(t*M.fps+1e-6),Math.round(total()*M.fps)-1)+'格'}
function show(){paint(t);clock();mine=Math.round(t*pps);tl.scrollLeft=mine}
const seek=x=>{t=clamp(x,0,total());if(playing)sched();show()};

/* ---- 時間軸 ---- */
function wave(d,c){const cv=d.querySelector('canvas');if(!cv)return;const w=clamp(Math.round(d.offsetWidth),10,1600),h=30,key=[w,c.src,c.v,c.ta,c.tb,c.gap,I.mix.tempo,!!BUF[c.src]].join();if(cv.dataset.k===key)return;cv.dataset.k=key;
  cv.width=w;cv.height=h;const q=cv.getContext('2d');q.fillStyle=c.kind==='voice'?'#1f1d1b':'#fff';const b=BUF[c.src];if(!b)return;const D=Core.dur(c,I.mix),v=Core.speed(c,I.mix);
  for(const p of Core.parts(c,I.mix)){const x0=p.at/D*w,n=p.len/v/D*w;for(let i=0;i<n;i++){const a=Math.floor((p.from+i/n*p.len)*b.sampleRate),e=Math.floor((p.from+(i+1)/n*p.len)*b.sampleRate);let m=0;for(let k=Math.max(a,0);k<e;k+=8)m=Math.max(m,Math.abs(b.data[k]||0));q.fillRect(x0+i,h/2-m*h/2,1,Math.max(m*h,1))}}}
function el(id,kind){if(els[id])return els[id];const d=mk('div','c '+kind);d.dataset.i=id;d.tabIndex=0;d.setAttribute('role','button');if(kind!=='sub'&&kind!=='film')d.append(mk('canvas'));d.append(mk('span'));track.append(d);return els[id]=d}
function draw(){
  track.style.width=total()*pps+'px';const T=track.querySelectorAll('.tick,.n');T.forEach(e=>e.remove());
  const step=pps<12?10:pps<35?5:pps<100?2:1;for(let s=0;s<=total();s+=step){const e=mk('div','tick',s);e.style.left=s*pps+'px';track.prepend(e)}
  for(const n of notes){const e=mk('div','n');e.style.left=n.t*pps+'px';track.append(e)}
  $('range').hidden=!loop;if(loop){$('range').style.left=loop[0]*pps+'px';$('range').style.width=(loop[1]-loop[0])*pps+'px';$('range').style.background=loopOn?'#ffffff66':'#ffffff2b'}
  const seen=new Set();
  I.film.segs.forEach((s,i)=>{const id='f:'+i,d=el(id,'film'),[a,b]=PL.F.out[i];seen.add(id);d.lastChild.textContent=s.n+(s.v!==1?' '+Math.round(s.v*100)+'%':'')+(s.h?' 停'+s.h:'');d.style.cssText=`left:${a*pps}px;width:${(b-a)*pps}px;top:${LANE.film[0]}px`;d.classList.toggle('sel',sel==='film'&&seg===i);d.classList.toggle('trim',sel==='film'&&seg===i&&(b-a)*pps>50)});
  const last={};
  for(const c of Object.values(I).filter(c=>c.seg||c.kind==='sub').sort((a,b)=>span(a)[0]-span(b)[0])){
    if(c.del||c.kind==='sub'&&c.link&&(I[c.of]?.del||!I[c.of]))continue;
    const d=el(c.id,c.kind),[a,b]=span(c);seen.add(c.id);let y=c.kind;
    if(c.kind==='voice'){last.v=(last.v??1)^1;if(last.v)y='voice2'}
    if(c.kind==='sfx'){if((last.s??-9)>a+.01)y='sfx2';else last.s=b}
    d.lastChild.textContent=label(c)||(c.kind==='sub'?'（沒有字）':'');const w=Math.max((b-a)*pps,c.kind==='sub'?18:24);
    d.style.cssText=`left:${a*pps}px;width:${w}px;top:${LANE[y][0]}px;height:${LANE[y][1]}px;line-height:${LANE[y][1]}px`;
    const on=sel===c.id;d.classList.toggle('sel',on);d.classList.toggle('trim',on&&w>50);d.classList.toggle('off',c.kind==='sub'?c.link&&!I[c.of].on:!c.on);d.classList.toggle('free',c.kind==='sub'&&!c.link);d.classList.toggle('hit',!!clash(c));d.setAttribute('aria-pressed',on);wave(d,c)}
  for(const id in els)if(!seen.has(id)){els[id].remove();delete els[id]}}
function clash(c){if(c.kind!=='voice'&&c.kind!=='sub')return 0;const[a,b]=span(c);let m=0;for(const o of Object.values(I)){if(o===c||o.kind!==c.kind||o.del||o.kind==='sub'&&o.link&&(!I[o.of]||I[o.of].del))continue;const[p,q]=span(o),cut=c.kind==='sub'?.12:0;m=Math.max(m,Math.min(b,q)-Math.max(a,p)-cut)}return m>.02?m:0}

/* ---- 改動、復原、存檔 ---- */
const root=()=>'p/'+M.id+'/',diff=id=>{const a=I[id],b=B[id]||{},o={};for(const k in a)if(!eq(a[k],b[k]))o[k]=a[k];return o};
const persist=ids=>{const o=ids.map(id=>{const d=I[id]?diff(id):{};return[root()+'items/'+id,Object.keys(d).length?clone(d):null]});if(store)for(const[p,d]of o)wait[p]=d;o.forEach(q=>save(...q))};   // 先全部登記再送，別台傳回來的舊資料才不會蓋掉還沒送的
const freeze=ids=>Object.fromEntries(ids.map(i=>[i,I[i]?clone(I[i]):null]));
function refresh(){re();if(sel&&sel!=='film'&&(!I[sel]||I[sel].del))sel=null;t=Math.min(t,total());draw();panel();shown='';if(!playing)show();again()}
function commit(before){const ids=Object.keys(before).filter(i=>!eq(before[i],I[i]??null));if(!ids.length)return;undo.push([Object.fromEntries(ids.map(i=>[i,before[i]])),freeze(ids)]);if(undo.length>200)undo.shift();redo=[];persist(ids);refresh();hist()}
function edit(ids,fn){if(!ok())return;const b=freeze([].concat(ids));fn();commit(b)}
const hist=()=>{$('undo').disabled=!undo.length;$('redo').disabled=!redo.length};
function restore(m){for(const i in m)m[i]?I[i]=clone(m[i]):delete I[i];persist(Object.keys(m));refresh();hist()}
$('undo').onclick=()=>{if(!undo.length||!ok())return;const u=undo.pop();redo.push(u);restore(u[0])};
$('redo').onclick=()=>{if(!redo.length||!ok())return;const u=redo.pop();undo.push(u);restore(u[1])};
function save(path,data){if(!store){say('沒有連上，改動不會存',1);return Promise.resolve(false)}
  wait[path]=data;if(busy[path])return busy[path];
  return busy[path]=(async()=>{await 0;say('存檔中');let good=true;
    while(path in wait){const d=wait[path];delete wait[path];for(let k=0;;k++)try{const r=store.doc(path);d===null?await r.delete():await r.set(d);good=true;break}catch(e){good=false;if(k<2&&e?.code==='unavailable'&&!(path in wait)){await new Promise(q=>setTimeout(q,600+600*k));continue}break}}
    delete busy[path];if(!good)say('這次沒存到，再動一下試試',1);else if(!Object.keys(busy).length)say('已存檔');return good})()}
/* 畫面長度變了，後面的聲音跟著畫面走；長的音效（滾動、旋轉）連速度一起跟，尾巴才對得到畫面 */
function retime(fn){if(!ok())return;const list=[...audio(),...Object.values(I).filter(c=>c.kind==='sub'&&!c.link&&!c.del)],b=freeze(['film','mix',...list.map(c=>c.id)]),o=PL.F.out.map(q=>[...q]);fn();re();
  if(follow){const n=PL.F.out,mv=x=>{for(let i=0;i<o.length;i++)if(x<o[i][1]||i===o.length-1){const d=o[i][1]-o[i][0];return n[i][0]+(d?(x-o[i][0])*(n[i][1]-n[i][0])/d:0)}};if(o.length===n.length)for(const c of list){const k=c.kind==='sub'?'ut':'t',d=c.kind==='sfx'?Core.dur(c,I.mix):0,e=c.t+d;if(d>2)c.v=clamp(r2(c.v*d/(mv(e)-mv(c.t))),.5,2);c[k]=r3(mv(c[k]))}}
  commit(b)}

/* ---- 移動、吸附、不重疊 ---- */
const group=c=>rip?[c,...audio().filter(x=>x!==c&&x.t>c.t-.001),...Object.values(I).filter(x=>x.kind==='sub'&&!x.link&&!x.del&&x.ut>c.t-.001)]:[c];
function bounds(c,grp){let lo=0,hi=1e9;if(c.kind==='voice'){const[a,b]=span(c),d=b-a;for(const o of audio()){if(o.kind!=='voice'||grp.includes(o)||o===c)continue;const[p,q]=span(o);if(q<=a+.03)lo=Math.max(lo,q+.02);else if(p>=b-.03)hi=Math.min(hi,p-d-.02)}}return[lo,Math.min(hi,total()-.1)]}
function edges(skip){const s=[t,0,total(),...PL.F.out.map(q=>q[1])];for(const c of[...audio(),...Object.values(I).filter(c=>c.kind==='sub'&&!c.del&&!c.link)])if(!skip.includes(c))s.push(...span(c));return s}
function stick(x,E,off=[0]){if(!snap)return x;let best=8/pps,o=x;for(const e of E)for(const k of off){const d=Math.abs(x+k-e);if(d<best){best=d;o=e-k}}return o}
function moveTo(c,x){const grp=group(c),[lo,hi]=bounds(c,grp);x=r3(lo<=hi?clamp(x,lo,hi):Math.max(x,0));const d=x-c.t;for(const q of grp)q.kind==='sub'?q.ut=r3(q.ut+d):q.t=r3(q.t+d)}
const move=(x,id=sel)=>{const c=I[id];if(!c?.seg||!Number.isFinite(x))return;edit(group(c).map(q=>q.id),()=>moveTo(c,x))};
const room=c=>{const b=BUF[c.src],p=Core.parts({...c,ta:0,tb:0,gap:1},{...I.mix,tempo:1})[0];return{lo:p.from,hi:b?b.duration-p.from-p.len:0,len:p.len}};
const trimA=(c,x)=>{const m=room(c);c.ta=r3(clamp(x,-m.lo,m.len-c.tb-.1))},trimB=(c,x)=>{const m=room(c);c.tb=r3(clamp(x,-m.hi,m.len-c.ta-.1))};
const segLen=(i,L)=>{const s=I.film.segs,b=i<s.length-1?s[i+1].a:M.frames/M.fps;s[i].v=clamp(r3((b-s[i].a)/Math.max(L-s[i].h,.05)/I.mix.film*10000)/10000,.25,4)};

track.addEventListener('pointerdown',e=>{const d=e.target.closest('.c');if(!d||!M)return;const id=d.dataset.i,isF=id.startsWith('f:'),cur=isF?sel==='film'&&seg===+id.slice(2):sel===id;
  if(!cur){if(e.pointerType!=='mouse'||isF)return;select(id)}
  if(!ok())return;const bx=d.getBoundingClientRect(),x=e.clientX-bx.left,w=bx.width,mode=w>50?(x<14?'l':x>w-14?'r':'m'):'m';if(isF&&mode==='m')return;e.preventDefault();
  const c=isF?null:I[id],grp=c?.seg?group(c):[],ids=isF?['film','mix',...audio().map(q=>q.id),...Object.values(I).filter(q=>q.kind==='sub'&&!q.link).map(q=>q.id)]:[id,...grp.map(q=>q.id)];
  drag={id,isF,mode,c,x:e.clientX,p:e.pointerId,before:freeze([...new Set(ids)]),o:c?span(c):PL.F.out[seg].slice(),raw:c?clone(c):null,E:edges(isF?[]:[c,...grp]),out:PL.F.out.map(q=>[...q]),moved:false};d.setPointerCapture(e.pointerId)});
track.addEventListener('pointermove',e=>{if(!drag||e.pointerId!==drag.p)return;const dx=(e.clientX-drag.x)/pps;if(!drag.moved&&Math.abs(dx)*pps<4)return;if(!drag.moved){drag.moved=true;pause()}
  const{c,mode,raw,o,E,before}=drag;for(const i in before)if(before[i]&&i!=='film'&&i!=='mix')Object.assign(I[i],clone(before[i]));
  if(drag.isF){I.film=clone(before.film);const k=mode==='r'?seg:seg-1;if(k<0)return;const edge=drag.out[k][1]+dx;segLen(k,stick(edge,edges([]).filter(x=>Math.abs(x-drag.out[k][1])>.01))-drag.out[k][0]);re();drag.at=PL.F.out[k][1]-.001}
  else if(c.kind==='sub'){const k=c.link?Core.speed(I[c.of],I.mix):1;const x=mode==='r'?stick(o[1]+dx,E):stick(o[0]+dx,E,mode==='m'?[0,o[1]-o[0]]:[0]),s=x-(mode==='r'?o[1]:o[0]);
    if(c.link){if(mode!=='r')c.so=r3(raw.so+Math.max(s,-o[0])*k);if(mode!=='l')c.eo=r3(raw.eo+s*k)}else{if(mode!=='r')c.ut=r3(Math.max(raw.ut+s,0));if(mode==='l')c.ud=r3(Math.max(raw.ud-s,.1));if(mode==='r')c.ud=r3(Math.max(raw.ud+s,.1))}drag.at=span(c)[mode==='r'?1:0]}
  else if(mode==='m'){moveTo(c,stick(o[0]+dx,E,[0,o[1]-o[0]]));drag.at=c.t}
  else{const v=Core.speed(c,I.mix);if(mode==='l'){trimA(c,raw.ta+(stick(o[0]+dx,E)-o[0])*v);c.t=r3(Math.max(raw.t+(c.ta-raw.ta)/v,0));drag.at=c.t}else{trimB(c,raw.tb-(stick(o[1]+dx,E)-o[1])*v);drag.at=span(c)[1]}}
  re();draw();panel();shown='';paint(drag.at)});
let lastDrag=0;
const drop=e=>{if(!drag||e.pointerId!==drag.p)return;const q=drag;drag=null;if(!q.moved)return;lastDrag=Date.now();
  if(q.isF){const v=clone(I.film);I.film=clone(q.before.film);re();retime(()=>{I.film=v})}else commit(q.before)};
track.addEventListener('pointerup',drop);track.addEventListener('pointercancel',drop);
track.addEventListener('click',e=>{if(Date.now()-lastDrag<300)return;const d=e.target.closest('.c');select(d?d.dataset.i:null)});
track.addEventListener('keydown',e=>{const d=e.target.closest('.c');if(d&&e.key==='Enter'){e.preventDefault();select(d.dataset.i)}});
tl.addEventListener('pointerdown',e=>{if(playing&&!e.target.closest('.c'))pause()});
tl.addEventListener('wheel',e=>{if(e.ctrlKey)return;pause();if(!e.deltaX){tl.scrollLeft+=e.deltaY;e.preventDefault()}},{passive:false});
tl.addEventListener('scroll',()=>{if(playing||!M||Math.abs(tl.scrollLeft-mine)<1.5)return;mine=-9;t=clamp(tl.scrollLeft/pps,0,total());paint(t);clock()});
function select(id){if($('one').contains(document.activeElement))document.activeElement.blur();if(id?.startsWith('f:')){seg=+id.slice(2);sel='film'}else sel=id;$('panel').scrollTop=0;draw();panel()}

/* ---- 右邊的設定 ---- */
/* 一個數字欄：名稱、單位、每次加減、怎麼讀、怎麼寫、原本的值 */
const FD=[];
function field(o){const w=mk('div','f'),h=mk('div'),n=mk('span','',o.n+(o.u?'（'+o.u+'）':'')),z=mk('button','','還原'),a=mk('button','','－'),i=mk('input'),b=mk('button','','＋');i.type='text';i.inputMode='decimal';i.setAttribute('aria-label',o.n);a.setAttribute('aria-label',o.n+'減少');b.setAttribute('aria-label',o.n+'增加');z.setAttribute('aria-label',o.n+'還原');
  h.append(n,z);w.append(h,a,i,b);const dp=o.dp??2,f=x=>String(+x.toFixed(dp));
  const set=x=>{if(Number.isFinite(x))o.set(clamp(x,o.min??-1e9,o.max??1e9));up(1)},up=k=>{const v=o.get();if(k||document.activeElement!==i)i.value=f(v);z.hidden=!o.def||Math.abs(o.def()-v)<.5*10**-dp};
  a.onclick=()=>set(o.get()-o.s);b.onclick=()=>set(o.get()+o.s);z.onclick=()=>{o.reset?o.reset():set(o.def());up(1)};i.onchange=()=>set(parseFloat(i.value));i.onkeydown=e=>{if(e.key==='Enter')i.blur();e.stopPropagation()};
  w.up=up;up(1);return w}
const btn=(x,fn,c)=>{const b=mk('button',c||'',x);b.onclick=fn;return b};
let built='';
function panel(){
  const c=sel==='film'?I.film.segs[seg]:I[sel];$('none').hidden=!!c;$('one').hidden=!c;for(const f of FD)f.up();if(!c){built='';return}
  const id=sel,key=sel+(sel==='film'?seg+'/'+I.film.segs.length:[c.seg?.length,c.link,c.on,solo===id,rip,follow].join());
  const W=(k,f)=>edit(id,()=>f(I[id],k)),A=$('acts'),F=$('fields'),Z=$('more');
  if(key!==built){built=key;A.replaceChildren();F.replaceChildren();Z.replaceChildren();$('stext').hidden=c.kind!=='sub';
    const add=o=>F.append(field(o)),b0=B[id];
    if(sel==='film'){const k=seg,S=()=>I.film.segs[k],O=()=>PL.F.out[k];
      A.append(btn('聽這段',()=>{t=Math.max(O()[0]-.5,0);play()},'w'),btn('聲音跟著畫面'+(follow?'：開':'：關'),()=>{follow=!follow;panel()},'w'+(follow?' on':'')));
      add({n:'速度',u:'%',s:5,min:25,max:400,dp:0,get:()=>S().v*100,set:x=>retime(()=>S().v=r3(x/100)),def:()=>100});
      add({n:'長度',u:'秒',s:.1,min:.1,get:()=>O()[1]-O()[0],set:x=>retime(()=>segLen(k,x))});
      add({n:'結尾停住',u:'秒',s:.1,min:0,max:10,get:()=>S().h,set:x=>retime(()=>S().h=r2(x)),def:()=>0});
      if(k)add({n:'開始',u:'秒',s:.1,get:()=>O()[0],set:x=>retime(()=>segLen(k-1,x-PL.F.out[k-1][0]))});
      add({n:'結束',u:'秒',s:.1,get:()=>O()[1],set:x=>retime(()=>segLen(k,x-O()[0]))});
      Z.append(btn('在白線切開',split),btn('併到前一段',()=>{if(k)retimeMerge(k)}),btn('還原這段',()=>retime(()=>{S().v=1;S().h=0})),btn('完成',()=>select(null)))}
    else if(c.kind==='sub'){const q=I[c.of],K=()=>Core.speed(I[c.of],I.mix),s=()=>I[id],T=()=>Core.subT(s(),I);
      if(q)A.append(btn(c.link?'跟旁白連動：開':'跟旁白連動：關',()=>W(0,s=>{if(s.link){const[a,b]=T();s.link=false;s.ut=r3(a);s.ud=r3(b-a)}else{const n=I[s.of],k=K();s.so=r3((s.ut-n.t)*k);s.eo=r3((s.ut+s.ud-.1-n.t-Core.dur(n,I.mix))*k);s.link=true}}),'w'+(c.link?' on':'')),btn('聽這段',()=>{t=Math.max(T()[0]-1,0);play()}),btn('看旁白',()=>select(c.of)));
      add({n:'開始',u:'秒',s:.05,min:0,get:()=>T()[0],set:x=>W(0,s=>{const d=Math.min(x,T()[1]-.1)-T()[0];if(s.link)s.so=r3(s.so+d*K());else{s.ut=r3(s.ut+d);s.ud=r3(s.ud-d)}})});
      add({n:'結束',u:'秒',s:.05,get:()=>T()[1],set:x=>W(0,s=>{const d=Math.max(x,T()[0]+.1)-T()[1];s.link?s.eo=r3(s.eo+d*K()):s.ud=r3(s.ud+d)})});
      add({n:'長度',u:'秒',s:.05,min:.1,get:()=>T()[1]-T()[0],set:x=>W(0,s=>{const d=x-(T()[1]-T()[0]);s.link?s.eo=r3(s.eo+d*K()):s.ud=r3(x)})});
      Z.append(btn('還原這塊',()=>W(0,s=>Object.assign(s,b0?clone(b0):{link:true,so:0,eo:0}))),btn('完成',()=>select(null)))}
    else{const C=()=>I[id],L=()=>Core.dur(C(),I.mix);
      A.append(btn('聽這段',()=>{solo=null;t=Math.max(C().t-1,0);built='';panel();play()},'w'),btn('只播它',()=>{pause();if(ac.state!=='running')ac.resume();const p=PL.clips.filter(q=>q.id===id);live=put(ac,p,p[0].t,ac.currentTime+.06)}),btn('獨聽'+(solo===id?'：開':''),()=>{solo=solo===id?null:id;panel();again()},solo===id?'on':''),btn(c.on?'靜音':'取消靜音',()=>W(0,c=>c.on=!c.on),c.on?'':'on'),btn('後面一起移',()=>{rip=!rip;panel()},rip?'on':''),btn('移到白線',()=>move(t,id)));
      if(c.kind==='voice')A.append(btn('改字幕',()=>select('s'+id)));
      add({n:'開始',u:'秒',s:.1,min:0,get:()=>C().t,set:x=>move(x,id),def:b0&&(()=>b0.t)});
      add({n:'速度',u:'%',s:5,min:50,max:200,dp:0,get:()=>C().v*100,set:x=>W(0,c=>c.v=r3(x/100)),def:()=>(b0?.v??1)*100});
      add({n:'音量',u:'%',s:5,min:0,max:400,dp:0,get:()=>C().vol*100,set:x=>W(0,c=>c.vol=r2(x/100)),def:()=>(b0?.vol??1)*100});
      if(c.seg.length>1)add({n:'中間停頓',u:'%',s:10,min:0,max:300,dp:0,get:()=>C().gap*100,set:x=>W(0,c=>c.gap=r2(x/100)),def:()=>(b0?.gap??1)*100});
      add({n:'長度',u:'秒',s:.1,min:.1,get:L,set:x=>W(0,c=>trimB(c,c.tb-(x-L())*Core.speed(c,I.mix)))});
      add({n:'剪掉前面',u:'秒',s:.05,get:()=>C().ta,set:x=>W(0,c=>trimA(c,x)),def:()=>b0?.ta??0});
      add({n:'剪掉後面',u:'秒',s:.05,get:()=>C().tb,set:x=>W(0,c=>trimB(c,x)),def:()=>b0?.tb??0});
      add({n:'淡入',u:'秒',s:.1,min:0,max:20,get:()=>C().fi,set:x=>W(0,c=>c.fi=r3(x)),def:()=>b0?.fi??.006,dp:3});
      add({n:'淡出',u:'秒',s:.1,min:0,max:20,get:()=>C().fo,set:x=>W(0,c=>c.fo=r3(x)),def:()=>b0?.fo??.03,dp:3});
      Z.append(btn('換聲音檔',()=>pick(id)),btn('刪除',()=>W(0,c=>c.del=true)));if(b0)Z.append(btn('還原這塊',()=>W(0,()=>I[id]=clone(b0))));Z.append(btn('完成',()=>select(null)))}}
  for(const f of F.children)f.up();
  if(c.kind==='sub'&&document.activeElement!==$('stext'))$('stext').value=c.text;
  const[a,b]=sel==='film'?PL.F.out[seg]:span(c),H=$('what');H.firstChild.textContent=sel==='film'?c.n:label(c)||'（沒有字）';H.lastChild.textContent=a.toFixed(2)+'–'+b.toFixed(2)+' 秒';
  const m=sel==='film'?0:clash(c);$('warn').hidden=!m;if(m)$('warn').textContent='跟旁邊那句疊到 '+m.toFixed(2)+' 秒'}
$('stext').onchange=()=>{if(I[sel]?.kind==='sub')edit(sel,()=>I[sel].text=$('stext').value.trim())};
function split(){const s=I.film.segs,x=r3(Math.round(PL.F.S(t)*M.fps)/M.fps),i=s.findLastIndex(q=>q.a<x-1/M.fps/2),e=i<s.length-1?s[i+1].a:M.frames/M.fps;if(i<0||x-s[i].a<.15||e-x<.15){say('白線太靠近段落邊緣，換個位置再切',1);return}
  edit('film',()=>{const n=clone(s[i]);n.a=x;n.n=s[i].n.replace(/（後）$/,'')+'（後）';s[i].h=0;s.splice(i+1,0,n);seg=i+1});select('f:'+seg)}
function retimeMerge(k){const s=I.film.segs;edit(['film',...audio().map(c=>c.id)],()=>{const o=PL.F.out[k][1]-PL.F.out[k-1][0],h=s[k].h+s[k-1].h;s.splice(k,1);seg=k-1;s[seg].h=h;segLen(seg,o)});select('f:'+seg)}

/* ---- 沒選東西時：整體 ---- */
function globals(){
  FD.push(field({n:'整支動畫',u:'%',s:5,min:50,max:200,dp:0,get:()=>I.mix.film*100,set:x=>retime(()=>I.mix.film=r2(x/100)),def:()=>100}),field({n:'整條旁白',u:'%',s:5,min:60,max:160,dp:0,get:()=>I.mix.tempo*100,set:x=>edit('mix',()=>I.mix.tempo=r2(x/100)),def:()=>100}));$('global').append(...FD);
  const j=field({n:'跳到',u:'秒',s:1,min:0,get:()=>t,set:x=>{pause();seek(x)}}),k=field({n:'講話時音樂變小',u:'dB',s:1,min:0,max:30,dp:0,get:()=>I.mix.db,set:x=>edit('mix',()=>I.mix.db=x),def:()=>B.mix.db}),d=btn('',()=>edit('mix',()=>I.mix.duck=!I.mix.duck),'w'),r=mk('div','row');r.append(d);
  d.up=()=>{d.textContent='講話時自動壓低音樂：'+(I.mix.duck?'開':'關');d.classList.toggle('on',I.mix.duck)};d.up();$('look').append(j);$('duck').append(r,k);FD.push(j,k,d)}
$('la').onclick=()=>{const e=loop?.[1];loop=[r2(t),e>t+.2?e:Math.min(t+3,total())];loopOn=true;lp()};
$('lb2').onclick=()=>{const a=loop?.[0];loop=[a<t-.2?a:Math.max(t-3,0),r2(t)];loopOn=true;lp()};
$('lo').onclick=()=>{if(!loop)loop=[r2(t),Math.min(t+3,total())];loopOn=!loopOn;lp()};
const lp=()=>{$('lo').textContent='循環播放：'+(loopOn?'開 '+loop.map(x=>x.toFixed(1)).join('–')+' 秒':'關');$('lo').classList.toggle('on',loopOn);draw()};
$('rate').onchange=()=>{rate=+$('rate').value;if(playing)sched()};
$('play').onclick=()=>playing?pause():play();$('home').onclick=()=>{seek(loopOn&&loop?loop[0]:0)};
const frame=d=>{pause();seek((Math.floor(t*M.fps+1e-6)+d)/M.fps+1e-4)};$('fb').onclick=()=>frame(-1);$('ff').onclick=()=>frame(1);
const zoom=k=>{pps=clamp(pps*k,6,400);draw();show()};$('zi').onclick=()=>zoom(1.5);$('zo').onclick=()=>zoom(1/1.5);
$('snap').onclick=()=>{snap=!snap;$('snap').classList.toggle('on',snap);$('snap').setAttribute('aria-pressed',snap)};
$('addn').onclick=()=>{const s=$('memo').value.trim();if(!s||!ok())return;save('notes/n'+Date.now(),{t:r2(t),text:s,by:'user',project:M.id});$('memo').value=''};
const rows=(box,list,f)=>$(box).replaceChildren(...list.map(n=>{const d=mk('div');d.append(...f(n));return d}));
const listNotes=()=>rows('notes',notes,n=>[btn((+n.t).toFixed(1)+' 秒',()=>{pause();seek(+n.t)}),mk('span','',(n.by==='claude'?'Claude：':'')+n.text),btn('刪除',()=>save('notes/'+n.id,null))]);
/* 版本 */
const all=()=>{const o={};for(const i in I){const d=diff(i);if(Object.keys(d).length)o[i]=clone(d)}return o};
function load(o){if(!ok())return;const ids=[...new Set([...Object.keys(I),...Object.keys(B),...Object.keys(o)])],b=freeze(ids);for(const i of ids){if(!B[i]&&!o[i]){delete I[i];continue}I[i]={...clone(B[i]||{}),...clone(o[i]||{})}}sel=null;seg=0;fetchMedia().then(()=>{commit(b);refresh()})}
const listVers=()=>rows('vers',[{id:'',name:'原本的版本',items:{}},...vers],v=>[mk('span','',v.name),btn('載入',()=>load(v.items)),...(v.id?[btn('刪除',()=>save(root()+'versions/'+v.id,null))]:[])]);
$('vsave').onclick=()=>{if(!ok())return;const d=new Date(),n=$('vname').value.trim()||(d.getMonth()+1)+'/'+d.getDate()+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');save(root()+'versions/v'+Date.now(),{name:n,at:Date.now(),items:all()});$('vname').value=''};
/* 輸出 */
const expText=()=>{$('expt').textContent=!lastExp?'':eq(lastExp.items,all())?'已送出，跟現在的設定一樣。':'上次送出之後你又改過，要做影片前再按一次。'};
$('exp').onclick=async()=>{if(!ok())return;const o={at:Date.now(),items:all(),plan:Core.bake(I,M)};if(await save(root()+'exports/latest',o)){lastExp=o;expText()}else $('expt').textContent='沒有送出，等一下再按一次。'};
/* 自己的聲音檔：切成小塊存在資料庫 */
let forId=null;const pick=id=>{forId=id;$('file').value='';$('file').click()};$('add').onclick=()=>ok()&&pick(null);
$('file').onchange=async()=>{const f=$('file').files[0],id=forId;if(!f||!ok())return;if(f.size>4e6){say('檔案超過 4 MB，先轉成 MP3',1);return}
  try{say('讀取聲音');const raw=new Uint8Array(await f.arrayBuffer()),b=await dec(raw.slice().buffer),src='m'+Date.now(),N=150000,n=Math.ceil(raw.length/N);BUF[src]=b;
    for(let i=0;i<n;i++){const p=raw.subarray(i*N,(i+1)*N);let s='';for(let k=0;k<p.length;k+=8192)s+=String.fromCharCode(...p.subarray(k,k+8192));say('存聲音 '+(i+1)+'／'+n);if(!await save(root()+'media/'+src+'_'+i,{src,i,n,name:f.name,b64:btoa(s)}))throw 0}
    const name=f.name.replace(/\.\w+$/,''),full={src,seg:[[0,r3(b.duration)]],ta:0,tb:0,gap:1,name};
    if(id&&I[id])edit(id,()=>Object.assign(I[id],full));
    else{const k='u'+Date.now(),kind=$('kind').value,ids=kind==='voice'?[k,'s'+k]:[k];edit(ids,()=>{I[k]={id:k,kind,...full,t:r2(t),v:1,vol:kind==='music'?.5:1,fi:kind==='music'?.5:.006,fo:kind==='music'?1:.03,on:true};if(kind==='voice')I['s'+k]={id:'s'+k,kind:'sub',of:k,text:name,link:true,so:0,eo:0,ut:0,ud:0}});select(k)}
    cut.clear();draw()}catch(e){say('這個聲音檔讀不了或沒存到，換 MP3 或 WAV 試試',1)}};
async function fetchMedia(){for(const src of new Set(audio().map(c=>c.src)))if(!BUF[src]&&/^m\d+$/.test(src)&&store)try{const a=await store.doc(root()+'media/'+src+'_0').get();if(!a.exists)continue;const d=a.data(),ps=[d.b64];for(let i=1;i<d.n;i++)ps.push((await store.doc(root()+'media/'+src+'_'+i).get()).data().b64);
    const s=ps.map(atob).join(''),u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);BUF[src]=await dec(u.buffer)}catch(e){say('有一個加進來的聲音沒讀到',1)}}

addEventListener('keydown',e=>{if(/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||!M)return;const z=e.ctrlKey||e.metaKey;
  if(e.key===' '){if(e.target.tagName==='BUTTON'||e.target.tagName==='SUMMARY')return;e.preventDefault();$('play').click()}
  else if(z&&e.key.toLowerCase()==='z'){e.preventDefault();$(e.shiftKey?'redo':'undo').click()}else if(z&&e.key==='y'){e.preventDefault();$('redo').click()}
  else if(e.key==='Escape')select(null);
  else if(/^Arrow(Left|Right)$/.test(e.key)){e.preventDefault();const d=e.key==='ArrowLeft'?-1:1;I[sel]?.seg&&!e.altKey?move(I[sel].t+d*(e.shiftKey?.5:.05)):frame(d*(e.shiftKey?10:1))}});
document.addEventListener('visibilitychange',()=>document.hidden&&pause());

/* ---- 載入 ---- */
const get=async(u,k)=>{for(let i=0;;i++)try{const r=await fetch(u);if(!r.ok)throw 0;return await r[k]()}catch(e){if(i>1)throw e;await new Promise(q=>setTimeout(q,700))}};
const dec=async b=>{const a=await new Promise((y,n)=>ac.decodeAudioData(b,y,n)),x=new Float32Array(a.length);for(let c=0;c<a.numberOfChannels;c++){const q=a.getChannelData(c);for(let i=0;i<x.length;i++)x[i]+=q[i]/a.numberOfChannels}return{data:x,sampleRate:a.sampleRate,duration:a.duration}};
async function start(keep){
  M=await get('project.json','json');$('ttl').textContent=M.title;B={film:{segs:M.film},mix:{film:1,tempo:1,duck:true,db:10}};for(const i of M.items)B[i.id]=i;I=clone(B);re();
  for(const[k,n]of NAME){const b=mk('b','',n);b.style.top=LANE[k][0]+(k==='voice'?26:k==='sfx'?18:2)+'px';$('names').append(b)}
  const nS=Math.ceil(M.frames/(M.cols*M.rows)),A=Object.entries(M.media),tmp=[];let got=0;const hit=()=>{$('lb').style.width=++got/(nS+A.length)*100+'%'};
  const q=[...Array(nS).keys()].map(i=>async()=>{tmp[i]=await get('img/s'+String(i).padStart(2,'0')+'.jpg','blob');hit()}).concat(A.map(([k,f])=>async()=>{BUF[k]=await dec(await get('snd/'+f,'arrayBuffer'));hit()}));
  await Promise.all([1,2,3,4,5].map(async()=>{while(q.length)await q.shift()()}));
  sheets.push(...tmp);$('lt').textContent='讀取你存的位置';globals();await new Promise(r=>{opened=r;connect()});await fetchMedia();
  $('load').remove();$('play').disabled=false;if(keep.t)t=Math.min(keep.t,total());if(keep.m)$('memo').value=keep.m;listVers();refresh()}
async function connect(){
  const lost=m=>{store=null;ready=true;say(m,1);opened()},slow=setTimeout(()=>ready||say('存檔讀得比較慢，還在試',1),10000);
  try{store=await window.claude?.use('db')||null}catch(e){store=null}
  if(!store){clearTimeout(slow);lost('沒有連上，改動不會存');return}
  store.collection(root()+'items').onSnapshot(s=>{const have={};s.docs.forEach(d=>have[d.id]=d.data());let ch=false;
    for(const i of new Set([...Object.keys(I),...Object.keys(have)])){const p=root()+'items/'+i;if(p in wait||p in busy||drag&&i in drag.before)continue;const n=B[i]||have[i]?{...clone(B[i]||{}),...clone(have[i]||{})}:null;if(eq(n,I[i]??null))continue;let same=n&&I[i]&&Object.keys({...n,...I[i]}).every(k=>eq(n[k],I[i][k]));if(same)continue;n?I[i]=n:delete I[i];ch=true}
    if(ch){re();if(ready)fetchMedia().then(refresh)}
    if(!s.metadata.fromCache&&!ready){ready=true;clearTimeout(slow);say('已連上，會自動存檔');opened()}expText()},()=>lost('連線斷了，重新打開網頁再改'));
  store.collection('notes').onSnapshot(s=>{notes=s.docs.map(d=>({id:d.id,...d.data()})).filter(n=>!n.project||n.project===M.id).sort((a,b)=>a.t-b.t);listNotes();draw()},()=>{});
  store.collection(root()+'versions').onSnapshot(s=>{vers=s.docs.map(d=>({id:d.id,...d.data()})).sort((a,b)=>b.at-a.at);listVers()},()=>{});
  store.doc(root()+'exports/latest').onSnapshot(s=>{lastExp=s.exists?s.data():null;expText()},()=>{})}
/* 測試和自動輸出用：現在的時間表 */
window.editorPlan=()=>Core.bake(I,M);window.editorMix=async()=>{const o=new OfflineAudioContext(1,Math.round(total()*48000),48000);put(o,PL.clips.filter(p=>p.on),0,0);return(await o.startRendering()).getChannelData(0)};
const hot=window.claude?.hot;hot?.snapshot(()=>({t,m:$('memo').value}));
const go=d=>start(d||{}).catch(e=>{$('lt').textContent='載入失敗，請重新打開這個網頁';console.error(e)});
hot?.ready?hot.ready(go):go(hot?.data);
}
