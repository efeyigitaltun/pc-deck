const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
async function run(){
 const node=()=>({textContent:'',innerHTML:'',dataset:{},children:[],replaceChildren(){this.children=[];},append(...items){this.children.push(...items);},setAttribute(){}});
 const scope={window:{},document:{createElement:node},Date,console};vm.runInNewContext(fs.readFileSync('frontend/device-batteries.js','utf8'),scope);
 const {status,render,create}=scope.window.PcDeckBatteries;
 assert.equal(status({percent:0}),'0%');assert.equal(status({percent:null,level:'low'}),'Düşük');assert.equal(status({percent:null}),'Pil bilgisi sunulmuyor');
 const list=node();render(list,{devices:[{name:'<img src=x>',kind:'mouse',percent:15,connected:true,connection:'Bluetooth'}]});
 assert.equal(list.children[0].children[1].children[0].textContent,'<img src=x>');assert.equal(list.children[0].dataset.low,'true');
 render(list,{devices:[{name:'Paired only',connected:false},{name:'Unknown',connected:null},{name:'Live',connected:true}]});
 assert.equal(list.children.length,1,'UI must also exclude disconnected and unverified entries');
 let state={connected:true,visibleMedia:true,baseUrl:'one',generation:1},resolve;
 const label=node(),ui=create({context:()=>state,enabled:()=>true,list,status:label,request:()=>new Promise(done=>resolve=done)});
 const pending=ui.refresh();state={...state,baseUrl:'two',generation:2};resolve({devices:[{name:'Old PC'}]});await pending;assert.notEqual(list.children[0]?.children[1]?.children[0]?.textContent,'Old PC');
 state.connected=false;await ui.refresh();assert.equal(list.children.length,0);
 const snapshots=[{available:true,devices:[{name:'Headset',connected:true}]},{available:true,devices:[{name:'Headset',connected:false}]}],paths=[];
 const refreshed=create({context:()=>({connected:true,visibleMedia:true,baseUrl:'pc',generation:1}),enabled:()=>true,list,status:label,request:async path=>{paths.push(path);return snapshots.shift();}});
 await refreshed.refresh(true);assert.equal(list.children.length,1);
 await refreshed.refresh(true);assert.equal(list.children.length,0,'disconnected device must be removed on refresh');
 assert.equal(paths[0],'/api/widgets/batteries?refresh=true','manual refresh bypasses connection cache');
 assert.equal(label.textContent,'Bağlı cihaz bulunamadı.');
 console.log('Device batteries: real zero, coarse levels, safe names and stale PC clearing passed');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
