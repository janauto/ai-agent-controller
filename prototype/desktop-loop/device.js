// Proposed timing, not measurements of the real controller.
export const CONFIG={debounce:8,gripHold:180,voiceHold:300,rightHold:240,doubleTap:300,deleteDelay:600,deleteRepeat:110,arrowDwell:65,arrowDelay:480,arrowRepeat:120,enterAngle:6,exitAngle:3};
export function sector(x,y,threshold=CONFIG.enterAngle){
  if(Math.max(Math.abs(x),Math.abs(y))<threshold)return null;
  if(Math.abs(Math.abs(x)-Math.abs(y))<Math.max(Math.abs(x),Math.abs(y))*.2)return null;
  return Math.abs(x)>Math.abs(y)?x<0?'left':'right':y<0?'up':'down';
}
export class Device {
  constructor(emit=()=>{}){this.emit=emit;this.mode='pointer';this.connected=true;this.focusValid=true;this.overlay=false;this.composing=false;this.held=new Map();this.quarantine=new Set();this.lastVoiceTap=-Infinity;this.pendingTap=Infinity;this.shift=false;this.selectionLock=false;this.word=false;this.axis={x:0,y:0,dir:null,at:0,sent:false,next:Infinity};this.sequence=0;}
  output(type,payload={}){this.emit({type,sequence:++this.sequence,mode:this.mode,...payload});}
  down(key,now=performance.now()){
    if(this.held.has(key)||this.quarantine.has(key))return;
    this.pendingTap=Infinity;
    if(key!=='V')this.lastVoiceTap=-Infinity;
    if(!this.connected){this.output('blocked',{reason:'设备未连接'});return;}
    if(this.overlay){if(key==='L'||key==='R'){this.quarantine.add(key);this.output(key==='L'?'confirm':'cancel-overlay',{source:key});}return;}
    if(!this.focusValid){this.output('blocked',{reason:'目标应用失焦，请重新选定目标'});return;}
    // Voice and drawing consume the other keys. G + arrows is the sole modifier chord.
    const voice=this.held.get('V');
    if(voice||(this.mode==='pointer'&&this.held.size)){this.output('blocked',{reason:'请先松开当前控件'});return;}
    if(key==='V'&&this.held.size){this.output('blocked',{reason:'请先松开其他按键再说话'});return;}
    if(this.mode==='keyboard'&&this.held.size&&!(key==='L'&&this.held.get('G')?.active)){
      this.output('blocked',{reason:'只支持背键长按配合方向或回车；先松开其他键'});return;
    }
    const entry={at:now,active:false,next:Infinity};this.held.set(key,entry);
    this.output('edge',{source:key,edge:'down',debounce:CONFIG.debounce});
    if(key==='L'){if(this.mode==='keyboard')this.key('Enter',key);else this.output('mouse',{button:'left',source:key});}
    if(key==='R'&&this.mode==='keyboard'){this.key('Backspace',key,{shift:false,word:false});entry.next=now+CONFIG.deleteDelay;}
  }
  up(key,now=performance.now()){
    this.quarantine.delete(key);const h=this.held.get(key);if(!h)return;this.held.delete(key);
    this.output('edge',{source:key,edge:'up'});
    if(key==='G'){
      if(h.active){if(this.mode==='keyboard'){this.shift=false;this.output('modifier',{shift:false});}else this.output('draw-end');}
      else if(this.connected&&this.focusValid){this.mode=this.mode==='pointer'?'keyboard':'pointer';this.selectionLock=false;this.word=false;this.neutral();this.output('mode',{source:'G 短按',feedback:'两次短反馈'});}
    }
    if(key==='V'){
      if(h.active){this.lastVoiceTap=-Infinity;this.overlay=true;this.output('voice-preview');}
      else if(now-this.lastVoiceTap<=CONFIG.doubleTap){this.lastVoiceTap=-Infinity;this.neutral();this.output('recenter',{source:'V 双击'});}
      else{this.lastVoiceTap=now;this.pendingTap=now+CONFIG.doubleTap;this.output('tap',{source:'V',hint:'短按将打开指令条；再次短按居中'});}
    }
    if(key==='R'&&this.mode==='pointer'){
      if(h.active)this.output('gesture',{direction:sector(this.axis.x,this.axis.y),source:'R 长按'});
      else this.output('mouse',{button:'right',source:key});
      this.neutral();
    }
  }
  key(key,source='屏幕键盘条',extra={}){
    if(!this.connected||!this.focusValid||this.overlay){this.output('blocked',{reason:'当前目标不可接收按键'});return;}
    const selecting=['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End','PageUp','PageDown'].includes(key);
    this.output('key',{key,source,shift:(this.shift&&(selecting||key==='Enter'))||(this.selectionLock&&selecting),word:this.word,...extra});
  }
  tilt(x,y,now=performance.now()){
    if(!this.connected||!this.focusValid||(this.overlay&&this.overlay!=='commands'))return;
    this.axis.x=x;this.axis.y=y;
    if(Math.max(Math.abs(x),Math.abs(y))<=CONFIG.exitAngle){this.neutral();return;}
    const retained=this.axis.dir&&sector(x,y,CONFIG.exitAngle)===this.axis.dir;
    const dir=retained?this.axis.dir:sector(x,y);
    if(dir!==this.axis.dir){this.axis.dir=dir;this.axis.at=now;this.axis.sent=false;this.axis.next=Infinity;}
  }
  neutral(){this.axis={x:0,y:0,dir:null,at:0,sent:false,next:Infinity};}
  tick(now=performance.now()){
    if(!this.connected||!this.focusValid)return;
    if(now>=this.pendingTap&&!this.held.has('V')){this.pendingTap=Infinity;this.lastVoiceTap=-Infinity;this.overlay='commands';this.neutral();this.output('command-open',{source:'V 短按'});}
    if(this.overlay&&this.overlay!=='commands')return;
    for(const [key,h] of this.held){
      if(key==='G'&&!h.active&&now-h.at>=CONFIG.gripHold){h.active=true;if(this.mode==='keyboard'){this.shift=true;this.output('modifier',{shift:true,source:'G 长按'});}else this.output('draw-start',{source:'G 长按'});}
      if(key==='V'&&!h.active&&now-h.at>=CONFIG.voiceHold){h.active=true;this.lastVoiceTap=-Infinity;this.neutral();this.output('voice-start',{source:'V 长按'});}
      if(key==='R'&&this.mode==='pointer'&&!h.active&&now-h.at>=CONFIG.rightHold){h.active=true;this.neutral();this.output('gesture-start',{source:'R 长按'});}
      if(key==='R'&&this.mode==='keyboard'&&now>=h.next){h.next=now+CONFIG.deleteRepeat;this.key('Backspace','R 保持',{repeat:true,shift:false,word:false});}
    }
    if((this.mode!=='keyboard'&&this.overlay!=='commands')||this.held.has('V')||this.held.has('R'))return;
    const a=this.axis;if(!a.dir)return;
    const move=(repeat=false)=>{if(this.overlay==='commands')this.output('menu-step',{direction:a.dir,repeat,source:'IMU'});else this.key('Arrow'+({left:'Left',right:'Right',up:'Up',down:'Down'}[a.dir]),repeat?'IMU 持续偏转':'IMU '+a.dir,{repeat});};
    if(!a.sent&&now-a.at>=CONFIG.arrowDwell){a.sent=true;a.next=now+CONFIG.arrowDelay;move();}
    else if(a.sent&&now>=a.next){a.next=now+CONFIG.arrowRepeat;move(true);}
  }
  cancel(reason='取消'){
    for(const key of this.held.keys())this.quarantine.add(key);
    this.held.clear();this.shift=false;this.selectionLock=false;this.word=false;this.overlay=false;this.lastVoiceTap=-Infinity;this.pendingTap=Infinity;this.mode='pointer';this.neutral();this.output('release-all',{reason});
  }
  disconnect(){this.cancel('设备断连：释放全部按键，不补发旧事件');this.connected=false;this.output('connection',{connected:false});}
  reconnect(){this.connected=true;this.cancel('重新连接：回到指向层，需主动重新进入键盘层');this.output('connection',{connected:true});}
  loseFocus(){this.cancel('目标应用失焦：停发、释放、取消预览');this.focusValid=false;this.output('focus',{valid:false});}
  restoreFocus(){this.focusValid=true;this.output('focus',{valid:true});}
}

// Every discrete packet releases key and modifiers in reverse order; the host
// owns repeat. Firmware must not emit a second HID keyboard event in this mode.
export function packet(key,{shift=false,word=false,os='mac',command:commandHeld=false}={}){
  const command=os==='mac'?'Meta':'Control';let keys=[];
  const shortcuts={Copy:[command,'KeyC'],Paste:[command,'KeyV'],Cut:[command,'KeyX'],SelectAll:[command,'KeyA'],Undo:[command,'KeyZ'],Redo:os==='mac'?[command,'Shift','KeyZ']:['Control','KeyY'],Home:os==='mac'?['Meta','ArrowLeft']:['Home'],End:os==='mac'?['Meta','ArrowRight']:['End'],InsertTab:['Tab'],Space:['Space']};
  keys=shortcuts[key]?[...shortcuts[key]]:[key];
  if(word&&['ArrowLeft','ArrowRight'].includes(key))keys.unshift(os==='mac'?'Alt':'Control');
  if(commandHeld&&!keys.includes(command))keys.unshift(command);
  if(shift&&!keys.includes('Shift'))keys.unshift('Shift');
  return [...keys.map(k=>({key:k,edge:'down'})),...[...keys].reverse().map(k=>({key:k,edge:'up'}))];
}
