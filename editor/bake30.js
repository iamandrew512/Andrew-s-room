/* 正式版用：存檔備份（bake.js 的第三個檔）→ 每秒 N 格，每一格演原片第幾秒（不取整）。node bake30.js 備份.json 輸出.json 30 */
const fs=require('fs'),C=require('./core.js'),P=require('./project.json'),[,,src,out,fps]=process.argv,d=JSON.parse(fs.readFileSync(src));
const I={film:{segs:P.film},mix:{film:1,tempo:1,duck:true,db:10}};for(const i of P.items)I[i.id]=i;for(const k in d)I[k]={...(I[k]||{}),...d[k]};
const p=C.plan(I,P),b=C.bake(I,P);b.fps=+fps;b.src=Array.from({length:Math.round(p.total*fps)},(_,i)=>Math.round(p.F.S(i/fps)*1e5)/1e5);fs.writeFileSync(out,JSON.stringify(b));console.log(b.src.length,'frames',b.total);
