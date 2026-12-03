const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
async function run(){
 let allowed='prompt',schedules=[],cancels=0,settings=0;
 const native={check:async()=>allowed,request:async()=>allowed='granted',settings:async()=>settings++,schedule:async value=>schedules.push(value),cancel:async()=>cancels++};
 const scope={window:{PcDeckBridge:{isNative:true,notifications:native}},console,Date};
 vm.runInNewContext(fs.readFileSync('frontend/pomodoro-notifications.js','utf8'),scope);
 const ui=scope.window.PcDeckNotifications.create();
 assert.equal(await ui.enable(),'granted','APK must request native permission without browser Notification');
 const deadline=Date.now()+60000;await ui.sync({running:true,deadline,phase:'focus'},true,false);
 assert.equal(schedules[0].at,deadline);assert.equal(schedules.length,1);
 assert.equal(ui.scheduled,true);
 await ui.sync({running:true,deadline,phase:'focus'},true,false);assert.equal(schedules.length,1,'unchanged timer must not reschedule each tick');
 await ui.sync({running:false,deadline,phase:'focus'},true,false);assert.ok(cancels>=1,'pause cancels pending notification');
 assert.equal(ui.scheduled,false);
 await ui.sync({running:true,deadline,phase:'focus'},true,false);
 await ui.sync({running:false,deadline,phase:'focus',awaiting:true},true,false);const completedCancels=cancels;
 await ui.sync({running:false,deadline:0,phase:'focus',awaiting:false},true,false);
 assert.equal(cancels,completedCancels+1,'reset after completion must cancel a delayed alarm');
 allowed='denied';assert.equal(await ui.enable(),'denied');assert.equal(settings,1,'denial must expose Android notification settings');
 console.log('Pomodoro native permission, schedule, pause, deduplication and settings passed');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
