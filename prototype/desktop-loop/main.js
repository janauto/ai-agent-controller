import {Device,CONFIG,packet} from './device.js';
import {createDocument,range,place,replace,adopt,edit,position,graphemes} from './editor.js';
import {mountController} from '../desktop/vendor/controller-id06.js';
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const model=mountController($('#model'));
const initialText='验证四个按键的键盘输入。\n删除这一行末尾的多余字字\n下一步：测试回车、方向与选区。';
let docs,scenario='document',target='body',device,ready=false,os='mac',clipboard='',messages=[],sendByEnter=true,ime=false,imeIndex=0,imeBuffer='jianpan',overlayKind='',menuIndex=0,voiceText='',voiceToken='',region=null,drawPoints=[],eventCount=0,demoRun=0,demoActive=false,wasEditing=false,visited=false,pointerControl=new Map(),arrowPointers=new Map(),lastPointed=null,rendering=false;
const candidates=['键盘','键位','键帽'];
const commands=[
  ['Delete','⌦','向前删除'],['Tab','⇥','下一焦点'],['ShiftTab','⇤','上一焦点'],['Escape','esc','取消 / Esc'],['Space','␣','空格'],
  ['Home','↖','行首'],['End','↘','行尾'],['PageUp','⇞','上翻页'],['PageDown','⇟','下翻页'],['ShiftEnter','⇧ ↵','Shift+Enter'],
  ['SelectAll','全选','选择全部'],['Copy','复制','演示剪贴板'],['Cut','剪切','剪切选区'],['Paste','粘贴','粘贴内容'],['Undo','↶','撤销'],
  ['Redo','↷','重做'],['SelectLock','⇧','选择锁定'],['WordLock','词','按词移动'],['Enter','↵','回车'],['CommandEnter','⌘ ↵','Cmd/Ctrl+Enter']
];
const targetLabels={body:'便笺正文',title:'项目名称',owner:'负责人',tag:'项目标签',chat:'对话输入框'};
const scenarioFields={document:['body'],form:['title','owner','tag'],chat:['chat']};
function current(){return docs[target];}
function status(text){$('#status').textContent=text;}
function log(text){eventCount++;$('#event-count').textContent=eventCount;const row=document.createElement('div');row.className='event-row';row.innerHTML=`<em>${String(eventCount).padStart(3,'0')}</em><span>${esc(text)}</span>`;$('#event-log').prepend(row);while($('#event-log').children.length>25)$('#event-log').lastChild.remove();}
function feedback(text){$('#flow-feedback').textContent=text;}
function routeLabel(){return device.overlay?'指令界面 → 截获按键':`${device.mode==='keyboard'?'键盘层':'指向层'} → ${targetLabels[target]}`;}
function displayPacket(events){return events.map(x=>`${x.edge==='down'?'↓':'↑'}${x.key.replace('Arrow','')}`).join(' ');}
function outputName(key,e={}){return (e.command?(os==='mac'?'Cmd + ':'Ctrl + '):'')+(e.shift?'Shift + ':'')+(e.word&&['ArrowLeft','ArrowRight'].includes(key)?(os==='mac'?'Option + ':'Ctrl + '):'')+key;}
function fieldElement(){return $(`[data-field="${target}"]`);}
function syncSelection(){if(rendering)return;const el=fieldElement();if(document.activeElement===el){const a=el.selectionDirection==='backward'?el.selectionEnd:el.selectionStart,f=el.selectionDirection==='backward'?el.selectionStart:el.selectionEnd;if(a!==current().anchor||f!==current().focus)place(current(),a,f);}}
function paintDocuments(focus=false){
  rendering=true;
  for(const el of $$('[data-field]')){const d=docs[el.dataset.field];if(el.value!==d.text)el.value=d.text;el.classList.toggle('target-active',el.dataset.field===target);}
  const el=fieldElement(),d=current(),r=range(d);
  if(el){el.setSelectionRange(r.start,r.end,d.focus<d.anchor?'backward':'forward');if(focus&&!device.overlay&&device.focusValid)el.focus({preventScroll:true});}
  rendering=false;paintState();
}
function paintState(){
  if(!ready)return;
  const keyboard=device.mode==='keyboard',overlay=!!device.overlay;
  $('#mode-name').textContent=!device.connected?'设备断连':!device.focusValid?'目标失焦':overlay?'指令焦点':keyboard?'键盘层':'指向层';
  $('#mode-sub').textContent=!device.connected?'OFFLINE':overlay?'COMMAND':keyboard?'KEYBOARD':'POINT';
  $('#mode-chip').classList.toggle('keyboard',keyboard&&!overlay);$('#mode-chip').classList.toggle('overlay',overlay);
  $('#connection').textContent=device.connected?'● 模拟连接':'○ 未连接';
  $('#map-L').textContent=overlay?'确认当前指令':keyboard?device.shift?'Shift + Enter':'回车 Enter':'鼠标左键';
  $('#map-R').textContent=overlay?'取消并返回':keyboard?'退格 · 按住连续删除':'右键 / 方向手势';
  $('#map-V').textContent='短按指令 · 长按语音';
  $('#map-G').textContent=overlay?'暂不路由到应用':keyboard?'短按退出 · 长按选字':'短按键盘 · 长按圈画';
  for(const el of $$('[data-key]'))el.classList.toggle('held',device.held.has(el.dataset.key));
  const p=position(current()),r=range(current());
  $('#target-name').textContent=device.focusValid?targetLabels[target]:'无有效目标';
  $('#caret-state').textContent=`第 ${p.line} 行 · 第 ${p.column} 列`;
  $('#selection-state').textContent=r.start!==r.end?`已选 ${graphemes(current().text.slice(r.start,r.end)).length} 字符`:(device.shift||device.selectionLock?'Shift 选择已启用':'未选择文字');
  $('#context-behavior').textContent=ime?'Enter = 确认输入法候选':scenario==='chat'?(sendByEnter?'Enter = 发送 / Shift+Enter = 换行':'Enter = 换行 / Cmd/Ctrl+Enter = 发送'):scenario==='form'?'Enter = 当前字段确认':'Enter = 换行';
  $('#layer-bar').classList.toggle('keyboard',keyboard);
  $('#layer-bar-title').textContent=overlay?'焦点在指令界面，后台文本不会收到方向或回车':keyboard?'L ↵ 回车 · R ⌫ 退格 · 手腕 ↑↓←→ 光标':'先指向要操作的内容';
  $('#layer-bar-copy').textContent=overlay?'L 确认，R 取消；退出后恢复原来的目标与选区。':keyboard?'G 长按 + 方向选字；V 短按打开更多按键。G 短按退出。':'G 短按进入键盘层；G 长按仍然是圈画。';
  if(keyboard&&!overlay&&(device.selectionLock||device.word))$('#layer-bar-copy').textContent=`${device.selectionLock?'[Shift 选择锁定已开启] ':''}${device.word?'[按词移动已开启] ':''}V 指令条可关闭；G 退出时清除。`;
  $('#enter-keyboard').innerHTML=keyboard?'退出键盘层 <kbd>G</kbd>':'进入键盘层 <kbd>G</kbd>';
  $('#disconnect').textContent=device.connected?'模拟断连':'重新连接';$('#disconnect').classList.toggle('on',!device.connected);
  $('#lose-focus').textContent=device.focusValid?'模拟失焦':'恢复目标';$('#lose-focus').classList.toggle('on',!device.focusValid);
  $('#ime-toggle').classList.toggle('on',ime);$('#ime-toggle').textContent=ime?'取消候选':'输入法候选';
  $('#imu-angle').textContent=`${device.axis.x.toFixed(0)}° / ${device.axis.y.toFixed(0)}°`;
  $('#imu-dot').style.transform=`translate(${device.axis.x*3}px,${device.axis.y*3}px)`;
  $('#step-keyboard').classList.toggle('done',wasEditing);$('#step-edit').classList.toggle('done',visited);$('#step-return').classList.toggle('done',wasEditing&&visited&&!keyboard&&!overlay);
}
function paintIME(){
  $('#ime-box').hidden=!ime;$('#ime-preedit').textContent=imeBuffer;
  $('#ime-candidates').innerHTML=candidates.map((x,i)=>`<button data-candidate="${i}" class="${i===imeIndex?'active':''}">${i+1} ${x}</button>`).join('');paintState();
}
function setIME(value){ime=value;device.composing=value;imeIndex=0;imeBuffer='jianpan';paintIME();status(value?'已模拟输入法候选：Enter 只确认候选，不触发应用换行或发送。':'输入法候选已取消，正文保持不变。');}
function renderApp(){
  const label=targetLabels[target];
  if(scenario==='document'){
    $('#app-name').textContent='NOTES / 工作便笺';$('#app-content').innerHTML=`<p class="eyebrow">INPUT EXPERIMENT / 01</p><h2>让一个动作，有明确的结果。</h2><p class="meta">可以直接编辑。试着删掉多余的「字」，再按一次回车。</p><label class="editor-label" for="field-body">便笺正文 <span>EDITABLE</span></label><textarea class="target-field" id="field-body" data-field="body" aria-label="便笺正文" wrap="off" spellcheck="false"></textarea><div class="document-help"><code>⌫</code> 删光标前方 &nbsp; <code>⌦</code> 删光标后方 &nbsp; <code>⇧ + ← →</code> 选择文字</div>`;
  }else if(scenario==='form'){
    $('#app-name').textContent='FORM / 项目信息';$('#app-content').innerHTML=`<p class="eyebrow">INPUT EXPERIMENT / 02</p><h2>Tab 移动的是焦点。</h2><p class="meta">方向键移动字段内光标，Tab / Shift+Tab 在字段之间移动。</p>${['title','owner','tag'].map(id=>`<label class="form-field" for="field-${id}">${targetLabels[id]}<input class="target-field" id="field-${id}" data-field="${id}" aria-label="${targetLabels[id]}" spellcheck="false"></label>`).join('')}<p class="form-foot" id="form-result">单行字段的 Enter 在此示例中只确认字段，不创建换行。</p>`;
  }else{
    $('#app-name').textContent='CHAT / 本地对话';$('#app-content').innerHTML=`<p class="eyebrow">INPUT EXPERIMENT / 03</p><h2>回车是什么，由应用决定。</h2><label class="chat-mode">当前应用规则<select id="chat-rule"><option value="send" ${sendByEnter?'selected':''}>Enter 发送</option><option value="newline" ${!sendByEnter?'selected':''}>Enter 换行</option></select></label><div class="chat-messages" id="chat-messages"></div><label class="editor-label" for="field-chat">对话输入框 <span>未连接任何消息服务</span></label><div class="chat-composer"><textarea id="field-chat" class="target-field" data-field="chat" aria-label="对话输入框" wrap="off" spellcheck="false"></textarea></div><p class="chat-label">这里的发送只创建一条本地气泡，不会对外发送。</p>`;
    paintMessages();
  }
  paintDocuments();$('#flow-route').textContent=`${device.mode==='keyboard'?'键盘层':'指向层'} → ${label}`;
}
function paintMessages(){if(!$('#chat-messages'))return;$('#chat-messages').innerHTML='<div class="chat-message">试试 L 回车，以及 G 长按 + L 的 Shift+Enter。</div>'+messages.map(x=>`<div class="chat-message user">${esc(x)}</div>`).join('');$('#chat-messages').scrollTop=$('#chat-messages').scrollHeight;}
function changeScenario(next){
  stopDemo();device.cancel('切换应用：退出键盘层，重新捕获目标');clearRegion();setIME(false);scenario=next;target=scenarioFields[next][0];device.focusValid=true;
  $$('[data-scenario]').forEach(e=>{e.classList.toggle('active',e.dataset.scenario===next);e.setAttribute('aria-pressed',e.dataset.scenario===next);});
  $('#task-title').textContent=next==='document'?'G 短按进入 → 手腕移动光标 → R 删除 → L 回车':next==='form'?'V 短按打开指令条 → 选择 Tab → L → 焦点到下一字段':'同一个 Enter，在对话里可能发送；Shift+Enter 才换行';
  renderApp();status('已切换应用。先放置光标，再短按 G 进入键盘层。');
}
function applyKey(e){
  const d=current(),before=d.text,selectionBefore=range(d),oldPosition=position(d);let key=e.key,result='',changed=false;
  const events=packet(key,{...e,os});$('#flow-physical').textContent=e.source||'屏幕指令';$('#flow-firmware').textContent=`seq ${e.sequence} · ${e.source?.startsWith('IMU')?'方向阈值已满足':'有效事件'}（模拟）`;
  $('#flow-route').textContent=ime?'键盘事件 → 输入法候选':`${device.mode==='keyboard'?'键盘层':'显式指令'} → ${targetLabels[target]}`;
  $('#flow-packet').textContent=displayPacket(events);$('#last-key').textContent=outputName(key,e);$('#key-release').textContent='待释放按键：0 · 每次输出均已成对释放';
  if(ime){
    if(key==='Enter'){replace(d,candidates[imeIndex]);ime=false;device.composing=false;changed=true;result='候选已上屏；没有向应用补发 Enter';}
    else if(key.startsWith('Arrow')){imeIndex=(imeIndex+(['ArrowLeft','ArrowUp'].includes(key)?-1:1)+candidates.length)%candidates.length;result='仅移动输入法候选，文档光标未移动';}
    else if(key==='Backspace'){imeBuffer=imeBuffer.slice(0,-1);if(!imeBuffer){ime=false;device.composing=false;}result='仅删除拼音组合中的字符';}
    else if(key==='Escape'){ime=false;device.composing=false;result='取消未提交候选，正文保留';}
    else result='此演示的输入法仅处理 Enter、方向、退格和 Esc';
    paintIME();
  }else if(key==='Tab'){
    const fields=scenarioFields[scenario],at=fields.indexOf(target);target=fields[(at+(e.shift?-1:1)+fields.length)%fields.length];device.selectionLock=false;device.word=false;
    result=fields.length>1?`目标焦点 → ${targetLabels[target]}`:'此沙盒只有一个可编辑字段；焦点保持在正文';
  }else if(key==='Copy'||key==='Cut'){
    const selected=d.text.slice(selectionBefore.start,selectionBefore.end);if(selected){clipboard=selected;if(key==='Cut')changed=replace(d,'');result=`${key==='Cut'?'剪切':'复制'} ${graphemes(clipboard).length} 字符到演示剪贴板`;}else result='未选择文字，没有修改演示剪贴板';
  }else if(key==='Paste'){changed=clipboard?replace(d,clipboard):false;result=clipboard?'已粘贴演示剪贴板，可撤销':'演示剪贴板为空；未读取系统剪贴板';}
  else if(key==='Enter'&&scenario==='chat'&&((sendByEnter&&!e.shift)||(!sendByEnter&&e.command))){
    if(d.text.trim()){messages.push(d.text);place(d,0,d.text.length);replace(d,'');paintMessages();changed=true;result='此应用收到 Enter → 创建本地消息气泡（未联网）';}else result='输入为空，不发送';
  }else if(key==='Enter'&&scenario==='form'){result=`已确认「${targetLabels[target]}」：${d.text||'（空）'}`;$('#form-result').textContent=result;}
  else if(['Copy','Cut','Paste'].includes(key)){}else{
    changed=edit(d,key,e);const afterPosition=position(d);
    if(key==='Enter')result='插入换行；未执行发送或确认按钮';
    else if(key==='Backspace'||key==='Delete')result=before!==d.text?`${key==='Backspace'?'向后退格':'向前删除'}：${graphemes(before).length} → ${graphemes(d.text).length} 字符`:'已到边界，没有可删除内容';
    else if(key==='Undo'||key==='Redo')result=changed?`${key==='Undo'?'撤销':'重做'}成功，内容与选区已恢复`:'没有可恢复的编辑步骤';
    else if(key==='Escape')result='向目标应用发送 Esc；清除选区，仍处于键盘层';
    else if(key==='SelectAll')result=`全选 ${graphemes(d.text).length} 字符`;
    else if(key.startsWith('Arrow')||['Home','End','PageUp','PageDown'].includes(key))result=`光标 ${oldPosition.line}:${oldPosition.column} → ${afterPosition.line}:${afterPosition.column}${e.shift?' · 扩展文字选区':''}`;
    else result=changed?'内容已更新，可撤销':'当前位置没有变化';
  }
  if(before!==d.text||changed){visited=true;clearRegion();}
  $('#flow-result').textContent=result;feedback(e.repeat?'连发中 · 不逐次振动':device.mode==='keyboard'?'键盘层琥珀灯 · 结果在目标中可见':'当前模式保持 · 屏幕显示结果');
  log(`${outputName(key,e)} → ${result}`);status(result);paintDocuments(true);
}
function clearRegion(){region=null;drawPoints=[];$('#ink-path').setAttribute('d','');$('#draw-badge').hidden=true;}
function modalHead(title,description){return `<div class="modal-header"><div><h2 id="modal-title">${title}</h2><p>${description}</p></div><button data-close>R / 取消</button></div>`;}
function showModal(html,kind){
  overlayKind=kind;device.overlay=kind==='commands'||kind==='apps'?'commands':true;device.neutral();$('#modal-backdrop').hidden=false;$('#modal').innerHTML=html;paintState();
  // The saved target owns text; the visible dialog owns native keyboard focus.
  $('#modal').querySelector(kind==='voice'?'#voice-text':kind==='apps'?'[data-app]':'[data-command]')?.focus({preventScroll:true});
}
function closeModal(message='已返回原目标，光标与选区保留。'){
  device.overlay=false;device.neutral();overlayKind='';$('#modal-backdrop').hidden=true;$('#modal').innerHTML='';$('#listening').hidden=true;voiceToken='';paintDocuments(true);status(message);
}
function openCommands(){
  if(!device.connected||!device.focusValid)return;syncSelection();menuIndex=0;
  showModal(modalHead('更多键盘指令','手腕方向移动高亮，L 执行，R 取消')+`<div class="modal-context">焦点临时交给指令条；原目标「${targetLabels[target]}」与选区已保存</div><div class="command-grid">${commands.map(([id,symbol,label],i)=>`<button data-command="${id}" class="${i===menuIndex?'selected':''}"><b>${id==='CommandEnter'&&os==='windows'?'Ctrl ↵':symbol}</b><small>${label}</small></button>`).join('')}</div><div class="modal-footer"><span><kbd>↑↓←→</kbd> 仅选择指令，不移动正文光标</span><span><kbd>L</kbd> 执行　<kbd>R</kbd> 返回</span></div>`,'commands');
  $('#flow-route').textContent='指令条拥有方向与 L / R；后台不接收按键';$('#flow-packet').textContent='拦截 · 不向目标发送 Enter';$('#flow-result').textContent='20 个指令可仅靠手腕 + L / R 选择';feedback('指令焦点青绿灯 · 一次进入提示');status('指令条已打开。方向只移动高亮；L 执行后回到原目标。');log('V 短按 → 指令条取得焦点');
}
function runCommand(id){
  if(id==='SelectLock'||id==='WordLock'){
    closeModal();if(device.mode!=='keyboard')hardwareTap('G');
    if(id==='SelectLock')device.selectionLock=!device.selectionLock;else device.word=!device.word;
    closeModal(`${id==='SelectLock'?'Shift 选择锁定':'按词移动'}${id==='SelectLock'?(device.selectionLock?'已开启':'已关闭'):(device.word?'已开启':'已关闭')}，返回正文。`);paintState();log(`${id} → ${id==='SelectLock'?device.selectionLock:device.word}`);return;
  }
  const extra=id==='ShiftTab'||id==='ShiftEnter'?{shift:true}:id==='CommandEnter'?{command:true,shift:false}:id==='Backspace'||id==='Delete'?{shift:false}:{};
  closeModal();device.key(id==='ShiftTab'?'Tab':id==='ShiftEnter'||id==='CommandEnter'?'Enter':id,'指令条确认',extra);
}
function modalSelect(dir){
  if(overlayKind==='apps'){menuIndex=Math.max(0,Math.min(2,menuIndex+(['left','up'].includes(dir)?-1:1)));$$('[data-app]').forEach((el,i)=>el.classList.toggle('selected-app',i===menuIndex));$('#flow-result').textContent='待切换：'+['文本编辑','表单焦点','对话发送'][menuIndex];return;}
  const delta={left:-1,right:1,up:-5,down:5}[dir];menuIndex=Math.max(0,Math.min(commands.length-1,menuIndex+delta));
  $$('.command-grid button').forEach((el,i)=>el.classList.toggle('selected',i===menuIndex));$$('.command-grid button')[menuIndex]?.focus({preventScroll:true});$('#flow-route').textContent='方向 → 指令高亮；文档光标冻结';$('#flow-result').textContent=`待执行：${commands[menuIndex][2]}`;paintState();
}
function voicePreview(){
  if(voiceToken!==scenario+':'+target){closeModal('目标已经改变，语音转写已取消。');return;}
  voiceText='下一轮验证键盘层的连续操作。';
  const r=range(current());showModal(modalHead('先检查转写，再写入','语音示例 · 本页未使用麦克风')+`<div class="modal-context">目标：${targetLabels[target]} · ${r.start!==r.end?'替换当前文字选区':'插入当前光标位置'}${region?' · 附有圈画区域上下文':''}</div><div class="modal-body"><textarea id="voice-text" aria-label="可编辑的语音转写">${voiceText}</textarea><p>这一步的 L 表示「确认转写」，不会给后台应用发送 Enter。写入后保留原模式，用 R 改错、L 换行。</p><div class="modal-actions"><button class="secondary" data-close>取消</button><button class="primary" data-voice-confirm>确认写入 · L</button></div></div>`,'voice');
  $('#listening').hidden=true;$('#flow-route').textContent='语音转写 → 原目标快照 → 用户检查';$('#flow-packet').textContent='尚未注入文本或 Enter';$('#flow-result').textContent='等待确认；取消或失焦不会写入';log('V 松开 → 可编辑转写预览');
}
function confirmVoice(){
  if(voiceToken!==scenario+':'+target||!device.focusValid){closeModal('目标已改变，转写未写入。');return;}
  const text=$('#voice-text')?.value??voiceText;if(!text.trim()){status('转写为空，请先输入内容。');return;}
  replace(current(),text);clearRegion();visited=true;closeModal('转写已插入。L 现在恢复为原模式操作，不会自动触发。');
  $('#flow-packet').textContent=`TextInsert(${graphemes(text).length} 字符) · 无 Enter`;
  $('#flow-result').textContent='文本已写入原选区 / 光标；可撤销';$('#last-key').textContent='TextInsert';feedback('一次完成反馈 · 恢复原模式灯色');log('L 确认转写 → TextInsert → 恢复原任务');paintDocuments(true);
}
function handle(event){
  if(!ready)return;
  const e=event;
  if(e.type==='edge'){$('#flow-physical').textContent=`${e.source} ${e.edge==='down'?'按下':'松开'}`;$('#flow-firmware').textContent=`seq ${e.sequence} · 8 ms 去抖边沿（模拟）`;model.press({L:'left',R:'right',V:'voice',G:'draw'}[e.source],e.edge==='down');}
  if(e.type==='key')applyKey(e);
  if(e.type==='mode'){
    if(device.mode==='keyboard')wasEditing=true;
    $('#flow-route').textContent=routeLabel();$('#flow-packet').textContent='仅切换模式 · 不注入按键';$('#flow-result').textContent=device.mode==='keyboard'?'L / R / 手腕已成为键盘操作':'L / R / 手腕已恢复鼠标与指向';feedback(device.mode==='keyboard'?'琥珀灯 · 两次短触觉（建议）':'白灯 · 两次短触觉（建议）');log(`G 短按 → ${device.mode==='keyboard'?'键盘层':'指向层'}`);status(device.mode==='keyboard'?'键盘层：L 回车、R 退格、手腕方向移动光标。V 短按找更多按键。':'已退出键盘层。所有方向连发和修饰状态已停止。');paintDocuments(true);
  }
  if(e.type==='modifier'){$('#flow-route').textContent=e.shift?'G 保持 → 后续方向 / Enter 加 Shift':'G 松开 → 后续动作不带 Shift';log(e.shift?'G 长按 → Shift 意图启用':'G 松开 → Shift 意图释放');status(e.shift?'选字已启用：保持 G 再偏转方向；G + L 输出 Shift+Enter。':'已停止扩展选区，文字选择保留，可按 R 删除。');}
  if(e.type==='command-open')openCommands();
  if(e.type==='menu-step')modalSelect(e.direction);
  if(e.type==='confirm'){if(overlayKind==='commands')runCommand(commands[menuIndex][0]);else if(overlayKind==='voice')confirmVoice();else if(overlayKind==='apps'){const selected=['document','form','chat'][menuIndex%3];closeModal();changeScenario(selected);}else closeModal();}
  if(e.type==='cancel-overlay')closeModal('已取消指令界面，原目标与内容保持。');
  if(e.type==='tap'){status('扳机短按：等待双击窗口结束后打开指令条；再次短按可居中。');}
  if(e.type==='recenter'){$('#flow-route').textContent='重设中立姿态 · 清空方向连发';$('#flow-packet').textContent='未发送方向键';$('#flow-result').textContent='模拟指向已居中；文字光标位置不变';feedback('两次短反馈 · 原模式保持');status('中立位已重设。居中的是指向参考，不是文档插入点。');log('V 双击 → 指向归零 · 不输入语音 / Enter');}
  if(e.type==='voice-start'){voiceToken=scenario+':'+target;$('#listening').hidden=false;$('#flow-route').textContent='语音拥有输入 → 冻结方向输出';$('#flow-packet').textContent='尚未向目标输入文本';feedback('语音绿灯 · 一次开始反馈');status('语音示例输入中。松开扳机查看转写，不会立即写入目标。');}
  if(e.type==='voice-preview')voicePreview();
  if(e.type==='draw-start'){clearRegion();$('#draw-badge').hidden=false;status('保持 G，在正文上圈画。圈画是 AI 上下文，不是键盘文字选择。');}
  if(e.type==='draw-end'){
    $('#draw-badge').hidden=true;
    if(drawPoints.length>4){const xs=drawPoints.map(p=>p.x),ys=drawPoints.map(p=>p.y);const box={left:Math.min(...xs),right:Math.max(...xs),top:Math.min(...ys),bottom:Math.max(...ys)};const field=fieldElement().getBoundingClientRect(),stage=$('#desktop').getBoundingClientRect();
      if(box.right-box.left>24&&box.bottom-box.top>20&&box.right>field.left-stage.left&&box.left<field.right-stage.left&&box.bottom>field.top-stage.top&&box.top<field.bottom-stage.top){region={target,text:current().text};status('已保存圈画区域作为语音上下文。文字选区未改变；选字请进入键盘层用 G + 方向。');}else{clearRegion();status('区域太小或没有覆盖正文，请重新圈画。');}
    }else{clearRegion();status('没有有效圈画，未产生选区。');}
    $('#flow-result').textContent=region?'圈画上下文已保存；没有发送 Shift 或方向键':'没有有效上下文';log('G 长按结束 → '+(region?'区域上下文保留':'无有效区域'));
  }
  if(e.type==='gesture-start')status('保持 R，手腕左 / 右浏览导航，上切换应用，下打开指令条。');
  if(e.type==='gesture'){
    if(e.direction==='down')openCommands();else if(e.direction==='up')openApps();else status(e.direction?'当前目标是编辑应用，没有网页历史；这次手势不会变成文字方向键。':'手势回到中立或方向不明，已取消。');
    log(`R 方向手势 → ${e.direction||'取消'}`);
  }
  if(e.type==='mouse'){
    if(e.button==='right')openCommands();else{if(lastPointed?.matches('[data-field]'))target=lastPointed.dataset.field;paintDocuments(true);status(`鼠标左键 → ${targetLabels[target]}。短按 G 可切换为键盘输入。`);}
    $('#flow-route').textContent='指向层 → 鼠标事件';$('#flow-packet').textContent=`Mouse ${e.button} down / up（沙盒）`;log(`L/R → 鼠标 ${e.button}`);
  }
  if(e.type==='release-all'){
    device.overlay=false;overlayKind='';$('#modal-backdrop').hidden=true;$('#modal').innerHTML='';$('#listening').hidden=true;voiceToken='';clearRegion();ime=false;paintIME();
    for(const id of ['left','right','voice','draw'])model.press(id,false);
    $('#flow-route').textContent='中断 → 清空模式、连发、修饰键与预览';$('#flow-packet').textContent='ReleaseAll · 队列清空';$('#key-release').textContent='待释放按键：0 · 无补发';$('#flow-result').textContent=e.reason;feedback('退出增强模式 · 不重放在途事件');log('ReleaseAll → '+e.reason);status(e.reason);
  }
  if(e.type==='blocked'){status(e.reason);$('#flow-packet').textContent='未发送按键';$('#flow-result').textContent='未执行：'+e.reason;feedback('等待恢复，不重试旧事件');log('BLOCKED · '+e.reason);}
  if(e.type==='connection'||e.type==='focus')paintState();
  paintState();
}
function openApps(){menuIndex=0;showModal(modalHead('切换目标应用','方向移动高亮，L 打开，R 返回')+`<div class="modal-body">${['document','form','chat'].map((id,i)=>`<button class="secondary ${i===0?'selected-app':''}" data-app="${id}">${i+1} ${['文本编辑','表单焦点','对话发送'][i]}</button>`).join('')}<p>用方向选择应用；切换后退出键盘层，重新确认目标。</p></div>`,'apps');}
function hardwareTap(key){const t=performance.now();device.down(key,t);device.up(key,t+30);paintState();}
function neutral(){device.neutral();paintState();status('已回到中立区，方向连发停止。');}
function immediateDirection(dir){const [x,y]={left:[-9,0],right:[9,0],up:[0,-9],down:[0,9]}[dir];const now=performance.now();device.neutral();device.tilt(x,y,now-CONFIG.arrowDwell);device.tick(now);paintState();}
function ensureKeyboard(){if(!device.connected||!device.focusValid){status('先重新连接设备并恢复目标。');return false;}if(device.mode!=='keyboard')hardwareTap('G');return true;}
function loadCase(id){
  stopDemo();device.cancel('载入演示练习');clearRegion();
  if(id==='commands'){ensureKeyboard();openCommands();return;}
  scenario='document';target='body';$$('[data-scenario]').forEach(e=>e.classList.toggle('active',e.dataset.scenario===scenario));
  if(id==='delete'){docs.body=createDocument('左边甲｜右边乙');place(docs.body,3);$('#task-title').textContent='光标在「甲」之后：R 删除甲；V → ⌦ 删除光标后的「｜」。';}
  if(id==='select'){docs.body=createDocument('先圈画提供上下文，再用 Shift 方向选择文字。');place(docs.body,10);$('#task-title').textContent='G 按住超过 180 ms，再向右偏转；松开 G，按 R 删除选中文字。';}
  if(id==='voice'){docs.body=createDocument('下一步：');$('#task-title').textContent='V 长按语音 → 松开检查 → L 写入 → R 改错 → L 换行。';}
  renderApp();ensureKeyboard();paintDocuments(true);status('练习已准备。'+$('#task-title').textContent);
}
function reset(){
  stopDemo();if(device)device.cancel('重置沙盒');
  docs={body:createDocument(initialText),title:createDocument('AI KEY'),owner:createDocument('设计团队'),tag:createDocument('键盘交互'),chat:createDocument('请根据我选中的内容继续。')};
  place(docs.body,initialText.indexOf('\n',initialText.indexOf('\n')+1));
  scenario='document';target='body';clipboard='';messages=[];sendByEnter=true;ime=false;region=null;overlayKind='';wasEditing=false;visited=false;eventCount=0;$('#event-log').innerHTML='';$('#event-count').textContent='0';
  device=new Device(handle);ready=true;$('#modal-backdrop').hidden=true;$('#listening').hidden=true;paintIME();clearRegion();
  $$('[data-scenario]').forEach(e=>e.classList.toggle('active',e.dataset.scenario==='document'));
  $('#task-title').textContent='G 短按进入 → 手腕移动光标 → R 删除 → L 回车';$('#flow-physical').textContent='等待第一次输入';$('#flow-firmware').textContent='去抖 → 序号 → 上报';$('#flow-packet').textContent='等待 keydown / keyup';$('#flow-result').textContent='待确认结果';$('#flow-feedback').textContent='常态白灯 · 无触觉';$('#last-key').textContent='—';renderApp();status('准备就绪。光标已放在第二行末尾；短按 G，试试 R 和 L。');
}
function stopDemo(){if(!demoActive)return;demoActive=false;demoRun++;$('#demo').textContent='演示一遍 ▷';}
async function demo(){
  if(demoActive){stopDemo();device.cancel('自动演示已停止');return;}
  reset();demoActive=true;const token=++demoRun;$('#demo').textContent='停止演示 ■';
  const pause=async ms=>{await new Promise(r=>setTimeout(r,ms));return demoActive&&token===demoRun;};
  hardwareTap('G');if(!await pause(750))return;
  hardwareTap('R');if(!await pause(750))return;
  hardwareTap('L');if(!await pause(750))return;
  device.down('G');if(!await pause(250))return;immediateDirection('left');device.neutral();if(!await pause(700))return;device.up('G');
  if(!await pause(450))return;hardwareTap('V');if(!await pause(750))return;
  menuIndex=14;$$('.command-grid button').forEach((e,i)=>e.classList.toggle('selected',i===menuIndex));if(!await pause(850))return;hardwareTap('L');
  if(!await pause(850))return;hardwareTap('G');stopDemo();status('闭环演示完成：进入键盘 → 删除 → 换行 → 选字 → 指令条撤销 → 退出。');
}

