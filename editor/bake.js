/* 使用者沒按「送出輸出設定」時用：把資料庫 p/<集>/items 的清單（db_list as_file，一行一筆）算成時間表。node bake.js 清單 輸出.json [存檔備份.json] */
const fs=require('fs'),C=require('./core.js'),P=require('./project.json'),[,,src,out,bak]=process.argv;
const d={};for(const l of fs.readFileSync(src,'utf8').split('\n')){const i=l.indexOf('{"');if(i<0)continue;const o=JSON.parse(l.slice(l.indexOf('{')));if(o.id&&o.data)d[o.id]=o.data}
const I={film:{segs:P.film},mix:{film:1,tempo:1,duck:true,db:10}};for(const i of P.items)I[i.id]=i;for(const k in d)I[k]={...(I[k]||{}),...d[k]};
const p=C.bake(I,P);fs.writeFileSync(out,JSON.stringify(p));if(bak)fs.writeFileSync(bak,JSON.stringify(d,null,1));console.log(Object.keys(d).length,'items',p.total,'s',p.clips.length,'clips',p.subs.length,'subs');
