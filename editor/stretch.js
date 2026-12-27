/* 輸出用：跟預覽同一個變速（core.js 的 stretch）。node stretch.js 速度 取樣率 < f32le > f32le */
const ch=[];process.stdin.on('data',d=>ch.push(d)).on('end',()=>{const b=Buffer.concat(ch),x=new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+b.length)),y=require('./core.js').stretch(x,+process.argv[2],+process.argv[3]);process.stdout.write(Buffer.from(y.buffer,y.byteOffset,y.byteLength))});
