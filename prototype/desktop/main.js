import { mountController } from './vendor/controller-id06.js';
import { TIMING, direction, bounds, intersects } from './interaction.js';

const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={
  left:'M19 12H5m6-6-6 6 6 6',right:'M5 12h14m-6-6 6 6-6 6',reset:'M20 10a8 8 0 1 0-2 8M20 4v6h-6',
  spark:'m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z',lock:'M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z',
  command:'M8 8H5a3 3 0 1 1 3-3v14a3 3 0 1 1-3-3h14a3 3 0 1 1-3 3V5a3 3 0 1 1 3 3H8Z',
  tabs:'M7 3h13v14M3 7h13v14H3z',mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0V5ZM5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8',
  lasso:'M6 17c-3-2-4-5-3-8 1-4 8-6 13-4s6 6 4 9-7 4-10 3M6 16c-4 0-4 5-1 5 3 0 5-5 2-5Z',
  cursor:'M5 3v17l5-5 4 7 3-2-4-7h7L5 3Z',scroll:'M12 3v18M8 7l4-4 4 4M8 17l4 4 4-4',
  play:'m8 4 12 8-12 8V4Z',stop:'M6 6h12v12H6z',diagram:'M3 3h6v6H3zM15 15h6v6h-6zM15 3h6v6h-6zM9 6h6M6 9v9h9',
  gesture:'M3 12h18m-5-5 5 5-5 5M8 4v16',note:'M5 3h10l4 4v14H5zM14 3v5h5M8 12h8M8 16h6',
  summary:'M4 5h16M4 10h16M4 15h10M4 20h7',translate:'m3 5 11 0M8 2v3m4 0c0 7-5 10-9 12M5 8c1 4 4 7 8 9M14 21l4-12 4 12m-6-4h4',
  undo:'M9 4 3 10l6 6M3 10h11a6 6 0 0 1 0 12',redo:'m15 4 6 6-6 6M21 10H10a6 6 0 0 0 0 12',check:'m5 12 4 4 10-10',close:'m6 6 12 12M6 18 18 6',search:'M16 10a6 6 0 1 1-12 0 6 6 0 0 1 12 0Zm-2 4 7 7',book:'M3 4h7l2 2 2-2h7v16h-7l-2 1-2-1H3V4Zm9 2v15'
};
function icon(name){return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name]||paths.spark}"/></svg>`;}
function hydrateIcons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));}
hydrateIcons();
const model=mountController($('#controller-model'));
const originalNote='我们希望这款单手控制器能够让人在站立面对大屏时，也可以很自然地进行浏览、选择和修改。因为实体按键数量有限，所以应该把低频指令放在屏幕上，并且让高频操作保持直接。下一轮我们需要重点验证语音和圈画的配合，以及长时间握持是否舒适。';
const articleParagraph='实体按键越少，操作的分工就越需要清晰。点击负责选择，方向负责导航，语音负责表达复杂意图。把低频动作放到随需展开的指令面板中，让视线停留在内容上，让手指保持熟悉的节奏。';
const names={left:'后退',right:'前进',up:'切换标签',down:'指令面板'};
const desk=$('#desktop');
let state,held=null,timer=null,lastShort=0,toastTimer=null,processingTimer=null,scrollFrame=0,scrollPrevious=0,demoToken=0,demoRunning=false,restoreFocus=null,keyboardArrow=false;
let focusedIndex=0,currentCommands=[],pointer={x:360,y:290},hoverTarget=null,editorDirty=false;
const initialTabs=()=>[
  {id:'research',title:'交互研究 · Fieldnotes',type:'article',history:['index','article'],index:1},
  {id:'note',title:'工作便笺',type:'note',body:originalNote,excerpts:[],undo:[],redo:[]},
  {id:'checklist',title:'原型验证清单',type:'checklist'}
];
function activeTab(){return state.tabs.find(t=>t.id===state.tabId);}
function showToast(message){clearTimeout(toastTimer);$('#toast').textContent=message;$('#toast').hidden=false;toastTimer=setTimeout(()=>$('#toast').hidden=true,2900);}
function setMode(mode){
  state.mode=mode;
  const modes={idle:['指向模式','IDLE','移动指针定位，L 选择。屏幕只在需要时展开指令。'],gesture:['方向手势','GESTURE','继续按住 R，朝一个方向移动；松开执行，回到起点取消。'],voice:['语音输入','LISTENING','保持扳机按下，松开后先检查转写。当前为示例语音。'],draw:['圈画模式','SELECTING','保持背键按下，在内容周围圈画；松开保留区域。'],commands:['指令面板','COMMANDS','指向想做的动作，L 确认，R 取消。也支持方向键与 Enter。'],tabs:['选择标签','SWITCHING','指向目标标签，L 切换；R 取消并回到原页面。'],transcript:['检查转写','PREVIEW','核对语音与选区，修改文字或选择示例；L 生成结果。'],processing:['生成示例','WORKING','正在生成演示结果。按 R 或 Esc 可取消。'],result:['确认结果','REVIEW','先核对内容，L 应用，R 取消。应用后可以撤销。'],scroll:['滚动模式','SCROLL','相对中线，上移向上滚、下移向下滚；L / R 退出。']};
  const entry=modes[mode]||modes.idle;
  $('#state-name').textContent=entry[0];$('#state-code').textContent=entry[1];$('#state-description').textContent=entry[2];
  $('#ambient-text').textContent=state.selection&&mode==='idle'?'区域已选定 · 按住扳机说出意图':({idle:'按住 R，试着向左移动',gesture:'松开执行 · 回到起点取消',draw:'移动指针圈画 · 松开保留区域',voice:'松开扳机查看转写',scroll:'回到中线暂停 · L / R 退出'}[mode]||'L 确认 · R 取消');
  desk.classList.toggle('drawing',mode==='draw');desk.classList.toggle('mode-scroll',mode==='scroll');
}
function renderTabs(){
  $('#browser-tabs').innerHTML=state.tabs.map((t,i)=>`<button class="browser-tab ${t.id===state.tabId?'active':''}" data-tab="${t.id}" aria-label="切换到${escape(t.title)}" aria-pressed="${t.id===state.tabId}">${icon(t.type==='article'?'book':'note')}<span class="tab-title">${escape(t.title)}</span><span class="tab-index">${String(i+1).padStart(2,'0')}</span></button>`).join('');
  $('#new-tab').disabled=state.tabs.length>=6;
}
function noteSnapshot(t){return {body:t.body,excerpts:[...t.excerpts]};}
function commitNote(t,next){t.undo.push(noteSnapshot(t));t.redo=[];t.body=next.body;t.excerpts=[...next.excerpts];}
function renderPage(){
  renderTabs();const t=activeTab();
  $('#nav-back').disabled=t.type!=='article'||t.index<=0;$('#nav-forward').disabled=t.type!=='article'||t.index>=t.history.length-1;
  $('#url').textContent=t.type==='article'?`fieldnotes.local / ${t.history[t.index]==='index'?'library':'human-interface'}`:t.type==='note'?'workspace.local / notes / '+t.id:'workspace.local / prototype-checklist';
  const siteNav=`<div class="site-nav"><div class="site-brand">fieldnotes<span><i> / </i> 交互札记</span></div><div class="site-nav-links"><span>研究</span><span>观察</span><span>关于工作方式</span></div></div>`;
  let html='';
  if(t.type==='article'&&t.history[t.index]==='index'){
    html=`${siteNav}<article class="article"><p class="eyebrow">COLLECTED THOUGHTS / 2026</p><h2 class="index-title">关于人与工具的<br>一些小小观察。</h2><p class="article-subtitle">从动作出发，重新理解人与屏幕的关系。</p><button class="index-card" data-open-article><b>一只手，也能保持心流。</b><span>↗</span><p>少按键设备的桌面交互探索 · 5 MIN READ</p></button><div class="index-card"><b>研究中的三个问题</b><p>可发现性 · 操作负担 · 误触恢复</p></div></article>`;
  }else if(t.type==='article'){
    html=`${siteNav}<article class="article"><div class="article-hero"><div><p class="eyebrow">HUMAN INTERFACE / FIELD NOTE 006</p><h2>一只手，<br>也能保持心流。</h2><p class="article-subtitle">当表达变得自然，工具就退到身后。<br>关于少按键设备的一次桌面交互探索。</p><div class="article-meta">DESIGN LAB &nbsp; / &nbsp; SEP 08, 2026 &nbsp; / &nbsp; 5 MIN</div></div><div class="orbit-art" aria-label="单手控制器概念插图"><div class="orb"></div><span class="art-plus">＋</span><span class="art-label">INTENTION → ACTION</span></div></div><section class="selectable" data-selectable="principle" tabindex="0" role="button" aria-label="选择少按键设计原则段落"><h3>01 / 让每个动作，有清晰的职责</h3><p>${articleParagraph}</p><small class="selection-hint">CLICK TO SELECT · 或按住 D 圈定这段内容</small></section><div class="article-columns"><section><h3>02 / 熟悉的动作，新的范围</h3><p>从浏览器的后退与前进开始，逐步扩展到标签切换、页面滚动与内容处理。每个模式都应该让人知道如何进入、如何退出。</p></section><section><h3>03 / 保持表达的连续性</h3><p>圈定需要讨论的区域，再用一句话补充意图。对于内容修改，先预览再确认，把误操作的成本留在可控范围。</p></section></div><section class="selectable" data-selectable="testing" role="button" tabindex="0" aria-label="选择下一步验证段落" style="margin-top:22px"><h3>04 / 下一步：回到真实的手上</h3><p>验证拇指切换是否自然，持续圈画是否疲劳，语音是否容易被误触。观察真实屏幕距离、指针抖动与手势阈值，才能判断这套交互是否成立。</p></section><button class="related-link" data-open-index>返回研究目录 ↗</button></article>`;
  }else if(t.type==='note'){
    html=`<article class="article"><div class="note-header"><div><p class="eyebrow">WORKSPACE / PERSONAL NOTES</p><h2>${escape(t.title)}</h2><p class="note-date">08 SEP 2026 · LOCAL DEMO</p></div><span class="note-status">仅保存在本次演示</span></div><div class="selectable note-body" id="note-body" data-selectable="note-body" contenteditable="true" role="textbox" aria-multiline="true" aria-label="可编辑的工作便笺">${escape(t.body)}</div><div class="note-actions"><button data-note-undo ${t.undo.length?'':'disabled'}>↶ 撤销</button><button data-note-redo ${t.redo.length?'':'disabled'}>↷ 重做</button></div>${t.excerpts.map((x,i)=>`<div class="notes-output"><strong>摘录 ${String(i+1).padStart(2,'0')} / AI 示例结果</strong>${escape(x)}</div>`).join('')}<p class="note-footer">试着圈定正文，再按住扳机说「把这段话改成三条要点」。<br>每次 AI 修改都先预览；确认后可撤销。</p></article>`;
  }else{
    html=`<article class="article"><p class="eyebrow">DESKTOP INPUT / NEXT EXPERIMENT</p><h2>让操作回到<br>真实的使用场景。</h2><p class="article-subtitle">下面是下一轮实体样机的观察任务。勾选仅记录本次演示状态。</p>${['轻点 R 与长按手势是否容易区分','圈定一段文字后，用语音生成三条要点','没有滚轮时，能否稳定控制页面滚动','取消操作后，能否回到熟悉的指向模式','持续握持 20 分钟，记录疲劳与误触'].map((x,i)=>`<label class="index-card" style="font-size:12px"><input type="checkbox" data-check="${i}" ${state.checks[i]?'checked':''}> ${x}</label>`).join('')}</article>`;
  }
  $('#page-content').innerHTML=html;
  editorDirty=false;
}
function clearSelection(){state.selection=null;$('#ink-path').setAttribute('d','');$('#selection-box').setAttribute('hidden','');$('#selection-label').hidden=true;$$('.selectable.selected').forEach(e=>e.classList.remove('selected'));if(state.mode==='idle')setMode('idle');}
function rectLocal(el){const a=el.getBoundingClientRect(),b=desk.getBoundingClientRect();return {x:a.left-b.left,y:a.top-b.top,right:a.right-b.left,bottom:a.bottom-b.top};}
function selectElements(els,box=null){
  const text=els.map(e=>e.matches('.note-body')?e.innerText:e.querySelector('p')?.textContent||e.textContent).join('\n');
  if(!text.trim()){showToast('这个区域没有可读取的演示文本，请圈选正文。');clearSelection();return false;}
  clearSelection();els.forEach(e=>e.classList.add('selected'));
  state.selection={text:text.trim(),tabId:state.tabId,ids:els.map(e=>e.dataset.selectable),box};
  if(box){const rect=$('#selection-box');rect.removeAttribute('hidden');rect.setAttribute('x',box.x);rect.setAttribute('y',box.y);rect.setAttribute('width',box.right-box.x);rect.setAttribute('height',box.bottom-box.y);$('#selection-label').style.left=`${Math.max(8,Math.min(box.x,desk.clientWidth-125))}px`;$('#selection-label').style.top=`${Math.max(33,box.y-25)}px`;$('#selection-label').hidden=false;}
  setMode('idle');return true;
}
function navigate(which){
  closeSheet(false);stopScroll();clearSelection();const t=activeTab();
  if(t.type!=='article'){showToast('当前便笺没有网页历史，可使用「切换标签」。');return;}
  const next=t.index+(which==='back'?-1:1);
  if(next<0||next>=t.history.length){showToast(which==='back'?'已经是最早一页。':'没有可前进的页面。');return;}
  t.index=next;renderPage();$('#page-scroll').scrollTop=0;showToast(which==='back'?'已后退 · 返回研究目录':'已前进 · 重新打开交互札记');
}
function visit(page){const t=activeTab();if(t.type!=='article')return;clearSelection();t.history=t.history.slice(0,t.index+1);t.history.push(page);t.index++;renderPage();$('#page-scroll').scrollTop=0;}
function switchTab(id){if(!state.tabs.some(t=>t.id===id))return;flushEdit();cancelHeld();closeSheet(false);stopScroll();clearSelection();state.tabId=id;renderPage();$('#page-scroll').scrollTop=0;hoverTarget=null;setMode('idle');}
function addTab(){if(state.tabs.length>=6){showToast('演示最多打开 6 个标签。');return;}const n=++state.noteCount;const t={id:'note'+n,title:'新便笺 '+n,type:'note',body:'在这里记录想法，或从当前页面生成摘要。',excerpts:[],undo:[],redo:[]};state.tabs.push(t);switchTab(t.id);showToast('已新建便笺，可直接输入内容。');}
function flushEdit(){const el=$('#note-body'),t=activeTab();if(editorDirty&&el&&t?.type==='note'&&el.innerText!==t.body){commitNote(t,{body:el.innerText,excerpts:t.excerpts});clearSelection();}editorDirty=false;}
function undo(redo=false){flushEdit();const t=activeTab();if(t.type!=='note'){showToast('请在工作便笺中撤销或重做。');return;}const source=redo?t.redo:t.undo,target=redo?t.undo:t.redo;if(!source.length){showToast(redo?'没有可重做的修改。':'没有可撤销的修改。');return;}clearSelection();target.push(noteSnapshot(t));Object.assign(t,source.pop());renderPage();showToast(redo?'已重做便笺修改。':'已撤销 · 便笺恢复到上一步。');}
function sourceText(){return state.selection?.text || (activeTab().type==='note'?activeTab().body:activeTab().type==='article'&&activeTab().history[activeTab().index]==='article'?articleParagraph:'');}
function contextLabel(){return state.selection?`已圈选 ${state.selection.text.length} 字 · ${activeTab().title}`:`当前页面 · ${activeTab().title}`;}
function sheetHead(title,sub,ico='command'){return `<div class="sheet-heading">${icon(ico)}<div><h2 id="sheet-title">${title}</h2><small>${sub}</small></div><button data-close-sheet aria-label="取消并关闭指令面板">Esc</button></div>`;}
const sheetFoot=()=>`<div class="sheet-footer"><span><kbd>↑</kbd><kbd>↓</kbd> 或移动指针选择</span><span><kbd>L</kbd> 确认 &nbsp; <kbd>R</kbd> 取消</span></div>`;
function showSheet(mode,html){
  $('#context-menu').hidden=true;
  if($('#sheet-backdrop').hidden){restoreFocus=document.activeElement;}
  $('#sheet-backdrop').hidden=false;$('#command-sheet').innerHTML=html;setMode(mode);
  const target=$('#command-sheet input, #command-sheet textarea, #command-sheet [data-primary], #command-sheet .command-row, #command-sheet button');target?.focus({preventScroll:true});
}
function closeSheet(focus=true){clearTimeout(processingTimer);processingTimer=null;state.operation++;$('#sheet-backdrop').hidden=true;$('#context-menu').hidden=true;$('#command-sheet').innerHTML='';state.result=null;setMode('idle');if(focus&&restoreFocus?.isConnected)restoreFocus.focus({preventScroll:true});restoreFocus=null;}
function commandItems(){
  const t=activeTab(),hasText=!!sourceText();return [
    {id:'summary',title:state.selection?'总结圈选内容':'总结当前内容',desc:'生成三条要点，预览后存入便笺',icon:'summary',group:'内容',disabled:!hasText},
    {id:'rewrite',title:'精简并改成三条要点',desc:t.type==='note'?'预览后替换便笺正文，支持撤销':'网页原文保留，结果作为摘录保存',icon:'spark',group:'内容',disabled:!hasText},
    {id:'voice',title:'用语音补充意图',desc:'选择示例语句，或编辑自己的转写',icon:'mic',group:'内容'},
    {id:'tabs',title:'切换标签',desc:`${state.tabs.length} 个打开的标签`,icon:'tabs',group:'浏览'},
    {id:'scroll',title:'滚动页面',desc:'上下移动指针滚动；L / R 退出',icon:'scroll',group:'浏览'},
    {id:'back',title:'后退',desc:'返回历史中的上一页',icon:'left',group:'浏览',disabled:t.type!=='article'||t.index<=0},
    {id:'forward',title:'前进',desc:'前往历史中的下一页',icon:'right',group:'浏览',disabled:t.type!=='article'||t.index>=t.history.length-1},
    {id:'reload',title:'刷新页面',desc:'重绘当前演示页面，便笺内容保留',icon:'reset',group:'浏览'},
    {id:'new',title:'新建工作便笺',desc:'在新标签中记录想法',icon:'note',group:'编辑',disabled:state.tabs.length>=6},
    {id:'undo',title:'撤销修改',desc:'恢复上一次便笺内容',icon:'undo',group:'编辑',disabled:t.type!=='note'||!t.undo.length},
    {id:'redo',title:'重做修改',desc:'重新应用刚才撤销的内容',icon:'redo',group:'编辑',disabled:t.type!=='note'||!t.redo.length}
  ];
}
function renderCommandList(query=''){
  const items=commandItems().filter(x=>(x.title+x.desc+x.group).includes(query.trim()));currentCommands=items.filter(x=>!x.disabled).map(x=>x.id);focusedIndex=0;let group='';
  $('#command-list').innerHTML=items.map(x=>{const label=x.group!==group?`<div class="command-group">${x.group}</div>`:'';group=x.group;return `${label}<button class="command-row ${x.id===currentCommands[0]?'highlight':''}" data-command="${x.id}" ${x.disabled?'disabled':''}>${icon(x.icon)}<span><b>${x.title}</b><small>${x.desc}</small></span><span>${x.disabled?'—':'↵'}</span></button>`;}).join('')||'<div class="empty-results">没有匹配的指令，试试「滚动」或「总结」。</div>';
}
function openCommands(){flushEdit();cancelHeld();stopScroll();showSheet('commands',sheetHead('你想做什么？','用熟悉的动作，调用更多指令')+`<div class="command-search"><input id="command-search" aria-label="搜索指令" placeholder="搜索指令，或直接选择…" autocomplete="off"></div><div class="sheet-context">${escape(contextLabel())}</div><div class="command-list" id="command-list"></div>`+sheetFoot());renderCommandList();$('#command-search').focus();}
function openTabs(){flushEdit();cancelHeld();stopScroll();currentCommands=state.tabs.map(t=>t.id);focusedIndex=state.tabs.findIndex(t=>t.id===state.tabId);showSheet('tabs',sheetHead('切换到哪里？','移动指针选择标签，再按 L 打开','tabs')+`<div class="command-list">${state.tabs.map((t,i)=>`<button class="command-row tab-select-row ${t.id===state.tabId?'highlight':''}" data-switch="${t.id}"><span class="tab-preview">${String(i+1).padStart(2,'0')}</span><span><b>${escape(t.title)}</b><small>${t.id===state.tabId?'当前标签':'切换后自动清除旧选区'}</small></span><span>${t.id===state.tabId?'当前':'↵'}</span></button>`).join('')}</div>`+sheetFoot());}
function runCommand(id){
  const available=commandItems().find(c=>c.id===id);if(available?.disabled){showToast('当前上下文中无法执行此操作。');return;}
  if(id==='summary'||id==='rewrite'){generateResult(id);return;}
  if(id==='voice'){openTranscript();return;}
  if(id==='tabs'){openTabs();return;}
  closeSheet(false);
  if(id==='scroll')startScroll();else if(id==='back'||id==='forward')navigate(id);else if(id==='new')addTab();else if(id==='reload')reload();else if(id==='undo'||id==='redo')undo(id==='redo');
}
function reload(){flushEdit();clearSelection();renderPage();showToast('演示页面已刷新，便笺内容已保留。');}
function openTranscript(){
  flushEdit();cancelHeld();stopScroll();
  const sample=activeTab().type==='note'?'把这段话精简成三条要点':state.selection?'总结我圈出的内容':'总结当前内容';
  showSheet('transcript',sheetHead('先确认，你想表达的意图','模拟转写 · 未采集麦克风','mic')+`<div class="sheet-context">${escape(contextLabel())}</div><div class="sheet-body"><label for="transcript">语音转写，可直接修改</label><textarea id="transcript">${sample}</textarea><p class="sample-label">试一句示例</p><div class="sample-chips"><button data-sample="总结我圈出的内容">总结圈选内容</button><button data-sample="把这段话精简成三条要点">改成三条要点</button><button data-sample="切换到工作便笺">切换到便笺</button><button data-sample="向下滚动">向下滚动</button></div><p class="sample-label" id="transcript-error" role="status">支持总结、精简、切换便笺和滚动；其他表达会提示重试。</p><div class="sheet-actions"><button class="secondary" data-close-sheet>取消</button><button class="primary" data-primary="interpret">生成预览 <kbd>L</kbd></button></div></div>`);
}
function interpretTranscript(){
  const input=$('#transcript').value.trim();
  if(!input){$('#transcript-error').textContent='还没有转写内容，请输入一句指令。';return;}
  if(/切换.*(便笺|笔记)/.test(input)){switchTab('note');showToast('已切换到工作便笺。');return;}
  if(/(向上|向下|滚动)/.test(input)){const up=input.includes('上');closeSheet();$('#page-scroll').scrollBy({top:up?-240:240,behavior:'smooth'});showToast(up?'已向上滚动演示页面。':'已向下滚动演示页面。');return;}
  if(!/(总结|摘要|精简|三条|要点)/.test(input)){$('#transcript-error').textContent='这个表达还没有对应的演示动作。请试试「总结当前内容」或「改成三条要点」。';return;}
  if(/圈出|圈选|选中/.test(input)&&!state.selection){$('#transcript-error').textContent='还没有选区。请先圈定内容，或把指令改成「总结当前内容」。';return;}
  if(!sourceText()){$('#transcript-error').textContent='当前页面没有可处理的演示文本，请打开札记文章或工作便笺。';return;}
  generateResult(/精简|三条|要点/.test(input)?'rewrite':'summary',input);
}
function resultText(intent,source){
  if(source===originalNote)return '1. 用单手控制器完成大屏浏览、选择与修改。\n2. 高频操作直接触发，低频指令按需展开。\n3. 下一轮验证语音与圈画配合，以及长时握持舒适度。';
  if(source===articleParagraph)return '1. 点击选择、方向导航、语音表达，各司其职。\n2. 低频动作放进随需展开的指令面板。\n3. 保持视线与操作连续，减少记忆负担。';
  const sentences=source.replace(/^\d+[.、]\s*/gm,'').split(/[。！？\n]+/).map(s=>s.trim()).filter(Boolean).slice(0,3);
  return sentences.map((s,i)=>`${i+1}. ${s.length>80?s.slice(0,80)+'…':s}。`).join('\n');
}
function generateResult(intent,utterance=''){
  flushEdit();const source=sourceText();if(!source){showToast('先打开文章或选择需要处理的文本。');return;}
  const target=activeTab(),tabId=target.id,replace=intent==='rewrite'&&target.type==='note';
  const operation=++state.operation;
  showSheet('processing',sheetHead('正在整理你的意图','本地示例结果 · 可随时取消','spark')+`<div class="sheet-context">${escape(contextLabel())}</div><div class="processing"><span class="spinner"></span>正在整理内容，生成可检查的结果…</div><div class="sheet-footer"><span>R / Esc 取消</span><span>不会自动修改内容</span></div>`);
  clearTimeout(processingTimer);
  processingTimer=setTimeout(()=>{
    if(state.operation!==operation||state.tabId!==tabId)return;
    state.result={text:resultText(intent,source),replace,tabId,source};
    showSheet('result',sheetHead('把想法，整理得更清晰','AI 示例结果 · 确认后才会写入','spark')+`<div class="sheet-context">${escape(utterance||contextLabel())}</div><div class="sheet-body"><p class="result-label">${replace?'将替换便笺正文 · 可撤销':'生成摘录 · 原文保留'}</p><div class="result-block">${escape(state.result.text)}</div><p class="sample-label">${replace?'应用后可在便笺中撤销，恢复原文。':'确认后保存到「工作便笺」的摘录区。'}</p><div class="sheet-actions"><button class="secondary" data-close-sheet>取消</button><button class="primary" data-primary="apply">${replace?'应用到便笺':'保存到工作便笺'} <kbd>L</kbd></button></div></div>`+`<div class="sheet-footer"><span>内容基于当前演示文本生成</span><span><kbd>R</kbd> 取消</span></div>`);
  },650);
}
function applyResult(){
  const result=state.result;if(!result||result.tabId!==state.tabId)return;
  const t=result.replace?activeTab():state.tabs.find(t=>t.id==='note');
  commitNote(t,{body:result.replace?result.text:t.body,excerpts:result.replace?t.excerpts:[...t.excerpts,result.text]});
  closeSheet(false);switchTab(t.id);showToast(result.replace?'已应用到便笺 · 可点击「撤销」恢复原文。':'已保存摘录到工作便笺 · 可撤销。');
}
function performGesture(dir){
  $('#gesture-layer').hidden=true;setMode('idle');
  if(!dir){showToast('手势已取消。');return;}
  if(dir==='left')navigate('back');if(dir==='right')navigate('forward');if(dir==='up')openTabs();if(dir==='down')openCommands();
}
function beginGesture(){
  $('#context-menu').hidden=true;
  held.activated=true;held.origin={...pointer};held.direction=null;keyboardArrow=false;
  const r=desk.getBoundingClientRect();held.originClient={x:r.left+pointer.x,y:r.top+pointer.y};
  $('#gesture-layer').hidden=false;$$('[data-direction]').forEach(e=>e.classList.remove('selected'));$('#gesture-hint').textContent='移向一个方向；回到起点可取消';
  setMode('gesture');
}
function chooseDirection(dir){if(!held||held.action!=='right')return;held.direction=dir;$$('[data-direction]').forEach(e=>e.classList.toggle('selected',e.dataset.direction===dir));$('#gesture-hint').textContent=dir?`松开 R，${names[dir]} · 回到起点取消`:'起点 / 方向不明确 · 松开取消';}
function recenter(){
  pointer={x:desk.clientWidth/2,y:desk.clientHeight/2};const c=$('#virtual-cursor');c.style.left=pointer.x+'px';c.style.top=pointer.y+'px';c.hidden=false;
  const r=desk.getBoundingClientRect();hoverTarget=document.elementFromPoint(r.left+pointer.x,r.top+pointer.y);showToast('模拟光标已居中 · 实体端需同时重设指向参考。');
}
function startScroll(){cancelHeld();closeSheet(false);state.scrollCenter=desk.clientHeight/2;state.scrollDelta=0;$('#scroll-hud').hidden=false;setMode('scroll');scrollPrevious=0;const frame=time=>{if(state.mode!=='scroll')return;const dt=scrollPrevious?Math.min(time-scrollPrevious,40):16;scrollPrevious=time;const delta=Math.abs(state.scrollDelta)<24?0:Math.sign(state.scrollDelta)*Math.min((Math.abs(state.scrollDelta)-24)/145,1)*650;$('#page-scroll').scrollTop+=delta*dt/1000;scrollFrame=requestAnimationFrame(frame);};scrollFrame=requestAnimationFrame(frame);}
function stopScroll(){cancelAnimationFrame(scrollFrame);$('#scroll-hud').hidden=true;if(state.mode==='scroll')setMode('idle');}
function openContext(){
  const menu=$('#context-menu');if(!menu.hidden){menu.hidden=true;return;}
  menu.innerHTML=`<button data-command="summary" ${sourceText()?'':'disabled'}>总结内容<small>AI</small></button><button data-command="back" ${activeTab().type==='article'&&activeTab().index>0?'':'disabled'}>后退<small>←</small></button><button data-command="tabs">切换标签<small>↑</small></button><button data-command="scroll">滚动页面<small>↕</small></button><button data-command="voice">语音指令<small>◉</small></button><button data-command="commands">全部指令<small>↓</small></button>`;
  menu.style.left=Math.max(8,Math.min(pointer.x,desk.clientWidth-187))+'px';menu.style.top=Math.max(37,Math.min(pointer.y,desk.clientHeight-245))+'px';menu.hidden=false;
}
function primaryAction(){
  if(state.mode==='scroll'){stopScroll();showToast('已退出滚动模式。');return;}
  if(state.mode==='commands'){const id=currentCommands[focusedIndex];if(id)runCommand(id);return;}
  if(state.mode==='tabs'){switchTab(currentCommands[focusedIndex]);return;}
  if(state.mode==='transcript'){interpretTranscript();return;}
  if(state.mode==='result'){applyResult();return;}
  if(state.mode!=='idle')return;
  if(!$('#context-menu').hidden){const target=hoverTarget?.closest('#context-menu button');if(target&&!target.disabled){target.click();return;}$('#context-menu').hidden=true;return;}
  let target=hoverTarget?.closest('button,[data-selectable],input[type=checkbox]');
  if(!target||!target.isConnected||!$('#browser-window').contains(target)){showToast('请先把指针移到正文或按钮，再按 L。');return;}
  if(target){target.click();if(target.matches('[contenteditable]'))target.focus();}
}
function beginHold(action,source){
  if(held)return false;
  if($('#guide-dialog').open)return false;
  if(action==='left'){primaryAction();return true;}
  if(action==='right'&&(!$('#sheet-backdrop').hidden||state.mode==='scroll')){if(state.mode==='scroll')stopScroll();else closeSheet();return true;}
  if(state.mode!=='idle'){showToast('请先完成或取消当前操作。');return false;}
  if(action!=='right'){$('#context-menu').hidden=true;}
  flushEdit();held={action,source,at:performance.now(),activated:false,points:[]};
  model.press(action,true);$$(`[data-hold="${action}"]`).forEach(e=>e.classList.add('pressed'));
  const delay=TIMING[action];
  timer=setTimeout(()=>{
    if(!held||held.action!==action||held.source!==source)return;
    held.activated=true;
    if(action==='right'){beginGesture();}
    if(action==='voice'){lastShort=0;$('#voice-hud').hidden=false;setMode('voice');}
    if(action==='draw'){clearSelection();held.points=[];setMode('draw');}
  },delay);
  return true;
}
function releaseHold(source,cancel=false){
  if(!held||held.source!==source)return;
  clearTimeout(timer);const h=held;held=null;model.press(h.action,false);$$(`[data-hold="${h.action}"]`).forEach(e=>e.classList.remove('pressed'));
  const was=state.mode;$('#voice-hud').hidden=true;$('#gesture-layer').hidden=true;
  setMode('idle');
  if(cancel){lastShort=0;if(was==='draw')clearSelection();return;}
  if(h.action==='right'){if(h.activated)performGesture(h.direction);else openContext();}
  if(h.action==='voice'){
    if(h.activated){lastShort=0;openTranscript();}
    else{const now=performance.now();if(lastShort&&now-lastShort<=TIMING.double){lastShort=0;recenter();}else{lastShort=now;showToast('再短按一次扳机可居中；按住则输入语音。');}}
  }
  if(h.action==='draw'&&h.activated){
    const box=bounds(h.points);if(!box){clearSelection();showToast('圈画区域太小，请按住 D 再圈一次。');return;}
    const hits=$$('[data-selectable]').filter(e=>intersects(box,rectLocal(e)));
    if(selectElements(hits,box))showToast('选区已保留 · 按住扳机说话，或 R ↓ 打开指令。');
  }
}
function cancelHeld(){if(held)releaseHold(held.source,true);clearTimeout(timer);lastShort=0;}
function cancelEverything(notify=false){cancelDemo();cancelHeld();stopScroll();closeSheet(false);$('#context-menu').hidden=true;$('#voice-hud').hidden=true;$('#gesture-layer').hidden=true;setMode('idle');if(notify)showToast('已取消，回到指向模式。');}
function movePointer(e){
  const r=desk.getBoundingClientRect(),inside=e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom;
  if(inside){pointer={x:e.clientX-r.left,y:e.clientY-r.top};hoverTarget=e.target;$('#virtual-cursor').hidden=true;}
  if(state.mode==='gesture'&&held&&!keyboardArrow){const o=held.originClient;chooseDirection(direction(e.clientX-o.x,e.clientY-o.y));}
  if(state.mode==='draw'&&held&&inside){const last=held.points.at(-1);if(!last||Math.hypot(pointer.x-last.x,pointer.y-last.y)>2){held.points.push({...pointer});$('#ink-path').setAttribute('d',held.points.map((p,i)=>`${i?'L':'M'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' '));}}
  if(state.mode==='scroll')state.scrollDelta=inside?pointer.y-state.scrollCenter:0;
  if(state.mode==='commands'||state.mode==='tabs'){const row=e.target.closest('.command-row:not(:disabled)');if(row){const id=row.dataset.command||row.dataset.switch;focusedIndex=currentCommands.indexOf(id);highlight();}}
}
function highlight(){const rows=$$('#command-sheet .command-row:not(:disabled)');rows.forEach((e,i)=>e.classList.toggle('highlight',i===focusedIndex));}
function setScene(scene){
  cancelEverything();clearSelection();state.scene=scene;
  $$('[data-scene]').forEach(e=>{e.classList.toggle('active',e.dataset.scene===scene);e.setAttribute('aria-pressed',e.dataset.scene===scene);});
  const copy={browse:['从一次熟悉的手势开始','按住 R → 向左移动 → 松开，返回上一页。','鼠标右键或键盘 R 都可以模拟；轻点 R 仍然打开右键菜单。'],selection:['把「这里」变成明确的上下文','按住 D 圈出正文，松开，再用 R ↓ 选择「总结」。','也可点击正文选择。随后按住空格说话，把选区与意图组合起来。'],voice:['先看懂，再确认执行','按住空格说「改成三条要点」，松开查看预览。','转写可以编辑；L 生成结果，再按 L 应用。便笺修改支持撤销。']}[scene];
  $('#step-eyebrow').textContent=copy[0];$('#step-title').textContent=copy[1];$('#step-description').textContent=copy[2];
  if(scene==='voice')switchTab('note');else{switchTab('research');const t=activeTab();t.history=['index','article'];t.index=1;renderPage();}
  $('#page-scroll').scrollTop=0;
  if(scene==='selection'){
    const body=$('[data-selectable]'),scroller=$('#page-scroll');
    if(body)scroller.scrollTop=Math.max(0,body.getBoundingClientRect().top-scroller.getBoundingClientRect().top-30);
  }
}
function reset(){
  if(state)cancelEverything();
  state={tabs:initialTabs(),tabId:'research',mode:'idle',scene:'browse',selection:null,result:null,operation:0,noteCount:0,checks:{}};
  hoverTarget=null;pointer={x:desk.clientWidth/2,y:desk.clientHeight/2};$('#virtual-cursor').hidden=true;$('#toast').hidden=true;clearTimeout(toastTimer);clearSelection();setScene('browse');
}
function cancelDemo(){if(!demoRunning)return;demoRunning=false;demoToken++;$('#run-demo').classList.remove('active');$('#run-demo').innerHTML=icon('play');$('#run-demo').setAttribute('aria-label','自动演示当前场景');if(held?.source==='demo')cancelHeld();}
async function runDemo(){
  if(demoRunning){cancelDemo();cancelEverything();showToast('演示已停止。');return;}
  const scene=state.scene;setScene(scene);demoRunning=true;const token=++demoToken;
  $('#run-demo').classList.add('active');$('#run-demo').innerHTML=icon('stop');$('#run-demo').setAttribute('aria-label','停止自动演示');
  const pause=async ms=>{await new Promise(r=>setTimeout(r,ms));return demoRunning&&demoToken===token;};
  if(scene==='browse'){
    beginHold('right','demo');if(!await pause(550))return;chooseDirection('left');if(!await pause(850))return;releaseHold('demo');
    if(!await pause(900))return;beginHold('right','demo');if(!await pause(500))return;chooseDirection('right');if(!await pause(750))return;releaseHold('demo');
    if(!await pause(700))return;openTabs();showToast('接下来用 L 选择一个标签，或 R 取消。');
  }else{
    const el=$('[data-selectable]');el?.scrollIntoView({block:'nearest'});const box=rectLocal(el);const center={x:(box.x+box.right)/2,y:(box.y+box.bottom)/2},rx=(box.right-box.x)/2+2,ry=(box.bottom-box.y)/2+3;
    beginHold('draw','demo');if(!await pause(250))return;
    for(let i=0;i<=44;i++){if(!held)return;const a=i/44*Math.PI*2;held.points.push({x:center.x+Math.cos(a)*rx,y:center.y+Math.sin(a)*ry});$('#ink-path').setAttribute('d',held.points.map((p,j)=>`${j?'L':'M'}${p.x} ${p.y}`).join(' '));if(!await pause(20))return;}
    releaseHold('demo');if(!await pause(600))return;
    if(scene==='selection'){openCommands();showToast('选区已进入指令上下文，请选择一个动作。');}
    else{beginHold('voice','demo');if(!await pause(1600))return;releaseHold('demo');showToast('模拟转写已就绪。请检查后自行确认。');}
  }
  if(demoToken===token)cancelDemo();
}

document.addEventListener('click',e=>{
  const target=e.target.closest('button,[data-selectable]');if(!target||target.disabled)return;
  if(target.dataset.scene){setScene(target.dataset.scene);return;}
  if(target.dataset.tab){switchTab(target.dataset.tab);return;}
  if(target.dataset.switch){switchTab(target.dataset.switch);return;}
  if(target.dataset.gesture){cancelEverything();performGesture(target.dataset.gesture);return;}
  if(target.dataset.command){if(target.dataset.command==='commands')openCommands();else runCommand(target.dataset.command);return;}
  if(target.hasAttribute('data-close-sheet')){closeSheet();return;}
  if(target.dataset.sample){$('#transcript').value=target.dataset.sample;$('#transcript').focus();return;}
  if(target.dataset.primary==='interpret'){interpretTranscript();return;}
  if(target.dataset.primary==='apply'){applyResult();return;}
  if(target.hasAttribute('data-note-undo')){undo();return;}if(target.hasAttribute('data-note-redo')){undo(true);return;}
  if(target.hasAttribute('data-open-article')){visit('article');return;}if(target.hasAttribute('data-open-index')){visit('index');return;}
  if(target.dataset.selectable&&state.mode==='idle'&&!held){if(state.selection?.ids.includes(target.dataset.selectable))clearSelection();else{selectElements([target]);showToast('已选择正文 · 可以圈画或调用指令处理。');}}
});
$('#nav-back').onclick=()=>navigate('back');$('#nav-forward').onclick=()=>navigate('forward');$('#reload').onclick=reload;$('#new-tab').onclick=addTab;$('#open-commands').onclick=openCommands;$('#reset').onclick=reset;$('#run-demo').onclick=runDemo;$('#clear-selection').onclick=clearSelection;
function openGuide(){cancelEverything();$('#guide-dialog').showModal();}
$('#open-guide').onclick=openGuide;$('#open-mapping').onclick=openGuide;$('#close-guide').onclick=()=>$('#guide-dialog').close();
$('#guide-dialog').addEventListener('click',e=>{if(e.target===$('#guide-dialog')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close();}});
$('#sheet-backdrop').addEventListener('click',e=>{if(e.target===$('#sheet-backdrop'))closeSheet();});
document.addEventListener('input',e=>{if(e.target.id==='command-search')renderCommandList(e.target.value);if(e.target.id==='note-body'){editorDirty=true;clearSelection();}});
document.addEventListener('change',e=>{if(e.target.dataset.check!==undefined)state.checks[e.target.dataset.check]=e.target.checked;});
document.addEventListener('focusout',e=>{if(e.target.id==='note-body'){flushEdit();const t=activeTab();const undoButton=$('[data-note-undo]'),redoButton=$('[data-note-redo]');if(undoButton)undoButton.disabled=!t.undo.length;if(redoButton)redoButton.disabled=!t.redo.length;}});
document.addEventListener('pointermove',movePointer);
document.addEventListener('pointerdown',e=>{
  if(!e.target.closest('#run-demo'))cancelDemo();
  const control=e.target.closest('[data-hold]');
  if(control&&e.button===0){e.preventDefault();control.focus({preventScroll:true});if(beginHold(control.dataset.hold,'pointer:'+e.pointerId)){try{control.setPointerCapture(e.pointerId);}catch{}}return;}
  if(desk.contains(e.target)&&e.button===2){e.preventDefault();movePointer(e);beginHold('right','pointer:'+e.pointerId);return;}
  if(!e.target.closest('#context-menu'))$('#context-menu').hidden=true;
  if(state.mode==='scroll'&&desk.contains(e.target)&&e.button===0){stopScroll();e.preventDefault();}
},true);
document.addEventListener('pointerup',e=>releaseHold('pointer:'+e.pointerId));
document.addEventListener('pointercancel',e=>releaseHold('pointer:'+e.pointerId,true));
document.addEventListener('lostpointercapture',e=>{if(held?.source==='pointer:'+e.pointerId)releaseHold(held.source,true);});
desk.addEventListener('contextmenu',e=>e.preventDefault());
$$('[data-hold]').forEach(el=>{
  el.addEventListener('contextmenu',e=>e.preventDefault());
  el.addEventListener('click',e=>{if(e.detail===0){const action=el.dataset.hold;if(action==='left')primaryAction();else if(action==='right'){if(!$('#sheet-backdrop').hidden)closeSheet();else openCommands();}else if(action==='voice')openTranscript();else{showToast('按住键盘 D，然后移动指针圈画。');}}});
});
document.addEventListener('keydown',e=>{
  if(e.code==='Escape'){if($('#guide-dialog').open)return;e.preventDefault();cancelEverything(true);return;}
  if($('#guide-dialog').open)return;
  if(e.code==='Tab'&&!$('#sheet-backdrop').hidden){const els=$$('#command-sheet button:not(:disabled), #command-sheet input, #command-sheet textarea');const first=els[0],last=els.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}return;}
  const typing=e.target.matches('input,textarea,[contenteditable="true"]');
  if(!e.repeat)cancelDemo();
  if((e.metaKey||e.ctrlKey)&&e.code==='KeyK'){e.preventDefault();openCommands();return;}
  if(typing){
    if(e.target.id==='command-search'&&['ArrowDown','ArrowUp','Enter'].includes(e.code)){}else if(e.target.id==='transcript'&&e.code==='Enter'&&(e.metaKey||e.ctrlKey)){e.preventDefault();interpretTranscript();return;}else return;
  }
  if(e.metaKey||e.ctrlKey||e.altKey)return;
  if(['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.code)){
    if(state.mode==='gesture'){e.preventDefault();keyboardArrow=true;chooseDirection({ArrowUp:'up',ArrowDown:'down',ArrowLeft:'left',ArrowRight:'right'}[e.code]);return;}
    if((state.mode==='commands'||state.mode==='tabs')&&['ArrowUp','ArrowDown'].includes(e.code)){e.preventDefault();if(currentCommands.length){focusedIndex=(focusedIndex+(e.code==='ArrowDown'?1:-1)+currentCommands.length)%currentCommands.length;highlight();$('#command-sheet .highlight')?.scrollIntoView({block:'nearest'});}return;}
  }
  if(e.code==='Enter'&&!$('#sheet-backdrop').hidden){e.preventDefault();primaryAction();return;}
  const action={Digit1:'left',KeyL:'left',Digit2:'right',KeyR:'right',Space:'voice',KeyD:'draw'}[e.code];
  if(action){e.preventDefault();if(!e.repeat)beginHold(action,'key:'+e.code);}
});
document.addEventListener('keyup',e=>{if(held?.source==='key:'+e.code){e.preventDefault();releaseHold('key:'+e.code);}});
// Cancellation never applies pending AI results, and never turns a hold into a click.
window.addEventListener('blur',()=>cancelEverything());
document.addEventListener('visibilitychange',()=>{if(document.hidden)cancelEverything();});
window.addEventListener('pagehide',()=>cancelEverything());
$('#page-scroll').addEventListener('scroll',()=>{if(state.selection?.box)clearSelection();});
let resizeWidth=desk.clientWidth,resizeHeight=desk.clientHeight;
new ResizeObserver(()=>{if(!state)return;if(resizeWidth!==desk.clientWidth||resizeHeight!==desk.clientHeight){cancelEverything();clearSelection();resizeWidth=desk.clientWidth;resizeHeight=desk.clientHeight;}}).observe(desk);
reset();
