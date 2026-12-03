const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const sandbox = vm.createContext({window:{},console});
vm.runInContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/widgets.js'),'utf8'), sandbox);
const {normalizePrefs,createTimer,weatherPresentation} = sandbox.window.PcDeckWidgets;
const prefs=normalizePrefs({media:false,weather:true,unknown:true});
assert.equal(prefs.media,false);assert.equal(prefs.weather,true);assert.equal(prefs.clock,true);assert.equal(prefs.unknown,undefined);
const timer=createTimer({focus:1,short:2,long:3,cycles:2});
timer.start(1000);timer.tick(31000);assert.equal(timer.state.remaining,30000);
timer.pause(31000);timer.tick(90000);assert.equal(timer.state.remaining,30000);
timer.start(100000);assert.equal(timer.tick(130001),true);assert.equal(timer.tick(140000),false);assert.equal(timer.state.awaiting,true);
timer.next();assert.equal(timer.state.phase,'short');assert.equal(timer.state.remaining,120000);
timer.next();assert.equal(timer.state.phase,'focus');timer.next();assert.equal(timer.state.phase,'long');
const recovered=createTimer({focus:25},JSON.parse(JSON.stringify({phase:'focus',remaining:60000,running:true,deadline:5000,completed:0,awaiting:false})));
assert.equal(recovered.tick(10000),true);assert.equal(recovered.state.running,false);
const invalid=createTimer({focus:999,short:-1,long:NaN,cycles:99},{phase:'bad',remaining:'bad'});
assert.equal(invalid.config.focus,120);assert.equal(invalid.config.short,1);assert.equal(invalid.config.long,15);assert.equal(invalid.state.phase,'focus');
assert.equal(weatherPresentation(95,true).kind,'storm');assert.equal(weatherPresentation(0,false).kind,'night');assert.equal(weatherPresentation(73,true).kind,'snow');
console.log('Widgets: preference validation, timestamp pause/resume/reload, single completion, cycles and weather mapping passed');

async function weatherUiRegression() {
  const nodes=new Map();
  function makeNode(){return {textContent:'',value:'',hidden:false,dataset:{},style:{setProperty(){}},children:[],events:{},addEventListener(name,callback){this.events[name]=callback;},async emit(name){return this.events[name]?.({preventDefault(){}});},replaceChildren(){this.children=[];},append(value){this.children.push(value);},removeAttribute(){}};}
  function node(id){if(!nodes.has(id))nodes.set(id,makeNode());return nodes.get(id);}
  let now=Date.now(),cityName='Van',fail=false;
  const saved=new Map([['pcdeck.widgets.v1',JSON.stringify({weather:true})]]);
  const state={connected:true,visibleMedia:true,generation:1,baseUrl:'test'};
  const scope=vm.createContext({window:{setInterval(){}},document:{querySelector:node,querySelectorAll:()=>[],createElement:makeNode,addEventListener(){}},navigator:{},localStorage:{getItem:key=>saved.get(key),setItem:(key,value)=>saved.set(key,value)},Date:class extends Date{static now(){return now;}},URL,URLSearchParams,console});
  vm.runInContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/widgets.js'),'utf8'),scope);
  const ui=scope.window.PcDeckWidgets.create({context:()=>state,toast(){},artwork(){},request:async path=>{
    if(path.startsWith('/api/widgets/cities'))return {results:[{name:cityName,latitude:38,longitude:43}]};
    if(fail)throw Error('Çevrimdışı');
    return {current:{temperature_2m:12,weather_code:61,is_day:1},updated_at:now/1000};
  }});
  const flush=async()=>{for(let i=0;i<15;i++)await Promise.resolve();};
  node('#weather-search').value='Van';await node('#weather-search-form').emit('submit');await node('#weather-results').children[0].emit('click');await flush();
  assert.equal(node('#weather-temperature').textContent,'12°');
  state.connected=false;now+=21*60000;await ui.refresh();
  assert.match(node('#weather-status').textContent,/Son kayıt|Çevrimdışı/,'offline snapshots must become visibly stale');
  state.connected=true;cityName='İstanbul';fail=true;
  await node('#weather-search-form').emit('submit');await node('#weather-results').children[0].emit('click');await flush();
  assert.equal(node('#weather-city').textContent,'İstanbul');
  assert.equal(node('#weather-temperature').textContent,'—°','previous city measurements must not survive a failed city switch');
  assert.equal(node('#weather-details').textContent,'');
  console.log('Weather UI: stale offline snapshots and failed city switches passed');
}
weatherUiRegression().catch(error=>{console.error(error);process.exitCode=1;});
