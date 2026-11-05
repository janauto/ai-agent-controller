// A guided, cancellable walkthrough uses the same actions as physical input.
export function setupDemo(api) {
  const button=document.querySelector('#play-demo');
  let generation=0,running=false;
  function cancel(){
    if(!running)return;
    generation++;running=false;
    for(const id of ['left','voice','draw'])api.end(id,'demo',true);
    button.textContent='演示一遍 ↗';button.setAttribute('aria-pressed','false');
  }
  button.addEventListener('click',async()=>{
    if(running){cancel();api.status('演示已停止，可继续手动操作。');return;}
    api.stop();api.clear();running=true;
    const token=++generation;
    button.textContent='停止演示 ■';button.setAttribute('aria-pressed','true');
    const pause=async(ms)=>{await new Promise(r=>setTimeout(r,ms));return token===generation;};
    api.start('left','demo');if(!await pause(180))return;api.end('left','demo');
    if(!await pause(350))return;
    api.start('draw','demo');if(!await pause(250))return;
    for(let i=0;i<=72;i++){
      const a=i/72*Math.PI*2;
      const x=.76+Math.cos(a)*.17,y=.55+Math.sin(a)*.27;
      api.cursor(x,y);api.point(x,y);
      if(!await pause(22))return;
    }
    api.end('draw','demo');if(!await pause(400))return;
    api.start('voice','demo');if(!await pause(1700))return;api.end('voice','demo');
    if(!await pause(650))return;
    api.start('voice','demo');if(!await pause(70))return;api.end('voice','demo');
    if(!await pause(100))return;
    api.start('voice','demo');if(!await pause(70))return;api.end('voice','demo');
    running=false;button.textContent='演示一遍 ↗';button.setAttribute('aria-pressed','false');
    api.status('演示完成：选择 → 圈画 → 语音 → 双击居中。');
  });
  document.addEventListener('pointerdown',e=>{
    if(e.target.closest('#play-demo'))return;
    if(e.target.closest('[data-action], [data-inspector], #reset-all, #clear-drawing, #screen, #stage canvas'))cancel();
  },true);
  document.addEventListener('keydown',e=>{if(!e.repeat)cancel();},true);
  window.addEventListener('blur',cancel);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel();});
  window.addEventListener('pagehide',cancel);
  return {cancel};
}
