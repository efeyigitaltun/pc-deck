/* Android uses its native permission and scheduler, never WebView Notification. */
(() => {
 'use strict';
 function create(){
  const native=window.PcDeckBridge?.isNative?window.PcDeckBridge.notifications:null;
  let applied='',queue=Promise.resolve(),scheduled=false;
  async function permission(){if(native)return native.check();return 'Notification' in window?window.Notification.permission:'unsupported';}
  async function enable(){
   applied='';
   if(native){const current=await native.check();if(current==='denied'){await native.settings();return 'denied';}return native.request();}
   if(!('Notification' in window))return 'unsupported';
   return window.Notification.requestPermission();
  }
  function sync(state,enabled,muted){
   if(!native)return Promise.resolve();
   const at=state.running&&enabled&&state.deadline>Date.now()?state.deadline:0;
   const completed=state.awaiting&&enabled,body=state.phase==='focus'?'Mola zamanı.':'Odaklanmaya hazırsın.';
   const signature=`${at}:${state.phase}:${muted}:${!!completed}:${!!enabled}`;
   queue=queue.catch(()=>{}).then(async()=>{
    if(signature===applied)return;
    if(!completed){await native.cancel();scheduled=false;}
    if(at&&await native.check()==='granted'){await native.schedule({at,body,muted});scheduled=true;}
    applied=signature;
   });return queue;
  }
  async function announce(body){
   if(native)return; // The scheduled native notification owns the completion alert.
   if(await permission()!=='granted')return;
   if(window.isSecureContext&&window.navigator?.serviceWorker){const registration=await window.navigator.serviceWorker.getRegistration();if(registration){await registration.showNotification('Pomodoro · Süre doldu',{body,tag:'pcdeck-pomodoro'});return;}}
   new window.Notification('Pomodoro · Süre doldu',{body,tag:'pcdeck-pomodoro'});
  }
  return {enable,permission,sync,announce,native:!!native,get scheduled(){return scheduled;},invalidate(){applied='';}};
 }
 window.PcDeckNotifications={create};
})();
