/* Pointer-based card geometry; only the resize grip intercepts touch scrolling. */
(() => {
 'use strict';
 const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
 function normalize(value){return {fraction:Number.isFinite(value?.fraction)?clamp(value.fraction,.001,1):null,height:Number.isFinite(value?.height)?clamp(value.height,180,1200):null};}
 function geometry(start,dx,dy,available){return {fraction:available>0?(clamp(start.width+dx,Math.min(132,available),available)+14)/(available+14):1,height:clamp(start.height+dy,180,1200)};}
 function create({cards,read,save,editing,names}){
  const key='pcdeck.widget-geometry.v2',stored=read(key,{}),sizes={},presets={};let drag=null;
  for(const card of cards){const id=card.dataset.widgetId;sizes[id]=normalize(stored?.[id]);presets[id]={width:card.dataset.width,height:card.dataset.height};}
  function paint(card){
   const size=sizes[card.dataset.widgetId],available=card.parentElement?.clientWidth||1;
   if(size.fraction!==null){const fraction=Math.max(size.fraction,Math.min(1,146/(available+14)));card.style.flexBasis=`calc(${fraction*100}% - ${14*(1-fraction)}px)`;card.dataset.width=available*fraction<260?'small':available*fraction<480?'medium':'large';}else{card.style.flexBasis='';card.dataset.width=presets[card.dataset.widgetId].width;}
   if(size.height!==null){card.style.height=`${size.height}px`;card.style.minHeight='180px';card.dataset.resized='true';}else{card.style.height='';card.style.minHeight='';card.dataset.height=presets[card.dataset.widgetId].height;delete card.dataset.resized;}
  }
  function apply(){for(const card of cards)paint(card);}
  function finish(event,cancel=false){if(!drag||drag.pointer!==event.pointerId)return;const current=drag;drag=null;if(cancel)sizes[current.id]=current.before;current.card.classList.remove('is-widget-resizing');current.handle.releasePointerCapture?.(event.pointerId);paint(current.card);if(!cancel)save(key,sizes);}
  for(const card of cards){
   const id=card.dataset.widgetId,handle=document.createElement('button');handle.type='button';handle.className='widget-resize-handle';handle.textContent='↘';handle.setAttribute('aria-label',`${names[id]} boyutunu sürükleyerek veya ok tuşlarıyla ayarla`);handle.title='Boyutlandır';card.append(handle);
   handle.addEventListener('pointerdown',event=>{if(!editing()||event.button>0)return;event.preventDefault();event.stopPropagation();const box=card.getBoundingClientRect();drag={id,card,handle,pointer:event.pointerId,x:event.clientX,y:event.clientY,start:{width:box.width,height:box.height},before:{...sizes[id]},available:card.parentElement.clientWidth};handle.setPointerCapture?.(event.pointerId);card.classList.add('is-widget-resizing');});
   handle.addEventListener('pointermove',event=>{if(!drag||drag.pointer!==event.pointerId)return;event.preventDefault();sizes[id]=geometry(drag.start,event.clientX-drag.x,event.clientY-drag.y,drag.available);paint(card);});
   handle.addEventListener('pointerup',event=>finish(event));handle.addEventListener('pointercancel',event=>finish(event,true));handle.addEventListener('lostpointercapture',event=>finish(event,true));
   handle.addEventListener('keydown',event=>{if(!editing()||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key))return;event.preventDefault();const box=card.getBoundingClientRect(),step=event.shiftKey?40:12;sizes[id]=geometry(box,event.key==='ArrowLeft'?-step:event.key==='ArrowRight'?step:0,event.key==='ArrowUp'?-step:event.key==='ArrowDown'?step:0,card.parentElement.clientWidth);paint(card);save(key,sizes);});
   handle.addEventListener('dblclick',()=>{sizes[id]={fraction:null,height:null};paint(card);save(key,sizes);});
  }
  if('ResizeObserver' in window && cards[0]?.parentElement)new ResizeObserver(apply).observe(cards[0].parentElement);
  apply();return {cancel(){if(drag)finish({pointerId:drag.pointer},true);},apply};
 }
 window.PcDeckLayout={normalize,geometry,create};
})();
