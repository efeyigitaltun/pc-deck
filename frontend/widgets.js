/* Device-local dashboard with automatic weather and missing-cover enrichment. */
(() => {
  'use strict';
  const defaults = {media:true,weather:true,pomodoro:false,system:false,clock:true,power:true,clipboard:true,smart:true,activity:false,connection:false,brightness:true,batteries:true};
  const defaultOrder=['clock','media','audio','active','connection','smart','clipboard','weather','pomodoro','system','quick','brightness','batteries'];
  function normalizeOrder(value){return [...new Set([...(Array.isArray(value)?value:[]).filter(key=>defaultOrder.includes(key)),...defaultOrder])];}
  function moveWidget(order,id,target,after=false){if(id===target||!order.includes(id)||!order.includes(target))return [...order];const next=order.filter(key=>key!==id);next.splice(next.indexOf(target)+(after?1:0),0,id);return next;}
  const defaultSizes={clock:['small','compact'],media:['large','normal'],audio:['small','normal'],active:['small','compact'],connection:['small','compact'],smart:['small','compact'],clipboard:['small','compact'],weather:['large','normal'],pomodoro:['large','tall'],system:['medium','normal'],quick:['small','compact'],brightness:['medium','compact'],batteries:['medium','normal']};
  function normalizeSizes(value){return Object.fromEntries(defaultOrder.map(key=>[key,{width:['small','medium','large','full'].includes(value?.[key]?.width)?value[key].width:defaultSizes[key][0],height:['compact','normal','tall'].includes(value?.[key]?.height)?value[key].height:defaultSizes[key][1]}]));}
  function normalizePrefs(value) {
    return Object.fromEntries(Object.entries(defaults).map(([key,fallback])=>[key,typeof value?.[key]==='boolean'?value[key]:(['power','clipboard','smart','activity','connection'].includes(key)&&typeof value?.quick==='boolean'?value.quick:fallback)]));
  }
  function bounded(value, fallback, max=120) { const number=Number(value); return Number.isFinite(number)?Math.max(1,Math.min(max,Math.round(number))):fallback; }
  function createTimer(settings={},saved={}) {
    const config={focus:bounded(settings.focus,25),short:bounded(settings.short,5),long:bounded(settings.long,15),cycles:bounded(settings.cycles,4,12)};
    const phase=['focus','short','long'].includes(saved?.phase)?saved.phase:'focus';
    const duration=config[phase]*60000;
    const state={phase,remaining:Number.isFinite(saved?.remaining)?Math.max(0,Math.min(duration,saved.remaining)):duration,running:saved?.running===true && Number.isFinite(saved.deadline),deadline:Number.isFinite(saved?.deadline)?saved.deadline:0,completed:Number.isInteger(saved?.completed)?Math.max(0,Math.min(saved.completed,100000)):0,awaiting:saved?.awaiting===true};
    const timer={config,state,
      start(now) { if(state.remaining<=0 || state.awaiting)return;state.deadline=now+state.remaining;state.running=true; },
      tick(now) { if(!state.running)return false;state.remaining=Math.max(0,Math.min(durationForPhase(),state.deadline-now));if(state.remaining===0){state.running=false;state.awaiting=true;return true;}return false; },
      pause(now) { const ended=timer.tick(now);state.running=false;return ended; },
      reset() {state.running=false;state.awaiting=false;state.remaining=durationForPhase();state.deadline=0;},
      next() {if(state.phase==='focus'){state.completed++;state.phase=state.completed%config.cycles===0?'long':'short';}else state.phase='focus';timer.reset();},
    };
    function durationForPhase(){return config[state.phase]*60000;}
    return timer;
  }
  function weatherPresentation(code,day=true) {
    if(code===0)return {kind:day?'sun':'night',label:day?'Açık ve güneşli':'Açık gece',icon:day?'☀':'☾'};
    if([1,2,3].includes(code))return {kind:'cloud',label:code===3?'Bulutlu':'Parçalı bulutlu',icon:'☁'};
    if([45,48].includes(code))return {kind:'fog',label:'Sisli',icon:'≋'};
    if(code>=95)return {kind:'storm',label:'Gök gürültülü fırtına',icon:'ϟ'};
    if([71,73,75,77,85,86].includes(code))return {kind:'snow',label:'Kar yağışlı',icon:'❄'};
    if([51,53,55,56,57,61,63,65,66,67,80,81,82].includes(code))return {kind:'rain',label:'Yağmurlu',icon:'☂'};
    return {kind:'cloud',label:'Hava durumu',icon:'☁'};
  }
  function create(deps) {
    const $=id=>document.querySelector(id);
    const read=(key,fallback)=>{try{return JSON.parse(localStorage.getItem(key))??fallback;}catch{return fallback;}};
    const save=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));}catch{deps.toast('Tercihler bu cihazda saklanamıyor.','warning');}};
    let prefs=normalizePrefs(read('pcdeck.widgets.v1',{}));
    let options=read('pcdeck.widget-options.v1',{});if(!options || typeof options!=='object')options={};
    let order=normalizeOrder(read('pcdeck.widget-order.v1',[])),editingLayout=false,drag=null;
    let sizes=normalizeSizes(read('pcdeck.widget-sizes.v1',{}));
    const weatherEffects=window.PcDeckWeatherEffects?.create($('#weather-canvas'));
    let weatherOnscreen=true;
    let timer=createTimer(read('pcdeck.pomodoro.config',{}),read('pcdeck.pomodoro.state',{}));
    let city=read('pcdeck.weather.city',null),weather=read('pcdeck.weather.snapshot',null);
    if(!city || !Number.isFinite(city.latitude)||!Number.isFinite(city.longitude))city=null;
    if(!weather || typeof weather.current!=='object')weather=null;
    let weatherBusy=false,cityRevision=0,searchRevision=0,systemBusy=false,lastSystem=0,lastWeatherAttempt=0;
    let media=null,coverRevision=0,coverKey='',coverBusy=false,coverResult=null,coverAt=0;
    let audioContext=null,sceneOnscreen=true;
    const notifications=window.PcDeckNotifications?.create();
    const syncNotification=()=>void notifications?.sync(timer.state,options.notifications===true,options.muted===true).catch(()=>{$('#pomodoro-notify-status').textContent='Bildirim planlanamadı; izinleri kontrol et.';});
    let autoCityBusy=false,lastAutoAttempt=0,brightnessBusy=false,brightnessWriting=false,brightnessEditing=false,lastBrightness=0,brightnessRevision=0,brightnessBase='',monitors=[];
    const isCurrent=context=>{const now=deps.context();return context.generation===now.generation && context.baseUrl===now.baseUrl && now.connected;};
    const persistTimer=()=>save('pcdeck.pomodoro.state',timer.state);
    const cards=[...document.querySelectorAll('[data-widget-id]')];
    const cardNames={clock:'Saat ve tarih',media:'Şu An Çalan',audio:'Ses kontrolü',active:'Aktif uygulama',connection:'Bağlantı',smart:'Akıllı sayfalar',clipboard:'Pano',weather:'Hava durumu',pomodoro:'Pomodoro',system:'CPU / RAM',quick:'PC kısayolları',brightness:'Monitör parlaklığı',batteries:'Cihaz pilleri'};
    function applySizes(){
      for(const card of cards){const size=sizes[card.dataset.widgetId];card.dataset.width=size.width;card.dataset.height=size.height;}

    }
    function applyOrder(){
      const grid=$('#media-dashboard');for(const key of order){const card=cards.find(item=>item.dataset.widgetId===key);if(card)grid.append(card);}
      const list=$('#widget-order-list');list.replaceChildren();
      order.forEach((key,index)=>{const row=document.createElement('div'),label=document.createElement('span');row.className='widget-order-row';label.textContent=cardNames[key];row.append(label);for(const [direction,text] of [[-1,'↑'],[1,'↓']]){const button=document.createElement('button');button.type='button';button.textContent=text;button.setAttribute('aria-label',`${cardNames[key]} ${direction<0?'yukarı':'aşağı'} taşı`);button.disabled=index+direction<0||index+direction>=order.length;button.addEventListener('click',()=>nudge(key,direction));row.append(button);}list.append(row);});
    }
    function nudge(key,direction){const index=order.indexOf(key),target=order[index+direction];if(!target)return;order=moveWidget(order,key,target,direction>0);save('pcdeck.widget-order.v1',order);applyOrder();}
    function setEditing(value){if(!value)layout?.cancel();editingLayout=value;$('#panel-media').classList.toggle('is-layout-editing',value);for(const id of ['#widgets-layout-edit','#widgets-stand-edit']){$(id).setAttribute('aria-pressed',String(value));$(id).textContent=value?'✓ Düzeni kaydet':'↕ Düzeni değiştir';}}
    for(const id of ['#widgets-layout-edit','#widgets-stand-edit'])$(id).addEventListener('click',()=>setEditing(!editingLayout));
    for(const card of cards){
      const toolbar=document.createElement('div');toolbar.className='widget-position-controls';
      const handle=document.createElement('button');handle.type='button';handle.textContent='⠿ Taşı';handle.className='widget-drag-handle';handle.setAttribute('aria-label',`${cardNames[card.dataset.widgetId]} kartını sürükle; ok tuşlarıyla taşı`);
      handle.addEventListener('pointerdown',event=>{if(!editingLayout||event.button>0)return;event.preventDefault();drag={id:card.dataset.widgetId,pointer:event.pointerId,x:event.clientX,y:event.clientY,moved:false,card};handle.setPointerCapture?.(event.pointerId);});
      handle.addEventListener('keydown',event=>{if(['ArrowUp','ArrowLeft','ArrowDown','ArrowRight'].includes(event.key)){event.preventDefault();nudge(card.dataset.widgetId,['ArrowUp','ArrowLeft'].includes(event.key)?-1:1);}});
      toolbar.append(handle);
      for(const [direction,text] of [[-1,'↑'],[1,'↓']]){const button=document.createElement('button');button.type='button';button.textContent=text;button.setAttribute('aria-label',`${cardNames[card.dataset.widgetId]} ${direction<0?'önceye':'sonraya'} taşı`);button.addEventListener('click',()=>nudge(card.dataset.widgetId,direction));toolbar.append(button);}
      card.prepend(toolbar);
    }
    document.addEventListener('pointermove',event=>{
      if(!drag||event.pointerId!==drag.pointer)return;
      if(!drag.moved && Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<8)return;
      drag.moved=true;drag.card.classList.add('is-widget-dragging');
      const target=document.elementFromPoint(event.clientX,event.clientY)?.closest('[data-widget-id]');
      if(!target || target===drag.card || !cards.includes(target))return;
      const after=order.indexOf(drag.id)<order.indexOf(target.dataset.widgetId);order=moveWidget(order,drag.id,target.dataset.widgetId,after);applyOrder();
    });
    function finishDrag(event){if(!drag||event.pointerId!==drag.pointer)return;drag.card.classList.remove('is-widget-dragging');save('pcdeck.widget-order.v1',order);drag=null;}
    document.addEventListener('pointerup',finishDrag);document.addEventListener('pointercancel',finishDrag);
    applySizes();
    const layout=window.PcDeckLayout?.create({cards,read,save,editing:()=>editingLayout,names:cardNames});
    function applyPrefs(){
      for(const card of document.querySelectorAll('[data-widget]'))card.hidden=!(card.dataset.widget==='audio'?(prefs.media||prefs.system):prefs[card.dataset.widget]);
      $('#media-dashboard').dataset.custom='true';$('#media-dashboard').dataset.clock=String(prefs.clock);
      $('#widgets-empty').hidden=Object.values(prefs).some(Boolean);
      for(const input of document.querySelectorAll('[data-widget-setting]'))input.checked=prefs[input.dataset.widgetSetting];
    }
    for(const input of document.querySelectorAll('[data-widget-setting]'))input.addEventListener('change',()=>{prefs[input.dataset.widgetSetting]=input.checked;save('pcdeck.widgets.v1',prefs);applyPrefs();void refresh();});
    $('#widgets-manage').addEventListener('click',()=>deps.openDialog($('#widgets-dialog')));
    $('#widgets-stand-manage').addEventListener('click',()=>deps.openDialog($('#widgets-dialog')));
    $('#widgets-close').addEventListener('click',()=>deps.closeDialog($('#widgets-dialog')));
    function paintSource(){
      const link=$('#media-cover-source');
      link.hidden=!(coverResult?.artwork && coverResult?.source_url && !media?.artwork);
      if(!link.hidden)link.href=coverResult.source_url;else link.removeAttribute('href');
    }
    async function refreshCover(){
      paintSource();
      if(!media || media.artwork || !media.title || !media.artist || !prefs.media || !deps.context().visibleMedia || !deps.context().connected)return;
      const key=`${deps.context().baseUrl}|${media.title}|${media.artist}`;
      if(coverKey===key && Date.now()-coverAt<600000){if(coverResult?.artwork)deps.artwork(coverResult.artwork);paintSource();return;}
      if(coverBusy)return;
      coverBusy=true;coverKey=key;coverAt=Date.now();const revision=++coverRevision,context=deps.context();
      try{
        const result=await deps.request(`/api/media/artwork?${new URLSearchParams({title:media.title,artist:media.artist})}`,{},context);
        if(revision!==coverRevision||!isCurrent(context)||media?.artwork)return;
        coverResult=result;
        if(result.artwork)deps.artwork(result.artwork);
        paintSource();
      }catch{/* Missing online covers keep the native fallback. */}
      finally{if(revision===coverRevision)coverBusy=false;}
    }
    function updateMedia(value){
      const previous=media;media=value;
      if(previous?.title!==media?.title||previous?.artist!==media?.artist){coverRevision++;coverKey='';coverResult=null;coverBusy=false;}
      if(!deps.context().connected){coverRevision++;coverKey='';coverResult=null;coverBusy=false;}
      void refreshCover();
    }
    function paintWeather(message=''){
      $('#weather-city').textContent=city?.name||'Şehrini seç';
      $('#weather-location-source').textContent=city?.source==='ip'?'PC bağlantısından yaklaşık şehir · değiştirilebilir':city?'Seçtiğin konum':'Konum otomatik bulunuyor…';
      const current=weather?.current;
      const stale=weather && (Date.now()-weather.updated_at*1000>1200000 || message);
      $('#weather-status').textContent=message || (stale?'Son kayıt · güncellenmeyi bekliyor':current?'Güncel tahmin':'Şehir seçerek hava durumunu aç.');
      if(!current){
        $('#weather-card').style.setProperty('--weather-photo','none');delete $('#weather-card').dataset.day;
        $('#weather-temperature').textContent='—°';$('#weather-description').textContent='Hava verisi bekleniyor';$('#weather-details').textContent='';$('#weather-art').dataset.kind='cloud';$('#weather-card').dataset.weather='cloud';return;
      }
      const view=weatherPresentation(current.weather_code,current.is_day!==0);
      $('#weather-card').dataset.weather=view.kind;
      $('#weather-card').style.setProperty('--weather-photo',`url("/assets/weather/${view.kind}.jpg")`);
      $('#weather-card').dataset.day=String(current.is_day!==0);
      $('#weather-art').dataset.kind=view.kind;
      const numeric=value=>Number.isFinite(value)?Math.round(value):'—';
      $('#weather-temperature').textContent=`${numeric(current.temperature_2m)}°`;
      $('#weather-description').textContent=view.label;
      $('#weather-details').textContent=`Hissedilen ${numeric(current.apparent_temperature)}° · Nem %${numeric(current.relative_humidity_2m)} · Rüzgâr ${numeric(current.wind_speed_10m)} km/sa`;
    }
    async function autoCity(){
      const context=deps.context();if(city||autoCityBusy||!context.connected||Date.now()-lastAutoAttempt<300000)return;
      autoCityBusy=true;lastAutoAttempt=Date.now();const revision=cityRevision;
      try{const value=await deps.request('/api/widgets/auto-city',{},context);if(revision!==cityRevision||!isCurrent(context))return;chooseCity(value);}
      catch{if(revision===cityRevision && isCurrent(context))paintWeather('Şehir otomatik bulunamadı. Şehir seçebilirsin.');}
      finally{autoCityBusy=false;}
    }
    async function loadWeather(force=false){
      const context=deps.context();
      if(!prefs.weather || !context.visibleMedia || !context.connected || !city || weatherBusy)return;
      if(!force && Date.now()-lastWeatherAttempt<60000)return;
      if(!force && weather && Date.now()-weather.updated_at*1000<1200000)return;
      weatherBusy=true;lastWeatherAttempt=Date.now();const revision=cityRevision;
      paintWeather('Güncelleniyor…');
      try{
        const data=await deps.request(`/api/widgets/weather?${new URLSearchParams({latitude:city.latitude,longitude:city.longitude})}`,{},context);
        if(revision!==cityRevision||!isCurrent(context))return;
        weather=data;save('pcdeck.weather.snapshot',weather);paintWeather();
      }catch(error){if(revision===cityRevision && isCurrent(context))paintWeather(error.message||'Çevrimdışı · son kayıt');}
      finally{weatherBusy=false;}
    }
    function chooseCity(value){city=value;weather=null;cityRevision++;lastWeatherAttempt=0;save('pcdeck.weather.city',city);save('pcdeck.weather.snapshot',null);$('#weather-results').replaceChildren();$('#weather-city-settings').open=false;$('#weather-search-status').textContent='';paintWeather();void loadWeather(true);}
    $('#weather-search-form').addEventListener('submit',async event=>{
      event.preventDefault();const name=$('#weather-search').value.trim();if(name.length<2)return;
      const context=deps.context(),revision=++searchRevision;
      $('#weather-search-status').textContent='Şehirler aranıyor…';
      try{
        const data=await deps.request(`/api/widgets/cities?${new URLSearchParams({name})}`,{},context);
        if(revision!==searchRevision||!isCurrent(context))return;
        const results=$('#weather-results');results.replaceChildren();
        for(const item of data.results||[]){const button=document.createElement('button');button.type='button';button.textContent=`${item.name} · ${item.admin1||item.country||''}`;button.addEventListener('click',()=>chooseCity(item));results.append(button);}
        $('#weather-search-status').textContent=data.results?.length?'Şehrini seç.':'Şehir bulunamadı.';
      }catch(error){if(revision===searchRevision)$('#weather-search-status').textContent=error.message;}
    });
    $('#weather-location').addEventListener('click',()=>{
      if(!navigator.geolocation){deps.toast('Konum kullanılamıyor; şehir aramasını kullan.','warning');return;}
      navigator.geolocation.getCurrentPosition(position=>chooseCity({name:'Seçili konum',latitude:Math.round(position.coords.latitude*100)/100,longitude:Math.round(position.coords.longitude*100)/100}),()=>deps.toast('Konum alınamadı; şehir aramasını kullan.','warning'),{timeout:10000,maximumAge:600000});
    });
    $('#weather-refresh').addEventListener('click',()=>void loadWeather(true));
    function paintTimer(){
      const state=timer.state,total=timer.config[state.phase]*60000,seconds=Math.ceil(state.remaining/1000);
      $('#pomodoro-phase').textContent={focus:'ODAKLANMA',short:'KISA MOLA',long:'UZUN MOLA'}[state.phase];
      $('#pomodoro-time').textContent=`${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`;
      $('#pomodoro-progress').value=(total-state.remaining)/total;
      $('#pomodoro-start').textContent=state.running?'Duraklat':'Başlat';
      $('#pomodoro-start').disabled=state.awaiting;
      $('#pomodoro-completion').hidden=!state.awaiting;
      $('#pomodoro-next-label').textContent=state.phase==='focus'?'Molaya geç':'Odaklanmaya başla';
      $('#pomodoro-cycle').textContent=`${state.completed} odak tamamlandı · ${timer.config.cycles} odakta uzun mola`;
    }
    function unlockAudio(){try{audioContext ||= new (window.AudioContext||window.webkitAudioContext)();void audioContext.resume();}catch{}}
    function announceCompletion(){
      persistTimer();paintTimer();
      deps.toast('Süre doldu. Bir sonraki aşamaya hazırsın.','success');
      if(!options.muted && !notifications?.scheduled && audioContext){try{[0, .22, .44].forEach((delay,index)=>{const osc=audioContext.createOscillator(),gain=audioContext.createGain(),at=audioContext.currentTime+delay;osc.frequency.value=[523.25,659.25,783.99][index];gain.gain.setValueAtTime(0,at);gain.gain.linearRampToValueAtTime(.12,at+.02);gain.gain.exponentialRampToValueAtTime(.001,at+.8);osc.connect(gain);gain.connect(audioContext.destination);osc.start(at);osc.stop(at+.9);});}catch{}}
      if(options.notifications)void notifications?.announce(timer.state.phase==='focus'?'Mola zamanı.':'Odaklanmaya hazırsın.').catch(()=>{});
      if(!options.muted && !notifications?.scheduled)navigator.vibrate?.([200,100,200]);
    }
    $('#pomodoro-start').addEventListener('click',()=>{unlockAudio();if(timer.state.running){if(timer.pause(Date.now()))announceCompletion();}else timer.start(Date.now());persistTimer();paintTimer();syncNotification();});
    $('#pomodoro-reset').addEventListener('click',()=>{timer.reset();persistTimer();paintTimer();syncNotification();});
    const next=()=>{timer.next();persistTimer();paintTimer();syncNotification();};
    $('#pomodoro-next').addEventListener('click',next);$('#pomodoro-complete-next').addEventListener('click',next);
    for(const key of ['focus','short','long','cycles'])$('#pomodoro-'+key).value=timer.config[key];
    $('#pomodoro-settings').addEventListener('submit',event=>{event.preventDefault();const config=Object.fromEntries(['focus','short','long','cycles'].map(key=>[key,$('#pomodoro-'+key).value]));timer=createTimer(config);save('pcdeck.pomodoro.config',timer.config);persistTimer();paintTimer();syncNotification();});
    $('#pomodoro-mute').checked=options.muted===true;
    $('#pomodoro-mute').addEventListener('change',()=>{options.muted=$('#pomodoro-mute').checked;save('pcdeck.widget-options.v1',options);syncNotification();});
    async function paintNotificationPermission(){
      if(!notifications)return;
      try{const permission=await notifications.permission();if(options.notificationsRequested||options.notifications){options.notifications=permission==='granted';save('pcdeck.widget-options.v1',options);}$('#pomodoro-notify').textContent=permission==='granted'?'Bildirim izni açık':permission==='denied'?'Bildirim ayarlarını aç':'Sistem bildirimine izin ver';$('#pomodoro-notify-status').textContent=permission==='unsupported'?'Bu tarayıcı bildirim desteklemiyor. APK veya HTTPS kullan.':permission==='denied'?'Bildirim engellenmiş. Uygulamanın bildirim ayarından izin ver.':options.notifications?'Süre bitişinde bildirim gönderilecek.':'Bildirim için izin düğmesine dokun.';syncNotification();}catch{$('#pomodoro-notify-status').textContent='Bildirim izni kontrol edilemedi.';}
    }
    $('#pomodoro-notify').addEventListener('click',async()=>{
      if(!notifications)return;
      options.notificationsRequested=true;
      try{const permission=await notifications.enable();options.notifications=permission==='granted';save('pcdeck.widget-options.v1',options);await paintNotificationPermission();}catch{deps.toast('Bildirim izni alınamadı.','warning');}
    });
    $('#pomodoro-exact').hidden=!notifications?.native;
    $('#pomodoro-exact').addEventListener('click',()=>void window.PcDeckBridge?.notifications?.exact().catch(()=>deps.toast('Zamanlama ayarı açılamadı.','warning')));
    void paintNotificationPermission();
    function applyScene(){
      const scene=['fireplace','campfire','forest'].includes(options.scene)?options.scene:'forest';$('#pomodoro-scene').value=scene;$('#pomodoro-card').dataset.scene=scene;
      let url='';try{const parsed=new URL(options.sceneUrl||'');if(parsed.protocol==='https:')url=parsed.href;}catch{}
      $('#pomodoro-custom-url').value=url;
      $('#pomodoro-card').style.setProperty('--custom-scene',url?`url(${JSON.stringify(url)})`:'none');
      const video=$('#pomodoro-video');
      const source=`/assets/scenes/${scene}.mp4`;
      if(video.getAttribute('src')!==source){$('#pomodoro-card').classList.remove('video-unavailable');video.src=source;video.poster=`/assets/scenes/${scene}.jpg`;video.muted=true;video.load?.();}
      $('#pomodoro-card').style.setProperty('--scene-poster',`url("/assets/scenes/${scene}.jpg")`);
      video.hidden=Boolean(url);updateVideo();
    }
    function updateVideo(){
      const video=$('#pomodoro-video'),reduced=window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      if(options.motion===false||!prefs.pomodoro||!sceneOnscreen||!deps.context().visibleMedia||video.hidden||(reduced&&options.motion!==true)||(navigator.connection?.saveData&&options.motion!==true)){video.pause?.();$('#scene-motion-toggle').textContent='▶ Canlı sahneyi oynat';return;}
      $('#scene-motion-toggle').textContent='Ⅱ Sahneyi duraklat';video.play?.()?.catch(()=>{$('#scene-motion-toggle').textContent='▶ Canlı sahneyi oynat';});
    }
    if('IntersectionObserver' in window){const observer=new IntersectionObserver(entries=>{sceneOnscreen=entries[0]?.isIntersecting===true;updateVideo();});observer.observe($('#pomodoro-card'));}
    $('#scene-motion-toggle').addEventListener('click',()=>{options.motion=$('#pomodoro-video').paused;save('pcdeck.widget-options.v1',options);updateVideo();});
    $('#pomodoro-video').addEventListener('error',()=>$('#pomodoro-card').classList.add('video-unavailable'));
    $('#pomodoro-scene').addEventListener('change',()=>{options.scene=$('#pomodoro-scene').value;save('pcdeck.widget-options.v1',options);applyScene();});
    $('#pomodoro-background-form').addEventListener('submit',event=>{event.preventDefault();const value=$('#pomodoro-custom-url').value.trim();if(value){try{if(new URL(value).protocol!=='https:')throw Error();}catch{deps.toast('Görsel için geçerli bir HTTPS adresi gir.','warning');return;}}options.sceneUrl=value;save('pcdeck.widget-options.v1',options);applyScene();});
    for(const button of document.querySelectorAll('[data-widget-power]'))button.addEventListener('click',()=>{if(deps.context().connected && window.confirm(`${button.textContent.trim()} komutu PC'ye gönderilsin mi?`))deps.command({type:'action',action:button.dataset.widgetPower},'PC komutu gönderildi.');});
    function selectedMonitor(){return $('#brightness-monitor').value;}
    function renderBrightness(){
      const select=$('#brightness-monitor'),chosen=select.value;select.replaceChildren();
      for(const monitor of monitors){if(!monitor.available)continue;const option=document.createElement('option');option.value=monitor.id;option.textContent=monitor.name;select.append(option);}
      if(monitors.some(item=>item.available && item.id===chosen))select.value=chosen;
      const monitor=monitors.find(item=>item.id===select.value && item.available);
      $('#brightness-level').disabled=!monitor || brightnessWriting;
      select.disabled=!monitor || brightnessWriting;
      $('#brightness-level').value=monitor?monitor.brightness:0;
      $('#brightness-value').textContent=monitor?`${monitor.brightness}%`:'—';
      $('#brightness-status').textContent=monitor?'Gerçek monitör parlaklığı · WMI / DDC/CI':'Destekli monitör bulunamadı. Harici monitörde DDC/CI açık olmalı.';
    }
    async function loadBrightness(force=false){
      const context=deps.context();if(!prefs.brightness||!context.connected||!context.visibleMedia||brightnessBusy||brightnessWriting||brightnessEditing||(!force&&Date.now()-lastBrightness<15000))return;
      brightnessBusy=true;lastBrightness=Date.now();const revision=brightnessRevision;
      try{const data=await deps.request('/api/widgets/brightness',{},context);if(!isCurrent(context)||revision!==brightnessRevision||brightnessEditing)return;monitors=data.monitors||[];brightnessBase=context.baseUrl;renderBrightness();if(!data.available)$('#brightness-status').textContent=data.message||'Parlaklık desteği bulunamadı.';}
      catch(error){if(isCurrent(context))$('#brightness-status').textContent=error.message;}
      finally{brightnessBusy=false;}
    }
    $('#brightness-refresh').addEventListener('click',()=>void loadBrightness(true));
    $('#brightness-monitor').addEventListener('change',()=>{brightnessRevision++;renderBrightness();});
    $('#brightness-level').addEventListener('input',()=>{brightnessEditing=true;brightnessRevision++;$('#brightness-value').textContent=`${$('#brightness-level').value}%`;});
    $('#brightness-level').addEventListener('blur',()=>{brightnessEditing=false;});
    $('#brightness-level').addEventListener('change',async()=>{brightnessEditing=false;
      const context=deps.context(),monitor_id=selectedMonitor(),value=Number($('#brightness-level').value);
      if(!context.connected||context.baseUrl!==brightnessBase||!monitor_id||brightnessWriting)return;
      brightnessWriting=true;const revision=++brightnessRevision;$('#brightness-level').disabled=true;
      try{const data=await deps.request('/api/widgets/brightness',{method:'POST',body:{monitor_id,value}},context);if(isCurrent(context)&&revision===brightnessRevision){const monitor=monitors.find(item=>item.id===monitor_id);if(monitor)monitor.brightness=data.brightness;}}
      catch(error){if(isCurrent(context))deps.toast(error.message,'warning');}
      finally{brightnessWriting=false;if(isCurrent(context))renderBrightness();}
    });
    function renderSystem(data,message=''){
      for(const [key,field] of [['cpu','cpu_percent'],['ram','ram_percent']]){
        const value=data?.available && Number.isFinite(data[field])?Math.max(0,Math.min(100,Math.round(data[field]))):null;
        $(`#system-${key}`).textContent=value===null?'—':`${value}%`;
        const gauge=$(`#system-${key}-gauge`);gauge.style.setProperty('--level',value===null?'0':String(value));gauge.dataset.available=String(value!==null);
        if(value===null){gauge.removeAttribute('aria-valuenow');gauge.setAttribute('aria-valuetext','Bilgi yok');}else{gauge.setAttribute('aria-valuenow',String(value));gauge.setAttribute('aria-valuetext',`%${value}`);}
      }
      $('#system-memory').textContent=data?.available?`${data.ram_used_gb} / ${data.ram_total_gb} GB RAM`:(message||data?.message||'PC bağlantısı bekleniyor');
    }
    const batteries=window.PcDeckBatteries?.create({context:deps.context,request:deps.request,enabled:()=>prefs.batteries,list:$('#battery-devices'),status:$('#battery-status')});
    $('#battery-refresh').addEventListener('click',()=>void batteries?.refresh(true));
    async function refresh(){
      if(timer.tick(Date.now()))announceCompletion();paintTimer();syncNotification();
      const context=deps.context();
      void batteries?.refresh();
      updateVideo();
      weatherEffects?.update(weather?.current?weatherPresentation(weather.current.weather_code,weather.current.is_day!==0).kind:'cloud',prefs.weather && context.visibleMedia && weatherOnscreen);
      if(!context.connected || (brightnessBase && brightnessBase!==context.baseUrl)){brightnessRevision++;monitors=[];brightnessBase='';lastBrightness=0;$('#brightness-level').disabled=true;$('#brightness-value').textContent='—';}
      if(!context.visibleMedia)return;
      if(prefs.weather && !city)void autoCity();
      void loadBrightness();
      if(weather && (!context.connected || Date.now()-weather.updated_at*1000>1200000))paintWeather(!context.connected?'Çevrimdışı · son kayıt':'Son kayıt · güncellenmeyi bekliyor');
      void loadWeather();void refreshCover();
      if(prefs.system && context.connected && !systemBusy && Date.now()-lastSystem>3000){systemBusy=true;lastSystem=Date.now();try{const data=await deps.request('/api/widgets/system',{},context);if(isCurrent(context))renderSystem(data);}catch{if(isCurrent(context))renderSystem(null,'Bağlantı bekleniyor');}finally{systemBusy=false;}}
      if(!context.connected)renderSystem(null,'PC bağlantısı yok');
    }
    if('IntersectionObserver' in window){const observer=new IntersectionObserver(entries=>{weatherOnscreen=entries[0]?.isIntersecting===true;weatherEffects?.update(weather?.current?weatherPresentation(weather.current.weather_code,weather.current.is_day!==0).kind:'cloud',prefs.weather&&deps.context().visibleMedia&&weatherOnscreen);});observer.observe($('#weather-card'));}
    applyOrder();applySizes();layout?.apply();applyPrefs();applyScene();$('#weather-city-settings').open=false;paintWeather();paintTimer();
    window.setInterval(()=>void refresh(),1000);
    document.addEventListener('visibilitychange',()=>{notifications?.invalidate();void paintNotificationPermission();void refresh();});
    return {media:updateMedia,refresh};
  }
  window.PcDeckWidgets={normalizePrefs,normalizeSizes,normalizeOrder,moveWidget,createTimer,weatherPresentation,create};
})();