const definitions={
  mapping:`<table><thead><tr><th>控件</th><th>指向层（默认）</th><th>键盘层（G 短按进入）</th><th>指令条 / 转写预览</th></tr></thead><tbody><tr><td>L · 拇指近键</td><td>鼠标左键，指向并选择</td><td><b>Enter</b>；G 已长按时发 Shift+Enter<br>不长按连发，避免重复换行或发送</td><td>确认当前指令 / 转写<br><b>不向后台补发 Enter</b></td></tr><tr><td>R · 拇指远键</td><td>轻点上下文菜单；长按方向手势</td><td><b>Backspace 向后退格</b><br>首个立即执行；600 ms 后开始连发</td><td>取消并返回原目标<br>不删除后台文字</td></tr><tr><td>V · 食指扳机</td><td colspan="2"><b>短按打开指令条</b>（等待 300 ms 双击窗口）；<b>长按语音</b>；<b>双击重设指向中立</b><br>长按或双击会吃掉单击动作，不会又开菜单又开麦</td><td>等待当前预览完成；L 确认 / R 取消</td></tr><tr><td>G · 无名指背键</td><td><b>短按进入键盘层</b><br>长按保持原有圈画功能</td><td><b>短按退出键盘层</b><br>长按启用 Shift；配合方向选字，配合 L 换行</td><td>不向应用发出 G 对应动作</td></tr><tr><td>手腕 / IMU</td><td>指向；R 按住后解释为浏览手势</td><td><b>四个 Arrow 键</b>；回中停止<br>G 保持或选择锁定时变成 Shift+Arrow</td><td>在指令条里只移动高亮<br>文字光标冻结</td></tr></tbody></table><p class="definition-note">新增的是背键短按和扳机单击的定义。只保留 G + 方向、G 长按 + L 两种易解释的组合；不增加 L+R、多击删除或隐形模式。圈画区域是 AI 上下文；Shift 方向产生的才是可删除、可复制的文字选区。</p>`,
  keys:`<table><thead><tr><th>需求</th><th>仅用硬件怎样完成</th><th>输出 / 反馈</th></tr></thead><tbody><tr><td>回车 / 换行</td><td>G 短按进键盘 → L</td><td>Enter；正文换行，单行字段确认，对话依当前应用规则处理</td></tr><tr><td>删前一个字符</td><td>键盘层 → R；按住可连续</td><td>Backspace；有文字选区先删选区，按字符簇处理中文与 emoji</td></tr><tr><td>删后一个字符</td><td>V 短按 → 指令条选 ⌦ → L</td><td>Delete（前向删除），与 Backspace 分开标注</td></tr><tr><td>上下左右</td><td>键盘层 → 手腕四向偏转</td><td>Arrow；进入方向走一步，保持连发，回中停止</td></tr><tr><td>精确选字</td><td>G 长按 + 方向；松 G 保留选区</td><td>每次成对输出 Shift+Arrow；松开后不再扩选</td></tr><tr><td>无需持续握键选字</td><td>V →「选择锁定」→ L；方向扩选；再次关闭</td><td>显式 Shift 锁定标识；模式退出、失焦或断连强制清除</td></tr><tr><td>Tab / Shift+Tab</td><td>V → 对应图标 → L</td><td>切换控件焦点；并非上下方向，也不默认等同插入缩进</td></tr><tr><td>行首 / 行尾</td><td>V → ↖ / ↘ → L</td><td>Mac 输出 Cmd+← / →；Windows 输出 Home / End</td></tr><tr><td>按词移动</td><td>V →「按词移动」开关 → L，再左右偏转</td><td>Mac Option+方向；Windows Ctrl+方向；真实分词依应用</td></tr><tr><td>复制 / 剪切 / 粘贴 / 全选</td><td>V → 指令 → L</td><td>Mac Cmd / Windows Ctrl + C / X / V / A；此页只操作演示剪贴板</td></tr><tr><td>撤销 / 重做</td><td>V → ↶ / ↷ → L</td><td>Cmd+Z / Cmd+Shift+Z，或 Ctrl+Z / Ctrl+Y；正文和选区恢复</td></tr><tr><td>Esc</td><td>指令条选 Esc → L</td><td>真正发给目标应用；与 R 取消本产品浮层、G 退出键盘层分开</td></tr></tbody></table><p class="definition-note">Enter 只是一个键事件，不统一改写成“确认”或“发送”。例如输入法候选打开时，先交给输入法确认候选，本轮不再给应用追加一次 Enter。本沙盒的 PageUp / Down 固定移动 4 个逻辑行；真实应用应接收原生按键决定滚动与光标行为。</p>`,
  timing:`<div class="timing-grid"><div class="rule-card"><h3>边沿：只识别一次</h3><p>固件去抖探索值 <code>8 ms</code>；使用序号、按下 / 松开和时间戳上报。增强模式只走一个主机解释器，固件不得再并发输出同一 HID 键。</p></div><div class="rule-card"><h3>短按与长按互斥</h3><p>G <code>180 ms</code>、V <code>300 ms</code>、R 手势 <code>240 ms</code>。超过阈值只执行长按语义，释放时不再补短按。G 没有双击动作。</p></div><div class="rule-card"><h3>扳机单击有明确等待</h3><p>V 短按后等 <code>300 ms</code> 再打开指令条。窗口内二次短按只居中；进入语音、其他控件操作、取消或失焦均撤销待发单击。</p></div><div class="rule-card"><h3>方向：稳定后走一步</h3><p>以进入层时的姿态为中立参考。进入方向 <code>6°</code>，退出 <code>3°</code>；稳定 <code>65 ms</code> 后走一步。对角方向不明确时停发。</p></div><div class="rule-card"><h3>连续操作由主机统一计时</h3><p>方向首步后 <code>480 ms</code> 开始每 <code>120 ms</code> 一次；退格首个立即，<code>600 ms</code> 后每 <code>110 ms</code> 一次。停顿恢复不追补旧次数。</p></div><div class="rule-card"><h3>哪些绝不连发</h3><p>Enter、发送、模式切换、菜单确认都只响应一次按下。每次键与修饰键按逆序释放；连续删除和方向不逐次振动，避免疲劳。</p></div></div><p class="definition-note">这些均为候选参数，并非量产规格。需要在真实 IMU 噪声、手型、按压力和屏幕距离下验证。此页圆盘可模拟方向阈值与连发，但不能证明实际控制精度。</p>`,
  failures:`<div class="failure-grid"><div class="rule-card"><h3>焦点是一个有归属的对象</h3><p>进入键盘层时保存 app/window/control 与文字选区。指令浮层不可抢走底层编辑焦点；本页用目标字段模型和选区快照模拟。浮层退出后恢复原目标。</p></div><div class="rule-card"><h3>目标切换 → 先停止</h3><p>外部应用失焦或切换窗口时，清空长按、方向连发、修饰状态和未应用语音，回到指向层。只有本产品发起且可确认的 Tab 移动才可连续更新目标。</p></div><div class="rule-card"><h3>断连 → 全部释放</h3><p>传输超时后发 ReleaseAll、清队列、不重播。重连仍在指向层；用户重新选目标、确认所有控件已松开，再主动进入键盘层。设备也应有本地 watchdog。</p></div><div class="rule-card"><h3>输入法 → 单独的焦点</h3><p>Enter、方向、退格先送到组合输入；确认候选只上屏一次，不产生第二次应用 Enter。真实应用通过原生输入链处理；不把识别的字拆成错误键码序列。</p></div><div class="rule-card"><h3>成功必须分两种</h3><p>“输入已发送”只能说明事件已提交；“任务已完成”需要观察到文本变化、焦点变化或应用回执。本页右侧最后一步展示的是沙盒里的实际结果。</p></div><div class="rule-card"><h3>增强模式与兜底模式</h3><p>建议桌面代理作为增强输入的唯一发出者。代理缺失或权限不足时不假装成功；仅在显式进入基础 HID 模式后恢复鼠标 L / R，禁用增强语义并提示状态。</p></div></div><p class="definition-note">Windows 输入注入受 UIPI 等限制；macOS 输入与目标读取需对应系统权限。USB / BLE 连接方式、权限与平台适配属于下一步实现。用户未启用服务时，本页不会请求这些权限或注入真实系统按键。</p>`
};
function showDefinition(name){$('#definition-content').innerHTML=definitions[name];$$('[data-definition]').forEach(e=>e.classList.toggle('active',e.dataset.definition===name));}

