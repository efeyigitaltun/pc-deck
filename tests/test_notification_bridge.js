const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
async function run(){
 let sdk=25,channels=0,legacy=[],modern=[],cancelled=0;
 const native={notificationCapabilities:async()=>({sdk}),scheduleLegacyPomodoro:async v=>legacy.push(v),cancelLegacyPomodoro:async()=>cancelled++};
 const scope={window:{},Capacitor:{isNativePlatform:()=>true},registerPlugin:()=>native,LocalNotifications:{createChannel:async()=>channels++,schedule:async v=>modern.push(v),cancel:async()=>{}},Date};
 vm.runInNewContext(fs.readFileSync('mobile/src/capacitor-bridge.js','utf8').replace(/^import .*;\r?$/mg,''),scope);
 const bridge=scope.window.PcDeckBridge.notifications;
 await bridge.schedule({at:Date.now()+5000,body:'Done',muted:true});assert.equal(channels,0);assert.equal(legacy.length,1);assert.equal(legacy[0].muted,true);
 sdk=35;await bridge.schedule({at:Date.now()+5000,body:'Done',muted:true});assert.equal(channels,2);assert.equal(modern[0].notifications[0].channelId,'pomodoro-silent');
 await bridge.cancel();assert.equal(cancelled,1);
 console.log('Notification bridge: Android 23–25 silent fallback, modern channels and cancellation passed');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
