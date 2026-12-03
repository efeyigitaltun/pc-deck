/* Device-local modular dashboard. External data is requested only on user opt-in. */
(() => {
  'use strict';
  const defaults = {media:true,weather:false,pomodoro:false,system:false,clock:true,quick:true};
  function normalizePrefs(value) {
    return Object.fromEntries(Object.entries(defaults).map(([key,fallback])=>[key,typeof value?.[key]==='boolean'?value[key]:fallback]));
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
    if([45,48].includes(code))return {kind:'cloud',label:'Sisli',icon:'≋'};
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
    let timer=createTimer(read('pcdeck.pomodoro.config',{}),read('pcdeck.pomodoro.state',{}));
    let city=read('pcdeck.weather.city',null),weather=read('pcdeck.weather.snapshot',null);
    if(!city || !Number.isFinite(city.latitude)||!Number.isFinite(city.longitude))city=null;
    if(!weather || typeof weather.current!=='object')weather=null;
    let weatherBusy=false,cityRevision=0,searchRevision=0,systemBusy=false,lastSystem=0,lastWeatherAttempt=0;
    let media=null,coverRevision=0,coverKey='',coverBusy=false,coverResult=null,coverAt=0;
    let audioContext=null;
    const isCurrent=context=>{const now=deps.context();return context.generation===now.generation && context.baseUrl===now.baseUrl && now.connected;};
    const persistTimer=()=>save('pcdeck.pomodoro.state',timer.state);
    function applyPrefs(){
      for(const card of document.querySelectorAll('[data-widget]'))card.hidden=!(card.dataset.widget==='audio'?(prefs.media||prefs.system):prefs[card.dataset.widget]);
      $('#media-dashboard').dataset.custom=String(prefs.weather||prefs.pomodoro||prefs.system||prefs.clock||prefs.quick);
      $('#widgets-empty').hidden=Object.values(prefs).some(Boolean);
      for(const input of document.querySelectorAll('[data-widget-setting]'))input.checked=prefs[input.dataset.widgetSetting];
    }
    for(const input of document.querySelectorAll('[data-widget-setting]'))input.addEventListener('change',()=>{prefs[input.dataset.widgetSetting]=input.checked;save('pcdeck.widgets.v1',prefs);applyPrefs();void refresh();});
    $('#widgets-manage').addEventListener('click',()=>deps.openDialog($('#widgets-dialog')));
    $('#widgets-stand-manage').addEventListener('click',()=>deps.openDialog($('#widgets-dialog')));
    $('#widgets-close').addEventListener('click',()=>deps.closeDialog($('#widgets-dialog')));
    $('#online-cover-toggle').checked=options.onlineCover===true;
    $('#online-cover-toggle').addEventListener('change',()=>{options.onlineCover=$('#online-cover-toggle').checked;save('pcdeck.widget-options.v1',options);coverRevision++;coverKey='';coverResult=null;coverBusy=false;if(media)deps.artwork(media.artwork||'');void refreshCover();});
    function paintSource(){
      const link=$('#media-cover-source');
      link.hidden=!(coverResult?.artwork && coverResult?.source_url && !media?.artwork && options.onlineCover===true);
      if(!link.hidden)link.href=coverResult.source_url;else link.removeAttribute('href');
    }
    async function refreshCover(){
      paintSource();
      if(!media || media.artwork || !media.title || !media.artist || !options.onlineCover || !prefs.media || !deps.context().visibleMedia || !deps.context().connected)return;
      const key=`${deps.context().baseUrl}|${media.title}|${media.artist}`;
      if(coverKey===key && Date.now()-coverAt<600000){if(coverResult?.artwork)deps.artwork(coverResult.artwork);paintSource();return;}
      if(coverBusy)return;
      coverBusy=true;coverKey=key;coverAt=Date.now();const revision=++coverRevision,context=deps.context();
      try{
        const result=await deps.request(`/api/media/artwork?${new URLSearchParams({title:media.title,artist:media.artist})}`,{},context);
        if(revision!==coverRevision||!isCurrent(context)||!options.onlineCover||media?.artwork)return;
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
      const current=weather?.current;
      const stale=weather && (Date.now()-weather.updated_at*1000>1200000 || message);
      $('#weather-status').textContent=message || (stale?'Son kayıt · güncellenmeyi bekliyor':current?'Güncel tahmin':'Şehir seçerek hava durumunu aç.');
      if(!current){
        $('#weather-temperature').textContent='—°';$('#weather-description').textContent='Hava verisi bekleniyor';$('#weather-details').textContent='';$('#weather-art').textContent='☁';$('#weather-card').dataset.weather='cloud';return;
      }
      const view=weatherPresentation(current.weather_code,current.is_day!==0);
      $('#weather-card').dataset.weather=view.kind;
      $('#weather-art').textContent=view.icon;
      const numeric=value=>Number.isFinite(value)?Math.round(value):'—';
      $('#weather-temperature').textContent=`${numeric(current.temperature_2m)}°`;
      $('#weather-description').textContent=view.label;
      $('#weather-details').textContent=`Hissedilen ${numeric(current.apparent_temperature)}° · Nem %${numeric(current.relative_humidity_2m)} · Rüzgâr ${numeric(current.wind_speed_10m)} km/sa`;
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
      if(!options.muted && audioContext){try{[0, .22, .44].forEach((delay,index)=>{const osc=audioContext.createOscillator(),gain=audioContext.createGain(),at=audioContext.currentTime+delay;osc.frequency.value=[523.25,659.25,783.99][index];gain.gain.setValueAtTime(0,at);gain.gain.linearRampToValueAtTime(.12,at+.02);gain.gain.exponentialRampToValueAtTime(.001,at+.8);osc.connect(gain);gain.connect(audioContext.destination);osc.start(at);osc.stop(at+.9);});}catch{}}
      if(options.notifications && 'Notification' in window && Notification.permission==='granted'){try{new Notification('Pomodoro · Süre doldu',{body:timer.state.phase==='focus'?'Mola zamanı.':'Odaklanmaya hazırsın.',tag:'pcdeck-pomodoro'});}catch{}}
      if(!options.muted)navigator.vibrate?.([200,100,200]);
    }
    $('#pomodoro-start').addEventListener('click',()=>{unlockAudio();if(timer.state.running){if(timer.pause(Date.now()))announceCompletion();}else timer.start(Date.now());persistTimer();paintTimer();});
    $('#pomodoro-reset').addEventListener('click',()=>{timer.reset();persistTimer();paintTimer();});
    const next=()=>{timer.next();persistTimer();paintTimer();};
    $('#pomodoro-next').addEventListener('click',next);$('#pomodoro-complete-next').addEventListener('click',next);
    for(const key of ['focus','short','long','cycles'])$('#pomodoro-'+key).value=timer.config[key];
    $('#pomodoro-settings').addEventListener('submit',event=>{event.preventDefault();const config=Object.fromEntries(['focus','short','long','cycles'].map(key=>[key,$('#pomodoro-'+key).value]));timer=createTimer(config);save('pcdeck.pomodoro.config',timer.config);persistTimer();paintTimer();});
    $('#pomodoro-mute').checked=options.muted===true;
    $('#pomodoro-mute').addEventListener('change',()=>{options.muted=$('#pomodoro-mute').checked;save('pcdeck.widget-options.v1',options);});
    $('#pomodoro-notify').addEventListener('click',async()=>{
      if(!('Notification' in window)){deps.toast('Bu ortamda sistem bildirimi desteklenmiyor. Uygulama içi uyarı kullanılacak.','info');return;}
      try{options.notifications=(await Notification.requestPermission())==='granted';save('pcdeck.widget-options.v1',options);$('#pomodoro-notify').textContent=options.notifications?'Bildirim açık':'Bildirim izni verilmedi';}catch{deps.toast('Bildirim izni alınamadı.','warning');}
    });
    function applyScene(){
      const scene=['fireplace','campfire','forest'].includes(options.scene)?options.scene:'forest';$('#pomodoro-scene').value=scene;$('#pomodoro-card').dataset.scene=scene;
      let url='';try{const parsed=new URL(options.sceneUrl||'');if(parsed.protocol==='https:')url=parsed.href;}catch{}
      $('#pomodoro-custom-url').value=url;
      $('#pomodoro-card').style.setProperty('--custom-scene',url?`url(${JSON.stringify(url)})`:'none');
    }
    $('#pomodoro-scene').addEventListener('change',()=>{options.scene=$('#pomodoro-scene').value;save('pcdeck.widget-options.v1',options);applyScene();});
    $('#pomodoro-background-form').addEventListener('submit',event=>{event.preventDefault();const value=$('#pomodoro-custom-url').value.trim();if(value){try{if(new URL(value).protocol!=='https:')throw Error();}catch{deps.toast('Görsel için geçerli bir HTTPS adresi gir.','warning');return;}}options.sceneUrl=value;save('pcdeck.widget-options.v1',options);applyScene();});
    for(const button of document.querySelectorAll('[data-widget-power]'))button.addEventListener('click',()=>{if(deps.context().connected && window.confirm(`${button.textContent.trim()} komutu PC'ye gönderilsin mi?`))deps.command({type:'action',action:button.dataset.widgetPower},'PC komutu gönderildi.');});
    $('#widget-clipboard-open').addEventListener('click',()=>$('#clipboard-open').click());
    async function refresh(){
      if(timer.tick(Date.now()))announceCompletion();paintTimer();
      const context=deps.context();
      if(!context.visibleMedia)return;
      if(weather && (!context.connected || Date.now()-weather.updated_at*1000>1200000))paintWeather(!context.connected?'Çevrimdışı · son kayıt':'Son kayıt · güncellenmeyi bekliyor');
      void loadWeather();void refreshCover();
      if(prefs.system && context.connected && !systemBusy && Date.now()-lastSystem>3000){systemBusy=true;lastSystem=Date.now();try{const data=await deps.request('/api/widgets/system',{},context);if(isCurrent(context)){$('#system-cpu').textContent=data.available?`${Math.round(data.cpu_percent)}%`:'—';$('#system-ram').textContent=data.available?`${Math.round(data.ram_percent)}%`:'—';$('#system-memory').textContent=data.available?`${data.ram_used_gb} / ${data.ram_total_gb} GB`:(data.message||'Veri yok');}}catch{if(isCurrent(context))$('#system-memory').textContent='Bağlantı bekleniyor';}finally{systemBusy=false;}}
      if(!context.connected){$('#system-cpu').textContent='—';$('#system-ram').textContent='—';$('#system-memory').textContent='PC bağlantısı yok';}
    }
    applyPrefs();applyScene();$('#weather-city-settings').open=!city;paintWeather();paintTimer();
    window.setInterval(()=>void refresh(),1000);
    document.addEventListener('visibilitychange',()=>void refresh());
    return {media:updateMedia,refresh};
  }
  window.PcDeckWidgets={normalizePrefs,createTimer,weatherPresentation,create};
})();
