/* Local silhouettes and truthful battery states; device names are always text. */
(() => {
 'use strict';
 const paths={mouse:'M8 3h8a4 4 0 0 1 4 4v10a6 6 0 0 1-12 0V7a4 4 0 0 1 4-4m0 0v7m-4 1h8',keyboard:'M4 6h24v15H4zM8 10h1m3 0h1m3 0h1m3 0h1m3 0h1M8 14h1m3 0h1m3 0h1m3 0h1m3 0h1M10 18h12',headphones:'M5 16v-3a11 11 0 0 1 22 0v3M5 15h5v12H7a2 2 0 0 1-2-2zm22 0h-5v12h3a2 2 0 0 0 2-2z',gamepad:'M10 10h12a6 6 0 0 1 6 5l2 8a3 3 0 0 1-5 3l-4-4H11l-4 4a3 3 0 0 1-5-3l2-8a6 6 0 0 1 6-5zm-1 4v6m-3-3h6m10-2h.1m3 3h.1',device:'M10 3h12v26H10zM14 6h4m-3 19h2'};
 function status(device){if(Number.isFinite(device.percent))return `${device.percent}%`;return {empty:'Boş',low:'Düşük',medium:'Orta',full:'Dolu',wired:'Kablolu · pil kullanılmıyor'}[device.level]||'Pil bilgisi sunulmuyor';}
 function render(list,data){
  list.replaceChildren();
  let count=0;
  for(const device of data.devices||[]){
   if(device.connected!==true)continue;
   count++;
   const row=document.createElement('div');row.className='battery-device';row.dataset.low=String(device.percent!==null&&device.percent<=20||['empty','low'].includes(device.level));
   const icon=document.createElement('div');icon.className='battery-device-icon';icon.innerHTML=`<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[device.kind]||paths.device}"/></svg>`;
   const copy=document.createElement('div');copy.className='battery-device-copy';const name=document.createElement('strong'),connection=document.createElement('small'),value=document.createElement('span');name.textContent=device.name;connection.textContent=`${device.connection} · ${device.connected===true?'Bağlı':'Bağlantı doğrulanamadı'}`;value.textContent=status(device);copy.append(name,connection,value);
   if(Number.isFinite(device.percent)){const progress=document.createElement('progress');progress.max=100;progress.value=device.percent;progress.setAttribute('aria-label',`${device.name} pil seviyesi`);copy.append(progress);}
   row.append(icon,copy);list.append(row);
  }
  return count;
 }
 function create({context,request,enabled,list,status:label}){
  let last=0,busy=false,identity='',revision=0;
  function reset(){revision++;last=0;identity='';list.replaceChildren();label.textContent='PC bağlantısı bekleniyor';}
  async function refresh(force=false){
   const state=context(),key=`${state.baseUrl}:${state.generation}`;
   if(!state.connected || identity&&identity!==key)reset();
   if(!state.connected||!state.visibleMedia||!enabled()||busy||!force&&Date.now()-last<5000)return;
   busy=true;last=Date.now();identity=key;const current=revision;label.textContent='Cihazlar okunuyor…';
   try{const data=await request(`/api/widgets/batteries${force?'?refresh=true':''}`,{},state),now=context();if(current!==revision||!now.connected||`${now.baseUrl}:${now.generation}`!==key)return;if(data.loading){last=Date.now()-3000;label.textContent=data.message;return;}const count=render(list,data);label.textContent=count?data.message:data.available?'Bağlı cihaz bulunamadı.':data.message;}
   catch{const now=context();if(current===revision&&now.connected&&`${now.baseUrl}:${now.generation}`===key){list.replaceChildren();label.textContent='Cihazlar okunamadı; yeniden denenecek.';}}
   finally{busy=false;}
  }
  return {refresh,reset};
 }
 window.PcDeckBatteries={status,render,create};
})();
