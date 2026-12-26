// Simulate the mod's parser against the live service (values decoded from PNG sizes via HTTP).
const http=require('http');const fs=require('fs');
const src=fs.readFileSync(process.argv[2],'utf8');
const m=src.match(/function d2ptParse\(v\) \{[\s\S]*?\n\}\n/); eval(m[0]);
function get(i){return new Promise(r=>http.get(`http://127.0.0.1:27120/p.png?k=v2&hero=${process.argv[3]||"npc_dota_hero_antimage"}&pos=auto&i=${i}&n=sim`,res=>{let b=[];res.on('data',c=>b.push(c));res.on('end',()=>{const B=Buffer.concat(b);const w=B.readUInt32BE(16),h=B.readUInt32BE(20);r((w-1)+100*(h-1))})}))}
(async()=>{let n=await get(0);for(let t=0;n<=0&&t<20;t++){await new Promise(r=>setTimeout(r,1000));n=await get(0)}
const v=[];for(let i=1;i<=n;i++)v.push(await get(i));const d=d2ptParse(v);
console.log(n, JSON.stringify(d).slice(0,700));})();
