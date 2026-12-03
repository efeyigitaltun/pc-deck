/* Lightweight full-card precipitation over local weather photographs. */
(() => {
  'use strict';
  function create(canvas){
    const context=canvas?.getContext?.('2d');if(!context)return {update(){}};
    let kind='cloud',visible=false,frame=0,last=0,width=0,height=0,particles=[],staticPainted=false;
    const reduced=()=>window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    function resize(){const box=canvas.getBoundingClientRect(),ratio=Math.min(window.devicePixelRatio||1,2);width=box.width;height=box.height;canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);context.setTransform(ratio,0,0,ratio,0,0);staticPainted=false;particles=Array.from({length:Math.max(16,Math.min(110,Math.round(width*height/2500)))},()=>({x:Math.random()*width,y:Math.random()*height,z:.4+Math.random()*.6,phase:Math.random()*Math.PI*2}));}
    function draw(now){
      frame=0;if(!visible||!['rain','storm','snow'].includes(kind))return;
      if(!width||!height)resize();
      const elapsed=Math.min((now-last)/1000||.016,.05);last=now;
      context.clearRect(0,0,width,height);
      if(kind==='storm' && Math.sin(now/1800)>.995){context.fillStyle='rgba(222,234,255,.08)';context.fillRect(0,0,width,height);}
      for(const particle of particles){
        const snow=kind==='snow',speed=snow?22+particle.z*20:340+particle.z*260;
        particle.y+=speed*elapsed;particle.x+=(snow?Math.sin(now/1200+particle.phase)*9:-speed*.14)*elapsed;
        if(particle.y>height+20){particle.y=-20;particle.x=Math.random()*width;}if(particle.x<-20)particle.x=width+10;
        if(snow){context.fillStyle=`rgba(244,249,255,${.3+particle.z*.5})`;context.beginPath();context.arc(particle.x,particle.y,1+particle.z*2,0,Math.PI*2);context.fill();}
        else{context.strokeStyle=`rgba(211,232,249,${.12+particle.z*.28})`;context.lineWidth=.6+particle.z*.7;context.beginPath();context.moveTo(particle.x,particle.y);context.lineTo(particle.x-2-particle.z*2,particle.y+8+particle.z*13);context.stroke();}
      }
      staticPainted=true;if(!reduced())frame=requestAnimationFrame(draw);
    }
    function update(next,active){
      const changed=kind!==next;kind=next;visible=active;
      if(!visible||!['rain','storm','snow'].includes(kind)){cancelAnimationFrame(frame);frame=0;staticPainted=false;context.clearRect(0,0,width,height);return;}
      if(changed){particles=[];resize();}
      if(!frame && !(reduced()&&staticPainted)){last=performance.now();frame=requestAnimationFrame(draw);}
    }
    if('ResizeObserver' in window)new ResizeObserver(resize).observe(canvas);
    document.addEventListener('visibilitychange',()=>{if(document.hidden){cancelAnimationFrame(frame);frame=0;}});
    return {update};
  }
  window.PcDeckWeatherEffects={create};
})();
