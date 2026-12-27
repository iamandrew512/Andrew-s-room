/* 剪接台的計算：時間表、變速不變調。沒有畫面、沒有存檔，預覽和輸出都用這裡算出來的同一份 plan()。 */
const Core=(()=>{
const r3=x=>Math.round(x*1000)/1000,clamp=(x,a,b)=>Math.min(Math.max(x,a),b);
const P0=.04,P1=.06;                                     // 旁白每段頭尾多留一點，字才不會被切到

/* 動畫：每段 {a 原片起點, v 速度, h 結尾停格秒}。回傳影片時間 ↔ 原片時間。
   沒改的段落完全不動；改過的段落在交界處慢慢變速，位置永遠連續，不會跳。 */
function film(segs,end,G=1){
  const n=segs.length,ps=[],out=[];let t=0;
  const v=segs.map(s=>s.v*G),b=i=>i<n-1?segs[i+1].a:end,same=i=>segs[i].v===1&&!segs[i].h;
  const joint=i=>i<=0||i>=n?v[clamp(i,0,n-1)]:same(i-1)||same(i)?(same(i)?v[i]:v[i-1]):2*v[i-1]*v[i]/(v[i-1]+v[i]);
  for(let i=0;i<n;i++){
    const A=segs[i].a,B=b(i),h=segs[i].h,d=(B-A)/v[i],ease=h?Math.min(.3,h):0,back=h?Math.min(ease*joint(i+1)/3,(B-A)*.3):0;
    const push=(d,s0,s1,m0,m1)=>{if(d<=0)return;const k=3*(s1-s0)/d;ps.push([t,t+d,s0,s1,Math.min(m0,k),Math.min(m1,k)]);t+=d};
    const t0=t;push(d,A,B-back,same(i)?v[i]:joint(i),h?0:same(i)?v[i]:joint(i+1));
    if(h){push(h-ease,B-back,B-back,0,0);push(ease,B-back,B,0,joint(i+1))}
    out.push([t0,t])}
  const S=x=>{x=clamp(x,0,t);let p=ps.find(p=>x<=p[1])||ps.at(-1);const[a,b,s0,s1,m0,m1]=p,d=b-a,u=(x-a)/d,w=u*u,q=w*u;
    if(Math.abs(m0*d-(s1-s0))<1e-9&&Math.abs(m1*d-(s1-s0))<1e-9)return s0+(s1-s0)*u;
    return (2*q-3*w+1)*s0+(q-2*w+u)*d*m0+(3*w-2*q)*s1+(q-w)*d*m1};
  return{total:t,S,out}}

const speed=(c,mix)=>c.v*(c.kind==='voice'?mix.tempo:1);
/* 一個聲音方塊 → 幾段 {src, from 檔內起點, len 檔內長度, at 相對方塊開頭} */
function parts(c,mix){
  const v=speed(c,mix),s=c.seg.map(q=>[...q]),p0=c.kind==='voice'?P0:0,p1=c.kind==='voice'?P1:0,out=[];
  const lo=s[0][0]-Math.min(p0,s[0][0])+c.ta,hi=s.at(-1)[1]+p1-c.tb;
  if(c.gap===1||s.length<2)return[{src:c.src,from:lo,len:Math.max(hi-lo,.02),at:0}];
  let at=0,last=null;
  for(const[i,[a,z]]of s.entries()){const f=Math.max(i?a-p0:lo,lo),e=Math.min(z+p1,hi);
    if(e-f<.02){last=null;continue}
    if(last!==null)at+=Math.max((a-last)*c.gap-p0,0)/v;
    out.push({src:c.src,from:f,len:e-f,at});at+=(z-f)/v;last=z}
  return out.length?out:[{src:c.src,from:lo,len:.02,at:0}]}
const dur=(c,mix)=>{const p=parts(c,mix).at(-1);return p.at+p.len/speed(c,mix)};
const subT=(s,I)=>{if(!s.link)return[s.ut,s.ut+s.ud];const c=I[s.of],m=I.mix,k=1/speed(c,m),a=c.t+s.so*k;return[a,Math.max(c.t+dur(c,m)+.1+s.eo*k,a+.1)]};

const at=(P,x)=>{if(x<=P[0][0])return P[0][1];for(let i=1;i<P.length;i++)if(x<=P[i][0]){const[a,p]=P[i-1],[b,q]=P[i];return b===a?q:p+(q-p)*(x-a)/(b-a)}return P.at(-1)[1]};
/* 整份時間表：輸出就照這份做 */
function plan(I,M){
  const m=I.mix,F=film(I.film.segs,M.frames/M.fps,m.film),total=Math.round(F.total*M.fps)/M.fps,alive=c=>!c.del,A=Object.values(I).filter(c=>c.seg&&alive(c)),clips=[];
  const talk=[];for(const c of A.filter(c=>c.kind==='voice'&&c.on).sort((a,b)=>a.t-b.t)){const a=c.t,b=c.t+dur(c,m);if(talk.length&&a-talk.at(-1)[1]<.8)talk.at(-1)[1]=Math.max(b,talk.at(-1)[1]);else talk.push([a,b])}
  const g=10**(-m.db/20),duck=[[-1,1]];for(const[a,b]of talk)duck.push([a-.25,1],[a,g],[b,g],[b+.4,1]);
  for(const c of A){const v=speed(c,m),ps=parts(c,m);ps.forEach((p,i)=>{
    const t=c.t+p.at,l=p.len/v,e=t+l;let a=i?.006:c.fi,z=i<ps.length-1?.03:c.fo;const k=Math.min(1,l/(a+z||1));a=Math.max(a*k,.001);z=Math.max(z*k,.001);
    let env=[[t,0],[t+a,c.vol],[Math.max(e-z,t+a),c.vol],[e,0]];
    if(c.kind==='music'&&m.duck){const xs=[...env.map(q=>q[0]),...duck.map(q=>q[0]).filter(x=>x>t&&x<e)].sort((x,y)=>x-y),old=env;env=xs.map(x=>[x,at(old,x)*at(duck,x)])}
    clips.push({id:c.id,src:p.src,from:p.from,len:p.len,v,t,e,on:c.on,env})})}
  const subs=Object.values(I).filter(s=>s.kind==='sub'&&alive(s)&&s.text.trim()&&(!s.link||alive(I[s.of])&&I[s.of].on)).map(s=>{const[a,b]=subT(s,I);return{id:s.id,a,b,text:s.text}}).sort((x,y)=>x.a-y.a);
  return{total,F,clips,subs}}
/* 送出去的那份：純數字 */
function bake(I,M){const p=plan(I,M),n=Math.round(p.total*M.fps);
  return{project:M.id,fps:M.fps,total:r3(p.total),
    src:Array.from({length:n},(_,i)=>r3(p.F.S(i/M.fps))),                // 每一格演原片的第幾秒
    clips:p.clips.filter(c=>c.on).map(c=>({...c,on:undefined,from:r3(c.from),len:r3(c.len),t:r3(c.t),e:r3(c.e),env:c.env.map(q=>q.map(r3))})).map(c=>JSON.parse(JSON.stringify(c))),
    subs:p.subs.map(s=>({...s,a:r3(s.a),b:r3(s.b)}))}}

/* 變速不變調（WSOLA）：一小片一小片重疊接起來，每片挑波形最接得上的位置 */
function stretch(x,v,sr){
  if(Math.abs(v-1)<1e-6)return x;
  const N=2*Math.round(sr*.02),H=N/2,R=Math.round(sr*.008),L=Math.max(Math.round(x.length/v),1),y=new Float32Array(L+N),w=new Float32Array(N);
  for(let i=0;i<N;i++)w[i]=.5-.5*Math.cos(2*Math.PI*i/N);
  let prev=0;
  for(let k=0;k*H<L;k++){const ideal=Math.round(k*H*v);let p=ideal;
    if(k){const want=prev+H;let best=-1e9;for(let o=-R;o<=R;o+=4){const q=ideal+o;if(q<0||q+H>=x.length)continue;let s=0,e=1e-9;for(let i=0;i<H;i+=6){const b=x[q+i];s+=(x[want+i]||0)*b;e+=b*b}s/=Math.sqrt(e);if(s>best){best=s;p=q}}}
    for(let i=0;i<N;i++){const s=x[p+i]||0;y[k*H+i]+=s*(k||i>=H?w[i]:1)}prev=p}
  return y.slice(0,L)}
return{film,speed,parts,dur,subT,plan,bake,stretch,at,clamp,P0,P1}})();
if(typeof module!=='undefined')module.exports=Core;
