const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const context=vm.createContext({self:{addEventListener(){}},Response});
vm.runInContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/sw.js'),'utf8'),context);
(async()=>{
 const make=()=>new Response(new Uint8Array([0,1,2,3,4,5]));
 const range=await context.sceneRange(make(),'bytes=2-4');assert.equal(range.status,206);assert.equal(range.headers.get('Content-Range'),'bytes 2-4/6');assert.deepEqual([...new Uint8Array(await range.arrayBuffer())],[2,3,4]);
 assert.deepEqual([...new Uint8Array(await (await context.sceneRange(make(),'bytes=-2')).arrayBuffer())],[4,5]);
 assert.equal((await context.sceneRange(make(),'bytes=10-')).status,416);
 assert.equal((await context.sceneRange(make(),'bytes=0-')).headers.get('Content-Length'),'6');
 console.log('Offline scene video byte ranges passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
