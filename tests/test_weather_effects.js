const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
let next=1,reduced=false,strokes=0,snow=0;
const frames=new Map();
const ctx={setTransform(){},clearRect(){},fillRect(){},beginPath(){},moveTo(){},lineTo(){},stroke(){strokes++;},arc(){snow++;},fill(){}};
const canvas={getContext:()=>ctx,getBoundingClientRect:()=>({width:300,height:350})};
const scope=vm.createContext({window:{matchMedia:()=>({matches:reduced})},document:{addEventListener(){}},requestAnimationFrame:fn=>{const id=next++;frames.set(id,fn);return id;},cancelAnimationFrame:id=>frames.delete(id),performance:{now:()=>1000},Math});
vm.runInContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/weather-effects.js'),'utf8'),scope);
const effects=scope.window.PcDeckWeatherEffects.create(canvas);
function tick(){const [id,fn]=frames.entries().next().value;frames.delete(id);fn(1033);}
effects.update('rain',true);tick();assert.ok(strokes>20);assert.equal(frames.size,1);
effects.update('snow',true);tick();assert.ok(snow>20);
effects.update('snow',false);assert.equal(frames.size,0);
reduced=true;effects.update('rain',true);tick();assert.equal(frames.size,0);effects.update('rain',true);assert.equal(frames.size,0);
effects.update('sun',true);assert.equal(frames.size,0);
console.log('Weather effects: rain/snow drawing, offscreen pause and reduced-motion frame limit passed');