document.addEventListener('pointerdown',e=>{
  if(!e.target.closest('#demo'))stopDemo();
  const key=e.target.closest('[data-key]'),dir=e.target.closest('[data-dir]');
  if(key&&e.button===0){e.preventDefault();syncSelection();pointerControl.set(e.pointerId,key.dataset.key);device.down(key.dataset.key);try{key.setPointerCapture(e.pointerId);}catch{}paintState();return;}
  if(dir&&e.button===0){e.preventDefault();syncSelection();arrowPointers.set(e.pointerId,dir.dataset.dir);immediateDirection(dir.dataset.dir);try{dir.setPointerCapture(e.pointerId);}catch{}return;}
  if(e.target.closest('#modal button, .quick-cases button, #enter-keyboard'))e.preventDefault();
  if(e.button===2&&e.target.closest('#desktop')&&!device.overlay){e.preventDefault();pointerControl.set(e.pointerId,'R');device.down('R');}
},true);
function releasePointer(e,cancel=false){
  const key=pointerControl.get(e.pointerId);pointerControl.delete(e.pointerId);if(key){if(cancel)device.cancel('指针操作中断，释放在途控件');else device.up(key);}
  if(arrowPointers.has(e.pointerId)){arrowPointers.delete(e.pointerId);device.neutral();}
  paintState();
}
document.addEventListener('pointerup',e=>releasePointer(e));document.addEventListener('pointercancel',e=>releasePointer(e,true));
document.addEventListener('lostpointercapture',e=>{if(pointerControl.has(e.pointerId)||arrowPointers.has(e.pointerId))releasePointer(e,true);});
document.addEventListener('pointermove',e=>{
  if(e.target.matches('[data-field]'))lastPointed=e.target;
  const r=$('#imu').getBoundingClientRect(),inside=e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom;
  if(inside&&!arrowPointers.size){device.tilt(Math.max(-14,Math.min(14,(e.clientX-r.left-r.width/2)/4)),Math.max(-14,Math.min(14,(e.clientY-r.top-r.height/2)/4)));paintState();}
  else if(!inside&&!arrowPointers.size&&e.target.closest('#imu')===null){device.neutral();paintState();}
  if(device.mode==='pointer'&&device.held.get('G')?.active){const a=$('#desktop').getBoundingClientRect();if(e.clientX>a.left&&e.clientX<a.right&&e.clientY>a.top&&e.clientY<a.bottom){drawPoints.push({x:e.clientX-a.left,y:e.clientY-a.top});$('#ink-path').setAttribute('d',drawPoints.map((p,i)=>`${i?'L':'M'}${p.x} ${p.y}`).join(' '));}}
});
$('#desktop').addEventListener('contextmenu',e=>e.preventDefault());
document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b||b.disabled)return;
  if(b.dataset.scenario){changeScenario(b.dataset.scenario);return;}
  if(b.dataset.command){runCommand(b.dataset.command);return;}
  if(b.hasAttribute('data-close')){closeModal();return;}
  if(b.hasAttribute('data-voice-confirm')){confirmVoice();return;}
  if(b.dataset.case){loadCase(b.dataset.case);return;}
  if(b.dataset.definition){showDefinition(b.dataset.definition);return;}
  if(b.dataset.app){closeModal();changeScenario(b.dataset.app);return;}
  if(b.dataset.candidate!==undefined){imeIndex=Number(b.dataset.candidate);paintIME();return;}
  // Accessibility activation has no physical pointer edge.
  if(e.detail===0&&b.dataset.key)hardwareTap(b.dataset.key);
  if(e.detail===0&&b.dataset.dir){immediateDirection(b.dataset.dir);device.neutral();}
});
$('#reset').onclick=reset;$('#neutral').onclick=neutral;$('#enter-keyboard').onclick=()=>{syncSelection();hardwareTap('G');};$('#demo').onclick=demo;
$('#disconnect').onclick=()=>{stopDemo();device.connected?device.disconnect():device.reconnect();};$('#lose-focus').onclick=()=>{stopDemo();if(device.focusValid)device.loseFocus();else{device.restoreFocus();paintDocuments(true);status('目标已恢复，仍在指向层。短按 G 主动进入键盘层。');}};
$('#ime-toggle').onclick=()=>{if(!device.connected||!device.focusValid||device.overlay){status('先连接设备、恢复目标并退出指令界面。');return;}setIME(!ime);};
$('#os').onchange=e=>{device.cancel('切换输出平台：先释放全部输入');os=e.target.value;status(`输出平台设为 ${os==='mac'?'macOS':'Windows'}。重新进入键盘层后生效。`);};
document.addEventListener('focusin',e=>{
  if(device.overlay&&e.target.dataset.command){menuIndex=commands.findIndex(([id])=>id===e.target.dataset.command);$$('.command-grid button').forEach((el,i)=>el.classList.toggle('selected',i===menuIndex));}
  if(e.target.dataset.field&&!device.overlay){if(target!==e.target.dataset.field){device.cancel('目标控件改变，重新确认后进入键盘层');clearRegion();}target=e.target.dataset.field;syncSelection();paintState();}
});
document.addEventListener('selectionchange',()=>{if(ready&&!device.overlay){syncSelection();paintState();}});
document.addEventListener('input',e=>{if(e.target.dataset.field){target=e.target.dataset.field;adopt(current(),e.target.value,e.target.selectionStart,e.target.selectionEnd,e.target.selectionDirection);visited=true;clearRegion();paintState();}if(e.target.id==='voice-text')voiceText=e.target.value;});
document.addEventListener('change',e=>{if(e.target.id==='chat-rule'){device.cancel('应用 Enter 规则变更，重新确认映射');sendByEnter=e.target.value==='send';paintState();status('此应用的 Enter 规则已改变；重新进入键盘层前请核对焦点栏。');}});
document.addEventListener('keydown',e=>{
  // A real system IME owns its composition, including Enter and Escape.
  if(e.isComposing||e.keyCode===229)return;
  if(e.code==='Escape'){e.preventDefault();stopDemo();if(device.overlay)closeModal();else if(ime)device.key('Escape','真实键盘辅助');else device.cancel('Esc 紧急退出：停止全部增强输入');return;}
  const key={F1:'L',F2:'R',F3:'V',F4:'G'}[e.code];
  if(key){e.preventDefault();if(!e.repeat){stopDemo();syncSelection();device.down(key);}return;}
  const insideModal=e.target.closest('#modal');
  if(device.overlay==='commands'&&e.code.startsWith('Arrow')){e.preventDefault();modalSelect(e.code.slice(5).toLowerCase());return;}
  if(device.overlay){
    if(e.code==='Tab'){
      const controls=[...$('#modal').querySelectorAll('button:not(:disabled),textarea,input,select,[tabindex="0"]')];
      const at=controls.indexOf(document.activeElement),next=(at+(e.shiftKey?-1:1)+controls.length)%controls.length;
      e.preventDefault();controls[next]?.focus();
    }else if(!insideModal)e.preventDefault();
    return;
  }
  if(e.target.dataset.field){
    if(ime&&(e.code.startsWith('Arrow')||e.code==='Backspace')){e.preventDefault();device.key(e.code,'真实键盘辅助');}
    else if(e.code==='Tab'){e.preventDefault();syncSelection();device.key('Tab','真实键盘辅助',{shift:e.shiftKey});}
    else if(e.code==='Enter'&&(scenario==='chat'||scenario==='form'||ime)){e.preventDefault();syncSelection();device.key('Enter','真实键盘辅助',{shift:e.shiftKey,command:e.metaKey||e.ctrlKey});}
    else if((e.metaKey||e.ctrlKey)&&['KeyZ','KeyY'].includes(e.code)){e.preventDefault();syncSelection();device.key(e.code==='KeyY'||e.shiftKey?'Redo':'Undo','真实键盘辅助',{shift:false});}
  }
});
document.addEventListener('keyup',e=>{const key={F1:'L',F2:'R',F3:'V',F4:'G'}[e.code];if(key){e.preventDefault();device.up(key);}});
function suspend(){if(!ready)return;stopDemo();device.cancel('窗口失焦 / 隐藏：释放全部输入，取消未应用转写');}
window.addEventListener('blur',suspend);window.addEventListener('pagehide',suspend);document.addEventListener('visibilitychange',()=>{if(document.hidden)suspend();});
$('#modal-backdrop').addEventListener('click',e=>{if(e.target===$('#modal-backdrop'))closeModal();});
reset();showDefinition('mapping');
function frame(t){device.tick(t);requestAnimationFrame(frame);}requestAnimationFrame(frame);
