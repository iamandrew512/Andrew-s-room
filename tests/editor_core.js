const C=require('../editor/core.js'),P=require('../editor/project.json'),A=require('assert');
const I=()=>{const o={film:{segs:P.film.map(x=>({...x}))},mix:{film:1,tempo:1,duck:true,db:10}};for(const i of P.items)o[i.id]={...i};return o};
let i=I(),p=C.plan(i,P);A.equal(p.total,58);for(let k=0;k<696;k++)A(Math.floor(p.F.S(k/12)*12+1e-6)===k,k);
console.log('identity ok; clips',p.clips.length,'subs',p.subs.length,'v01',p.clips[0]);
for(const[name,f]of Object.entries({slow:i=>i.film.segs[7].v=.5,fast:i=>i.film.segs[4].v=2,hold:i=>i.film.segs[3].h=1,holdshort:i=>i.film.segs[3].h=.1,vslow:i=>i.film.segs[5].v=.25,all:i=>i.mix.film=.8,mix:i=>{i.film.segs[4].v=.5;i.film.segs[5].v=2;i.film.segs[5].h=.5}})){
 i=I();f(i);p=C.plan(i,P);let prev=-1,mx=0,pv=null,jerk=0;for(let t=0;t<=p.F.total;t+=.01){const s=p.F.S(t);A(s>=prev-1e-9,name+' back at '+t);if(prev>=0){const d=(s-prev)/.01;mx=Math.max(mx,d);if(pv!=null)jerk=Math.max(jerk,Math.abs(d-pv));pv=d}prev=s}
 A(Math.abs(prev-58)<.02);console.log(name,'total',p.F.total.toFixed(2),'max speed',mx.toFixed(2),'biggest speed step',jerk.toFixed(2))}
i=I();const s0=C.subT(i.sv07,i),d0=C.dur(i.v07,i.mix);i.v07.t+=1;const s1=C.subT(i.sv07,i);A(Math.abs(s1[0]-s0[0]-1)<1e-9&&Math.abs(s1[1]-s0[1]-1)<1e-9);
i.v07.v=1.25;const s2=C.subT(i.sv07,i);A(Math.abs((s2[1]-s2[0]-.1)*1.25-(s0[1]-s0[0]-.1))<1e-6);i.sv07.link=false;i.sv07.ut=5;i.sv07.ud=2;A.deepEqual(C.subT(i.sv07,i),[5,7]);console.log('subs ok');
i=I();i.v07.gap=.5;console.log('gap',d0.toFixed(2),C.dur(i.v07,i.mix).toFixed(2));i.v07.ta=2;A.equal(C.parts(i.v07,i.mix).length,1);
i.m={id:'m',kind:'music',seg:[[0,60]],src:'x',t:0,ta:0,tb:0,v:1,vol:.5,fi:2,fo:2,on:true,gap:1};p=C.plan(i,P);const e=p.clips.find(c=>c.id==='m').env;console.log('duck',C.at(e,1.76).toFixed(3),C.at(e,2.5).toFixed(3),C.at(e,24.9).toFixed(3));
const sr=32000,x=Float32Array.from({length:sr*2},(_,k)=>Math.sin(2*Math.PI*200*k/sr));for(const v of[.7,1.3]){const y=C.stretch(x,v,sr);let z=0,m=0;for(let k=1600;k<y.length-1600;k++){if(y[k-1]<0&&y[k]>=0)z++;m=Math.max(m,Math.abs(y[k]))}console.log('stretch',v,(y.length/sr).toFixed(2),'s pitch',(z/((y.length-3200)/sr)).toFixed(0),'Hz peak',m.toFixed(2))}
console.log('bake bytes',JSON.stringify(C.bake(I(),P)).length);
