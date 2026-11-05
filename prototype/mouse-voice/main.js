import {Interaction,TIMING,clamp,boxFromPoints,velocity} from './interaction.js';
import {W,sceneData,escape as esc,cropSvg,svgUri} from './scene.js';
import {mountController} from '../desktop/vendor/controller-id06.js';
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const model=mountController($('#model')),surface=$('#surface'),scene=$('#scene'),desktop=$('#desktop');
const modes={pointer:['普通鼠标','L 点击 / 拖动 · R 右键'],radial:['快捷圆盘','指向图标 · L 进入 · R 关闭'],mark:['准备圈画','拖动完成一次 · R 取消'],draw:['圈画中','松开侧键，整理成选区'],scroll:['倾斜滚动','回中停止 · 按住 L 精调 · R 退出'],page:['拨动翻页','按住侧键 → 左右拨 → 松开'],zoom:['拧动缩放','手腕左右转动 · R 退出'],pan:['抓住画布','按住 L 拖动 · R 退出'],laser:['临时指示','移动留下短暂轨迹 · R 退出'],voice:['正在听你说','目标已锁定 · 松开检查文字'],review:['检查请求','核对选区与文字，再确认发送'],sending:['模拟发送','等待本地示例结果 · R 取消'],compare:['修改前后对照','左拨看原来 · 右拨看修改 · R 退出']};
const radialItems=[['scroll','↕','滚动'],['page','⇥','翻页'],['zoom','⊕','缩放'],['pan','✥','平移'],['mark','↗','标注'],['ai','✦','AI 操作']];
let state={app:'coding',page:1,after:false,email:'hello@studio.design',note:{x:0,y:0}},data,regions=[],arrows=[],nextId=1,activeId=null,path=[],adjust=null,drag=null,zoom=1,radialIndex=0,radialOrigin={x:0,y:0},cursorPoint={x:600,y:350},voiceContext=null,lastRequest=null,previewAfter=true,beforeApplied=false,undoState=null,requestToken=0,demoToken=0,demoActive=false,toastTimer,laserPoints=[],drawingLatch=false,physicalPointers=new Map(),lastTime=0,contextHovered=null,ready=false,modalReturn=null;
const engine=new Interaction(handle);
let pointedUI=null,laserWasVisible=false;
function toast(text){clearTimeout(toastTimer);$('#toast').textContent=text;$('#toast').hidden=false;toastTimer=setTimeout(()=>$('#toast').hidden=true,2700);$('#event-line').textContent=text;}
function guide(title,copy,step=0){$('#guide-title').textContent=title;$('#guide-copy').textContent=copy;$$('#guide-progress span').forEach((e,i)=>e.classList.toggle('active',i===step));}
function ratio(){return scene.getBoundingClientRect().width/W;}
function localPoint(e){const b=scene.getBoundingClientRect(),s=b.width/W;return {x:clamp((e.clientX-b.left)/s,0,W),y:clamp((e.clientY-b.top)/s,0,data.height)};}
function stagePoint(p=engine.point){const a=scene.getBoundingClientRect(),b=desktop.getBoundingClientRect(),s=a.width/W;return {x:a.left-b.left+p.x*s,y:a.top-b.top+p.y*s};}
function hitAt(p){return [...data.targets].reverse().find(t=>p.x>=t.x&&p.x<=t.x+t.w&&p.y>=t.y&&p.y<=t.y+t.h)||{id:'page',label:'当前画面',x:Math.max(0,p.x-110),y:Math.max(0,p.y-65),w:220,h:130};}
function pageLabel(){return state.app==='pdf'?'PDF · 第 '+state.page+' / 3 页':state.app==='image'?'设计稿 · 第 '+state.page+' / 3 张':state.app==='browser'?'浏览器 · 上一屏 / 下一屏（保留网页）':'代码编辑器 · 上一屏 / 下一屏';}
function applyScale(){const fit=['pdf','image'].includes(state.app)?Math.min(1,surface.clientHeight/data.height*W/surface.clientWidth):1;scene.style.width=zoom*fit*100+'%';scene.style.marginInline=['pdf','image'].includes(state.app)?'auto':'0';}
function renderScene(){
  data=sceneData({...state,after:engine.mode==='compare'?(previewAfter?true:beforeApplied):state.after});scene.setAttribute('viewBox',`0 0 ${W} ${data.height}`);
  scene.innerHTML=`<defs><marker id="arrowhead" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto"><path d="M0 0 8 4 0 8" fill="none" stroke="#edb573" stroke-width="2"/></marker></defs><g font-family="Avenir Next, PingFang SC, sans-serif">${data.body}</g><g id="annotations"></g><g id="draft"></g><g id="laser-trail"></g>`;
  applyScale();$('#zoom-label').textContent=Math.round(zoom*100)+'%';$('#page-kind').textContent=pageLabel();$('#window-title').innerHTML=state.app==='coding'?'InviteForm.tsx <i>—</i> 预览工作区':state.app==='browser'?'localhost:3000 / studio <i>—</i> 浏览器':pageLabel();
  renderAnnotations();positionActions();
}
function renderAnnotations(){
  const html=regions.filter(r=>r.app===state.app&&r.page===state.page).map(r=>{const b=r.box;return `<g data-region="${r.id}"><rect class="region-box" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="4"/><circle cx="${b.x+13}" cy="${b.y+13}" r="12" fill="#f5b476" stroke="#af763a"/><text x="${b.x+13}" y="${b.y+17}" text-anchor="middle" font-size="12" fill="#714a28" pointer-events="none">${r.id}</text>${[['nw',b.x,b.y],['ne',b.x+b.w,b.y],['sw',b.x,b.y+b.h],['se',b.x+b.w,b.y+b.h]].map(([id,x,y])=>`<g data-handle="${id}" data-id="${r.id}" style="cursor:nwse-resize"><rect x="${x-14}" y="${y-14}" width="28" height="28" fill="transparent"/><rect class="region-handle" x="${x-5}" y="${y-5}" width="10" height="10" rx="1" pointer-events="none"/></g>`).join('')}</g>`;}).join('')+arrows.filter(a=>a.app===state.app&&a.page===state.page).map(a=>`<path class="annotation-arrow" d="M${a.from.x} ${a.from.y} L${a.to.x} ${a.to.y}"/>`).join('');
  $('#annotations').innerHTML=html;
}
function regionTargets(box){return data.targets.filter(t=>Math.max(t.x,box.x)<Math.min(t.x+t.w,box.x+box.w)&&Math.max(t.y,box.y)<Math.min(t.y+t.h,box.y+box.h));}
function snapshotRegion(r){r.image=svgUri(cropSvg(data.body,r.box));r.targets=regionTargets(r.box);r.viewport={width:surface.clientWidth,height:surface.clientHeight,scrollX:surface.scrollLeft,scrollY:surface.scrollTop,scale:ratio()};return r;}
function addRegion(points){const box=boxFromPoints(points,W,data.height);if(!box){toast('圈选太小，按住侧键再圈大一点。');return false;}const r=snapshotRegion({id:nextId++,box,path:points.map(p=>({...p})),app:state.app,page:state.page});regions.push(r);activeId=r.id;renderAnnotations();renderShelf();positionActions();guide('告诉 AI，要怎么改。','可以继续圈选第二个位置，或者画箭头。准备好后，按住扳机说出要求。',1);toast(`选区 ${r.id} 已锁定，可以拖动角点调整。`);return true;}
function finishDrawing(){
  if(engine.drawTool==='arrow'){if(path.length>1&&Math.hypot(path.at(-1).x-path[0].x,path.at(-1).y-path[0].y)>20){arrows.push({from:{...path[0]},to:{...path.at(-1)},app:state.app,page:state.page});toast('箭头已保存：方向会随选区一起交给 AI。');renderShelf();renderAnnotations();}else toast('箭头太短，请从一个位置拖到另一个位置。');}
  else addRegion(path);
  path=[];$('#draft').innerHTML='';drawingLatch=false;engine.drawTool='region';
}
function drawPath(){if(!path.length)return;$('#draft').innerHTML=engine.drawTool==='arrow'?`<path class="annotation-arrow" d="M${path[0].x} ${path[0].y} L${path.at(-1).x} ${path.at(-1).y}"/>`:`<path class="lasso-path" d="${path.map((p,i)=>`${i?'L':'M'}${p.x} ${p.y}`).join(' ')}"/>`;}
function renderShelf(){
  $('#context-count').textContent=regions.length?`${regions.length} 个选区 · ${arrows.length} 条箭头`:'还没有选区';
  $('#context-items').innerHTML=regions.length?regions.map(r=>`<div class="context-thumb"><img src="${r.image}" alt="选区 ${r.id} 截图"><b>${r.id}</b><button data-remove="${r.id}" aria-label="移除选区 ${r.id}">×</button><span>选区 ${r.id} · ${esc(r.targets[0]?.label||'画面区域')}</span></div>`).join(''):'<p class="empty-context">圈住一个问题，再画箭头告诉 AI 应该改到哪里。</p>';
  $('#context-foot').hidden=!regions.length&&!arrows.length;$('#arrow-count').textContent=`${arrows.length} 条关系箭头 · 坐标已保存`;
}
function positionActions(){const r=regions.find(x=>x.id===activeId),actions=$('#region-actions');actions.hidden=!r||r.app!==state.app||r.page!==state.page||engine.mode!=='pointer';if(actions.hidden)return;const p=stagePoint({x:r.box.x,y:r.box.y+r.box.h});if(p.y<45||p.y>desktop.clientHeight){actions.hidden=true;return;}actions.style.left=clamp(p.x,8,desktop.clientWidth-310)+'px';const top=p.y+42>desktop.clientHeight?stagePoint({x:r.box.x,y:r.box.y}).y-43:p.y+9;actions.style.top=clamp(top,75,desktop.clientHeight-42)+'px';}
function paintMode(){
  const [label,tip]=modes[engine.mode]||modes.pointer;$('#mode-label').textContent=engine.connected?label:'设备已断连';$('#mode-tip').textContent=engine.connected?tip:'重新连接后，恢复普通鼠标';$('#mode-pill').classList.toggle('special',engine.mode!=='pointer');surface.dataset.mode=engine.mode;
  for(const b of $$('[data-key]'))b.classList.toggle('held',engine.held.has(b.dataset.key));
  $('#radial').hidden=engine.mode!=='radial';$('#listening').hidden=engine.mode!=='voice';$('#compare-bar').hidden=engine.mode!=='compare';
  if(engine.mode!=='page')$('#page-preview').hidden=true;
  const hints={scroll:'上下倾斜控制速度；中心停止。按住 L 只是减速，不会退出。',page:'按住侧键，再左右移动或点轻拨。松开只翻一页。',radial:'将指针移到图标上，L 进入。圆盘跟随出现位置，不跟手漂移。',zoom:'水平移动模拟手腕转动：右转放大，左转缩小。',pan:'在画面内按住左键拖动，松手停住。',compare:'左拨看修改前，右拨看修改后；查看不会应用修改。'};
  $('#motion-hint').textContent=hints[engine.mode]||'先短按侧键打开圆盘，再选择要做的事。';$('.motion-control').classList.toggle('active',['scroll','page','zoom','compare','radial'].includes(engine.mode));$('#motion-title').textContent=engine.mode==='scroll'?'倾斜 = 滚动速度':engine.mode==='zoom'?'转动 = 缩放比例':'手腕动作模拟';
  const symbols={mark:engine.drawTool==='arrow'?'↗':'✎',draw:'✎',scroll:'↕',page:'⇥',zoom:'⊕',pan:'✥',laser:'●'};const c=$('#cursor');c.hidden=!symbols[engine.mode];if(symbols[engine.mode]){c.querySelector('span').textContent=symbols[engine.mode];c.querySelector('small').textContent=engine.mode==='scroll'?'0 px/s':label;c.style.left=clamp(cursorPoint.x+12,12,desktop.clientWidth-160)+'px';c.style.top=clamp(cursorPoint.y+12,48,desktop.clientHeight-55)+'px';}positionActions();
}
function openRadial(){
  $('#native-menu').hidden=true;$('#annotation-tools').hidden=true;radialIndex=0;const p=stagePoint();radialOrigin={x:clamp(p.x,166,desktop.clientWidth-166),y:clamp(p.y,173,desktop.clientHeight-166)};const r=$('#radial');r.style.left=radialOrigin.x-160+'px';r.style.top=radialOrigin.y-160+'px';
  r.querySelector('.radial-disc').innerHTML=radialItems.map((_,i)=>{const a=(i*60-120)*Math.PI/180,b=a+Math.PI/3;return `<path data-sector="${i}" d="M${160+76*Math.cos(a)} ${160+76*Math.sin(a)} L${160+157*Math.cos(a)} ${160+157*Math.sin(a)} A157 157 0 0 1 ${160+157*Math.cos(b)} ${160+157*Math.sin(b)} L${160+76*Math.cos(b)} ${160+76*Math.sin(b)} A76 76 0 0 0 ${160+76*Math.cos(a)} ${160+76*Math.sin(a)} Z"/>`;}).join('');
  r.querySelector('.radial-items').innerHTML=radialItems.map(([id,symbol,label],i)=>{const a=(i*60-90)*Math.PI/180;return `<button data-radial="${id}" data-index="${i}" style="left:${160+115*Math.cos(a)}px;top:${160+115*Math.sin(a)}px"><span class="symbol">${symbol}</span>${label}</button>`;}).join('');selectRadial(0);guide('指向图标，再按 L。','六个入口都放在光标旁。进入之后，屏幕只显示当前模式的操作。');
}
function selectRadial(index){radialIndex=(index+6)%6;const [,symbol,label]=radialItems[radialIndex];$('#radial-icon').textContent=symbol;$('#radial-name').textContent=label;$$('[data-sector]').forEach((e,i)=>e.classList.toggle('active',i===radialIndex));$$('[data-radial]').forEach((e,i)=>e.classList.toggle('active',i===radialIndex));}
function chooseRadial(id=radialItems[radialIndex][0]){
  if(id==='ai'){engine.enter('pointer');prepareReview();return;}
  if(id==='mark'){engine.enter('pointer');$('#annotation-tools').hidden=false;guide('继续圈选，或画箭头。','侧键长按默认圈选；也可点「画关系箭头」，拖出方向。');return;}
  engine.enter(id);
  const text={scroll:['轻轻倾斜，页面就滚动。','在右侧动作区上下移动，速度随倾斜改变；回中停止，按住 L 精调。'],page:['按住、轻拨、松开。',pageLabel()+'。松开前显示方向预览，没越过阈值就取消。'],zoom:['转动手腕，改变大小。','右侧动作区左右移动模拟拧动。回中停止；R 恢复普通鼠标。'],pan:['按住 L，抓住画布。','拖动可移动画布视野。R 随时退出，回到普通鼠标。']}[id];if(text)guide(...text);toast(modes[id][0]+' · R 退出');
}
function pageCommit(dir){$('#page-preview').hidden=true;if(!dir){toast('没有拨过触发距离，这次不翻页。');return;}if(['pdf','image'].includes(state.app)){const next=clamp(state.page+dir,1,3);if(next===state.page){toast(dir>0?'已到最后一页。':'已到第一页。');return;}state.page=next;surface.scrollTop=0;renderScene();}else surface.scrollTop+=dir*surface.clientHeight*.86;toast(pageLabel()+' · '+(dir>0?'向后翻一页':'向前翻一页'));}
function captureContext(){
  const selected=regions.map(r=>structuredClone(r)),target=structuredClone(hitAt(engine.point));
  if(!selected.length){const b={x:target.x,y:target.y,w:target.w,h:target.h};selected.push(snapshotRegion({id:'指向',box:b,path:[],app:state.app,page:state.page}));}
  return {regions:selected,arrows:structuredClone(arrows),point:{...engine.point},target,app:state.app,page:state.page,capturedAt:new Date().toISOString()};
}
function defaultWords(){const ids=voiceContext?.regions.map(r=>r.id)||[];return ids.length>1?`把①的按钮改成蓝色，宽度跟②的输入框对齐。`:voiceContext?.target.id==='error'&&!regions.length?'解释这个报错，告诉我需要检查哪一行。':'把这里的按钮改成蓝色，宽度跟上面的输入框对齐。';}
function showModal(html){modalReturn=document.activeElement;$('#modal').innerHTML=html;$('#modal-backdrop').hidden=false;$('#modal').querySelector('textarea,button')?.focus({preventScroll:true});}
function hideModal(){requestToken++;$('#modal-backdrop').hidden=true;$('#modal').innerHTML='';if(modalReturn?.isConnected)modalReturn.focus({preventScroll:true});modalReturn=null;}
function prepareReview(){voiceContext=captureContext();engine.enter('review');showReview();}
function requestSummary(){return {target:'Coding 软件 · 本地适配器模拟',source:{app:voiceContext.app,page:voiceContext.page,captured_at:voiceContext.capturedAt},regions:voiceContext.regions.map(r=>({id:r.id,document_rect:r.box,lasso:r.path,viewport:r.viewport,targets:r.targets.map(t=>({element:t.element,file:t.file,lines:t.lines}))})),arrows:voiceContext.arrows,locked_pointer:voiceContext.point};}
function showReview(){
  if(!voiceContext)voiceContext=captureContext();const summary=requestSummary();
  showModal(`<div class="modal-head"><div><p class="eyebrow">CIRCLE + VOICE → CODING</p><h2 id="modal-title">这次，就改这里。</h2><p>选区和指向目标已经锁定。核对下面的内容，再确认发送。</p></div><button data-cancel>R / 取消</button></div><div class="review-regions">${voiceContext.regions.map(r=>`<figure><img src="${r.image}" alt="已锁定的选区 ${r.id}"><figcaption>${esc(r.id==='指向'?'指向目标':'选区 '+r.id)} · ${esc(r.targets[0]?.label||'画面区域')}</figcaption></figure>`).join('')}</div><label class="review-label" for="transcript">你的要求 <span>· 示例转写，可直接编辑</span></label><textarea id="transcript">${esc(defaultWords())}</textarea><div class="review-snapshot"><b>${voiceContext.regions.length} 张选区截图 ＋ 圈选坐标 ＋ ${voiceContext.arrows.length} 条箭头 ＋ 语音文字</b><br>接收方：Coding 软件（本地模拟）<br>附加上下文：<code>${esc(voiceContext.regions.flatMap(r=>r.targets).find(t=>t.file)?.file||voiceContext.target.element||'当前画面')}</code> · 本沙盒已知对象，未连接真实插件<details><summary>查看本次坐标与对象信息</summary><pre>${esc(JSON.stringify(summary,null,2))}</pre></details></div><p class="technical-note">这里使用示例语音与本地结果，不调用麦克风或外部 AI。截图取自上方实际沙盒画面。</p><p id="validation" class="validation" hidden></p><div class="review-actions"><button id="sample-request">使用蓝色 / 对齐示例</button><button class="primary" id="send-request">确认发送给 Coding · 模拟</button></div>`);
  guide('确认内容，再发送。','①、②和箭头都是本次请求的一部分；移动手柄不会改变已经锁定的目标。',2);
}
async function pngFromSvg(uri){const img=new Image();img.src=uri;await img.decode();const canvas=document.createElement('canvas');canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;canvas.getContext('2d').drawImage(img,0,0);return canvas.toDataURL('image/png');}
async function sendRequest(){
  const words=$('#transcript')?.value.trim();if(!words){$('#validation').hidden=false;$('#validation').textContent='请先写下要做什么，再发送。';return;}
  const token=++requestToken,button=$('#send-request');button.disabled=true;button.textContent='正在整理截图…';
  try{
    const pictures=await Promise.all(voiceContext.regions.map(r=>pngFromSvg(r.image)));if(token!==requestToken)return;
    lastRequest={...requestSummary(),id:'LOCAL-'+String(Date.now()).slice(-6),instruction:words,screenshots:pictures.map((data_url,i)=>({region_id:voiceContext.regions[i].id,mime:'image/png',data_url}))};
    engine.enter('sending');$('#modal').innerHTML=`<div class="modal-head"><div><p class="eyebrow">LOCAL REQUEST RECEIVED</p><h2 id="modal-title">请求已经整理好了。</h2><p>${esc(lastRequest.id)} · 本地适配器已收到 ${pictures.length} 张 PNG 截图</p></div><button data-cancel>R / 取消</button></div><div class="request-receipt">截图、坐标、关系箭头和文字已组成同一条请求。<br>正在准备按钮「蓝色＋宽度对齐」的本地示例结果。</div><p class="technical-note">本原型只演示这一组固定修改，不会执行任意要求，也没有发送到外部软件。</p>`;
    await new Promise(r=>setTimeout(r,950));if(token!==requestToken)return;
    if(!/蓝|宽度|对齐/.test(words)){
      engine.enter('review');
      const explains=/解释|报错|检查/.test(words);
      showModal(`<div class="modal-head"><div><p class="eyebrow">LOCAL RESPONSE / ${esc(lastRequest.id)}</p><h2 id="modal-title">${explains?'先理解这个报错。':'请求已整理，等待真实适配器。'}</h2></div><button data-cancel>返回画面</button></div><div class="request-receipt">${explains?'示例诊断：检查 sendInvite 中读取属性的对象是否已经初始化，以及异步数据是否已返回。<br>定位：src/components/InviteForm.tsx:47。<br>这次是解释请求，不产生代码修改。':'选区截图、坐标、箭头和你的原始要求已完整保留。<br>本页支持蓝色 / 宽度对齐的修改示例，其他要求不伪造修改结果。'}</div><p class="technical-note">本地固定示例；未调用 AI，未修改外部文件。</p>`);
      guide(explains?'解释已返回，没有改动代码。':'请求已保留。','按 R 返回普通鼠标，继续圈选或提出新的要求。',3);return;
    }
    hideModal();beforeApplied=state.after;previewAfter=true;engine.enter('compare');renderScene();surface.scrollTop=0;paintCompare();guide('左右拨动，看前后差别。','这是修改预览。只有点击「确认应用到沙盒」，才会保留这次修改。',3);toast('本地示例已返回 · 修改尚未应用');
  }catch(error){if(token!==requestToken)return;engine.enter('review');showReview();$('#validation').hidden=false;$('#validation').textContent='截图整理失败，请重新圈选后重试。';console.warn('Local screenshot capture failed:',error);}
}
function paintCompare(){$$('[data-compare]').forEach(e=>e.classList.toggle('active',e.dataset.compare===(previewAfter?'after':'before')));$('#zoom-label').textContent=(previewAfter?'修改后 · ':'修改前 · ')+Math.round(zoom*100)+'%';}
function applyResult(){if(engine.mode!=='compare')return;undoState=state.after;state.after=true;regions=[];arrows=[];activeId=null;renderShelf();engine.enter('pointer');renderScene();$('#undo').disabled=false;guide('修改已应用，可随时撤销。','现在又是普通鼠标。可以继续点击、滚动，或圈住下一个问题。',3);toast('已应用到本地沙盒 · 外部文件未改变');}
function cancelAll(reason){engine.cancel(reason);}
function handle(e){
  if(!ready)return;
  if(e.type==='edge'){model.press({L:'left',R:'right',V:'voice',S:'draw'}[e.key],e.edge==='down');}
  if(e.type==='mode'){paintMode();if(engine.mode==='radial')openRadial();}
  if(e.type==='choose')chooseRadial();
  if(e.type==='ui-click'&&pointedUI?.isConnected&&pointedUI.closest('#modal,#compare-bar'))pointedUI.click();
  if(e.type==='draw-start'){path=[e.point||{...engine.point}];$('#region-actions').hidden=true;$('#annotation-tools').hidden=true;drawPath();}
  if(e.type==='draw-point'){const last=path.at(-1);if(!last||Math.hypot(e.point.x-last.x,e.point.y-last.y)>2){path.push({...e.point});drawPath();}}
  if(e.type==='draw-end')finishDrawing();
  if(e.type==='voice-arm'){if(engine.mode!=='review'&&engine.mode!=='compare')voiceContext=captureContext();$('#locked-label').textContent=regions.length?regions.map(r=>'选区 '+r.id).join('、'):voiceContext?.target.label||'当前目标';}
  if(e.type==='voice-start'){hideModal();$('#region-actions').hidden=true;$('#annotation-tools').hidden=true;guide('目标锁住了，继续说。','手柄可以轻微移动，“这里”仍指按下扳机时的那个位置。',1);}
  if(e.type==='voice-preview')showReview();
  if(e.type==='recenter'){engine.point={x:W/2,y:clamp((surface.scrollTop+surface.clientHeight/2)/ratio(),0,data.height)};cursorPoint=stagePoint();engine.angle={x:0,y:0};paintMotion();toast('光标已居中 · 已重新建立中立姿态');}
  if(e.type==='page-preview'){$('#page-preview').hidden=false;$('#page-preview').innerHTML=(e.direction>0?'下一页 →':e.direction<0?'← 上一页':'继续向左 / 右拨')+`<small>${esc(pageLabel())} · 松开${e.direction?'执行':'取消'}</small>`;}
  if(e.type==='page-commit')pageCommit(e.direction);
  if(e.type==='scroll'){if(e.delta)surface.scrollTop+=e.delta;$('#motion-value').textContent=Math.abs(e.speed)<1?'停止区':Math.round(e.speed)+' px/s';$('#cursor small').textContent=(engine.slow?'精调 ':'')+(Math.abs(e.speed)<1?'停止':Math.round(e.speed)+' px/s');}
  if(e.type==='zoom'){zoom=clamp(zoom+e.delta,.7,2.2);applyScale();$('#zoom-label').textContent=Math.round(zoom*100)+'%';$('#cursor small').textContent=Math.round(zoom*100)+'%';positionActions();}
  if(e.type==='compare'){previewAfter=e.after;renderScene();paintCompare();}
  if(e.type==='pan'){surface.scrollLeft-=e.dx*ratio();surface.scrollTop-=e.dy*ratio();}
  if(e.type==='mouse'){
    if(e.button==='left'&&e.edge==='down'){contextHovered=hitAt(engine.point);drag={start:{...engine.point},note:{...state.note},moved:false};$('#native-menu').hidden=true;}
    if(e.button==='left'&&e.edge==='up'){if(!e.cancelled&&!drag?.moved)clickTarget(contextHovered);drag=null;}
    if(e.button==='right'&&e.edge==='up'&&!e.cancelled){const p=stagePoint();$('#native-menu').hidden=false;$('#native-menu').style.left=clamp(p.x,8,desktop.clientWidth-165)+'px';$('#native-menu').style.top=clamp(p.y,45,desktop.clientHeight-90)+'px';toast('普通右键菜单 · 没有唤起 AI');}
  }
  if(e.type==='drag'&&drag&&contextHovered?.id==='note'){const dx=e.point.x-drag.start.x,dy=e.point.y-drag.start.y;if(Math.hypot(dx,dy)>4){drag.moved=true;state.note={x:clamp(drag.note.x+dx,-55,170),y:clamp(drag.note.y+dy,-25,180)};renderScene();}}
  if(e.type==='cancel'){hideModal();laserPoints=[];path=[];adjust=null;drag=null;drawingLatch=false;$('#draft')?.replaceChildren();$('#radial').hidden=true;$('#region-actions').hidden=true;$('#annotation-tools').hidden=true;$('#listening').hidden=true;$('#native-menu').hidden=true;$('#live-input').hidden=true;$('#page-preview').hidden=true;$('#cursor').hidden=true;for(const k of ['left','right','voice','draw'])model.press(k,false);renderScene();paintMotion();toast(e.reason+' · 已恢复普通鼠标');}
  if(e.type==='connection'){$('#connection-state').textContent=e.connected?'模拟连接':'设备断连';$('#disconnect').textContent=e.connected?'模拟断连':'重新连接';paintMode();}
  if(e.type==='blocked')toast('先松开当前按键，再开始下一个动作。');
  if(e.type!=='scroll'&&e.type!=='zoom')paintMode();
}
function clickTarget(t){if(!t)return;if(t.id==='button')toast('普通左键点击：已触发示例按钮。');else if(t.id==='input'){const p=stagePoint(t),s=ratio(),el=$('#live-input');el.hidden=false;el.style.left=p.x+'px';el.style.top=p.y+'px';el.style.width=t.w*s+'px';el.style.height=t.h*s+'px';el.value=state.email;el.focus();}else if(t.id==='note')toast('按住 L 移动，可以拖动这张便笺。');}
function paintMotion(){const a=engine.angle;$('#motion-pad i').style.transform=`translate(${a.x*5}px,${a.y*2.4}px)`;if(engine.mode!=='scroll')$('#motion-value').textContent=Math.abs(a.x)+Math.abs(a.y)<2?'中立位':`${a.x.toFixed(0)}° / ${a.y.toFixed(0)}°`;}
function tilt(x,y){engine.tilt(x,y);paintMotion();if(engine.mode==='radial'&&Math.hypot(x,y)>4)selectRadial(Math.round((Math.atan2(y,x)*180/Math.PI+90)/60));if(engine.mode==='page'&&engine.held.has('S')){const h=engine.held.get('S');engine.move({x:h.start.x+x*7,y:h.start.y});}}
function tap(key){engine.down(key);engine.up(key,performance.now()+30);}
function armDrawing(tool){if(!engine.connected)return;engine.cancel('准备标注');engine.arm(tool);drawingLatch=true;$('#annotation-tools').hidden=true;guide(tool==='arrow'?'拖一条箭头，表达关系。':'拖动一圈，围住目标。',tool==='arrow'?'从问题位置拖到目标位置。松开后保留箭头，再说出要求。':'这是电脑模拟入口。拖动鼠标圈住按钮，松开生成选区。');}
function nudge(direction){if(engine.mode==='page'){if(!engine.held.has('S')){engine.down('S');const h=engine.held.get('S');if(!h)return;engine.move({x:h.start.x+direction*75,y:h.start.y});setTimeout(()=>{if(engine.mode==='page'&&engine.held.get('S')===h)engine.up('S');},480);return;}const h=engine.held.get('S');engine.move({x:h.start.x+direction*75,y:h.start.y});}else if(engine.mode==='compare'){tilt(0,0);tilt(direction*10,0);tilt(0,0);}else if(engine.mode==='radial')selectRadial(radialIndex+direction);else if(engine.mode==='zoom'){zoom=clamp(zoom+direction*.1,.7,2.2);renderScene();}else toast('先从快捷圆盘进入翻页、缩放或对比。');}
async function simulatedVoice(){if(engine.mode==='review'||engine.mode==='sending')return;stopDemo();engine.cancel('准备语音');engine.down('V');const token=++demoToken;await new Promise(r=>setTimeout(r,800));if(token!==demoToken||!engine.held.has('V'))return;engine.up('V');}
function stopDemo(){demoToken++;if(demoActive){demoActive=false;$('#demo').textContent='跟着体验一遍 ↗';$('#demo').classList.remove('demo-stop');engine.cancel('引导演示已停止');}}
async function demo(){
  if(demoActive){stopDemo();return;}reset();demoActive=true;const token=++demoToken;$('#demo').textContent='停止演示 ■';$('#demo').classList.add('demo-stop');const pause=async ms=>{await new Promise(r=>setTimeout(r,ms));return demoActive&&token===demoToken;};
  guide('先滚动，找到内容。','演示正在运行。任何手动操作都可以接管。');tap('S');if(!await pause(800))return;chooseRadial('scroll');tilt(0,9);if(!await pause(900))return;tilt(0,0);if(!await pause(650))return;tap('R');surface.scrollTop=0;if(!await pause(700))return;
  engine.point={x:413,y:371};engine.down('S');if(!await pause(250))return;for(const p of [{x:670,y:371},{x:678,y:448},{x:413,y:448},{x:408,y:373}]){engine.move(p);if(!await pause(180))return;}engine.up('S');if(!await pause(700))return;
  engine.point={x:417,y:287};engine.down('S');if(!await pause(250))return;for(const p of [{x:950,y:287},{x:950,y:366},{x:415,y:366},{x:417,y:287}]){engine.move(p);if(!await pause(140))return;}engine.up('S');if(!await pause(600))return;
  engine.drawTool='arrow';engine.point={x:690,y:417};engine.down('S');if(!await pause(250))return;engine.move({x:907,y:367});if(!await pause(420))return;engine.up('S');if(!await pause(700))return;
  engine.point={x:500,y:405};engine.down('V');if(!await pause(1150))return;engine.up('V');demoActive=false;$('#demo').textContent='跟着体验一遍 ↗';$('#demo').classList.remove('demo-stop');guide('轮到你确认发送。','演示停在这里：检查两张截图、箭头和文字。发送后，就能左右拨动看修改前后。',2);
}
function reset(){stopDemo();hideModal();engine.cancel('重新开始');engine.connected=true;state={app:'coding',page:1,after:false,email:'hello@studio.design',note:{x:0,y:0}};regions=[];arrows=[];nextId=1;activeId=null;zoom=1;voiceContext=null;lastRequest=null;undoState=null;engine.point={x:540,y:410};cursorPoint={x:500,y:300};engine.drawTool='region';$$('[data-app]').forEach(e=>e.classList.toggle('active',e.dataset.app==='coding'));$('#undo').disabled=true;$('#disconnect').textContent='模拟断连';$('#connection-state').textContent='模拟连接';surface.scrollTop=0;surface.scrollLeft=0;renderScene();renderShelf();paintMode();paintMotion();$('#toast').hidden=true;guide('圈住橙色按钮。','按住侧键，移动光标围住按钮，再松开。也可以先点下方「圈选一次」。');}
function showRules(){
  engine.enter('review');
  showModal(`<div class="modal-head"><div><p class="eyebrow">A MOUSE, WITH A LITTLE MORE.</p><h2 id="modal-title">熟悉的动作，清楚的边界。</h2><p>普通鼠标始终是默认状态。只有主动进入特殊模式，按键才承担对应操作。</p></div><button data-cancel>关闭</button></div><div class="rules-grid"><div class="rule"><b>L / R：普通鼠标</b><p>L 点击、按住拖动，R 原生右键。普通模式不触发圆盘、语音或键盘层。原型的虚拟 R 演示普通应用菜单。</p></div><div class="rule"><b>侧键：短圆盘，长圈画</b><p>短按在光标旁打开六项圆盘；保持 180 ms 进入圈画，松开只生成选区，不补发短按。可连续圈选，角点可调整。</p></div><div class="rule"><b>扳机：按下就锁定目标</b><p>按下瞬间固定对象；保持 280 ms 进入示例语音，松开检查转写。双击窗口 300 ms，只居中并重设中立位。</p></div><div class="rule"><b>滚动：角度决定速度</b><p>±2° 为停止区，倾角越大越快。按住 L 降至 18% 速度；回中停止，R 或侧键短按退出。参数待实机验证。</p></div><div class="rule"><b>翻页：松开才执行</b><p>侧键按住后左右拨，54 个场景坐标单位为原型阈值；每轮只翻一页。PDF / 图片换页；代码 / 浏览器按屏移动，不触发网页后退。</p></div><div class="rule"><b>模式互斥，R 统一退出</b><p>圈画、滚动、翻页互斥。断连 / 失焦清除在途输入、停止移动并取消未确认流程。已经保存的选区保留。</p></div></div><div class="contract"><span>圈选截图 + 坐标</span>→<span>锁定目标 + 语音文字</span>→<span>确认发送</span>→<span>适配器回执</span>→<span>修改前后</span>→<span>独立确认应用</span></div><p class="technical-note">本页截图来自实际 SVG 沙盒；PNG、标注和对象信息组成真实的本地请求对象。未连接蓝牙、麦克风、编辑器、浏览器插件或 AI；文件位置与元素为示例上下文。画圈滚轮、下滑小圈等高级手势留待后续验证。</p>`);
}

document.addEventListener('pointerdown',e=>{
  if(!e.target.closest('#demo'))stopDemo();
  if(e.button===2&&(engine.mode!=='pointer'||!$('#modal-backdrop').hidden)){e.preventDefault();return;}
  const k=e.target.closest('[data-key]');if(k&&e.button===0){e.preventDefault();physicalPointers.set(e.pointerId,k.dataset.key);engine.down(k.dataset.key);k.setPointerCapture(e.pointerId);return;}
  if(e.target.closest('#region-actions,#annotation-tools,.simulation,.motion-shortcuts,#radial'))e.preventDefault();
  if(!e.target.closest('#surface'))return;
  engine.point=localPoint(e);cursorPoint=stagePoint();
  if(e.button===2)return;
  if(e.button!==0||!engine.connected)return;
  if(['voice','review','sending','compare','radial'].includes(engine.mode))return;
  const h=e.target.closest('[data-handle]');if(h&&engine.mode==='pointer'){e.preventDefault();const r=regions.find(x=>x.id===Number(h.dataset.id));adjust={id:r.id,handle:h.dataset.handle,box:{...r.box}};surface.setPointerCapture(e.pointerId);return;}
  const reg=e.target.closest('[data-region]');if(reg&&engine.mode==='pointer'){activeId=Number(reg.dataset.region);positionActions();return;}
  e.preventDefault();physicalPointers.set(e.pointerId,'L');engine.down('L');surface.setPointerCapture(e.pointerId);
},true);
document.addEventListener('pointermove',e=>{
  pointedUI=e.target.closest('#modal button,#compare-bar button');
  if(e.target.closest('#radial')){const p=e.target.closest('[data-index]');if(p)selectRadial(Number(p.dataset.index));return;}
  if(engine.mode==='radial'&&e.target.closest('#surface')){const b=desktop.getBoundingClientRect(),x=e.clientX-b.left-radialOrigin.x,y=e.clientY-b.top-radialOrigin.y;if(Math.hypot(x,y)>65)selectRadial(Math.round((Math.atan2(y,x)*180/Math.PI+90)/60));return;}
  const b=surface.getBoundingClientRect(),inside=e.clientX>=b.left&&e.clientX<=b.right&&e.clientY>=b.top&&e.clientY<=b.bottom;
  if(!inside)return;
  const p=localPoint(e);cursorPoint={x:e.clientX-desktop.getBoundingClientRect().left,y:e.clientY-desktop.getBoundingClientRect().top};
  if(adjust){const r=regions.find(x=>x.id===adjust.id),o=adjust.box;let x=o.x,y=o.y,right=o.x+o.w,bottom=o.y+o.h;if(adjust.handle.includes('w'))x=clamp(p.x,0,right-14);else right=clamp(p.x,x+14,W);if(adjust.handle.includes('n'))y=clamp(p.y,0,bottom-14);else bottom=clamp(p.y,y+14,data.height);r.box={x,y,w:right-x,h:bottom-y};renderAnnotations();return;}
  engine.move(p);
  if(engine.mode==='laser'){laserPoints.push({...p,at:performance.now()});}
  if(['mark','draw','pan','laser'].includes(engine.mode))paintMode();
});
function release(e,cancelled=false){if(adjust){const r=regions.find(x=>x.id===adjust.id);if(cancelled)r.box=adjust.box;else{const old=adjust.box;r.path=r.path.map(p=>({x:r.box.x+(p.x-old.x)*r.box.w/old.w,y:r.box.y+(p.y-old.y)*r.box.h/old.h}));snapshotRegion(r);}adjust=null;renderAnnotations();renderShelf();positionActions();}const k=physicalPointers.get(e.pointerId);physicalPointers.delete(e.pointerId);if(k){if(cancelled)engine.cancel('操作中断');engine.up(k);}paintMode();}
document.addEventListener('pointerup',e=>release(e));document.addEventListener('pointercancel',e=>release(e,true));
document.addEventListener('contextmenu',e=>{if(engine.mode!=='pointer'||!$('#modal-backdrop').hidden){e.preventDefault();engine.cancel('R 退出');}});
surface.addEventListener('scroll',()=>{positionActions();$('#live-input').hidden=true;},{passive:true});
$('#motion-pad').addEventListener('pointermove',e=>{const r=e.currentTarget.getBoundingClientRect();tilt((e.clientX-r.left-r.width/2)/(r.width/2)*14,(e.clientY-r.top-r.height/2)/(r.height/2)*14);});
$('#motion-pad').addEventListener('pointerleave',()=>tilt(0,0));
document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.radial){chooseRadial(b.dataset.radial);return;}
  if(b.dataset.action==='speak'){simulatedVoice();return;}
  if(b.dataset.action==='annotate'){$('#annotation-tools').hidden=false;$('#region-actions').hidden=true;return;}
  if(b.dataset.action==='request'){prepareReview();return;}
  if(b.dataset.action==='close-tools'){$('#annotation-tools').hidden=true;return;}
  if(b.dataset.tool){if(b.dataset.tool==='laser'){engine.enter('laser');$('#annotation-tools').hidden=true;}else armDrawing(b.dataset.tool);return;}
  if(b.dataset.remove){regions=regions.filter(r=>r.id!==Number(b.dataset.remove));activeId=regions.at(-1)?.id;renderAnnotations();renderShelf();positionActions();return;}
  if(b.dataset.app){engine.cancel('切换场景');state.app=b.dataset.app;state.page=1;voiceContext=null;zoom=1;surface.scrollTop=0;surface.scrollLeft=0;$$('[data-app]').forEach(x=>x.classList.toggle('active',x===b));renderScene();guide(state.app==='pdf'||state.app==='image'?'试试拨动翻页。':'保持熟悉的鼠标操作。','侧键短按 → 翻页 → 按住侧键左右轻拨 → 松开。浏览器按屏翻，不离开当前网页。');return;}
  if(b.dataset.compare){previewAfter=b.dataset.compare==='after';renderScene();paintCompare();return;}
  if(b.hasAttribute('data-cancel')){engine.cancel('已取消');return;}
  if(b.dataset.native){$('#native-menu').hidden=true;toast(b.dataset.native==='copy'?'演示复制：'+hitAt(engine.point).label:'元素：'+(hitAt(engine.point).element||hitAt(engine.point).id));return;}
  if(e.detail===0&&b.dataset.key)tap(b.dataset.key);
  const actions={'try-circle':()=>armDrawing('region'),'try-arrow':()=>armDrawing('arrow'),'try-voice':simulatedVoice,'try-radial':()=>tap('S'),'clear-regions':()=>{regions=[];arrows=[];activeId=null;renderScene();renderShelf();},'motion-neutral':()=>tilt(0,0),'motion-left':()=>nudge(-1),'motion-right':()=>nudge(1),'send-request':sendRequest,'sample-request':()=>{$('#transcript').value='把这里的按钮改成蓝色，宽度跟上面的输入框对齐。';},apply:applyResult,undo:()=>{if(undoState===null)return;state.after=undoState;undoState=null;$('#undo').disabled=true;renderScene();toast('已撤销本次沙盒修改。');},disconnect:()=>{engine.connected?engine.disconnect():engine.reconnect();},rules:showRules,reset,demo};actions[b.id]?.();
});
$('#live-input').addEventListener('input',e=>{state.email=e.target.value;renderScene();});$('#live-input').addEventListener('blur',()=>{$('#live-input').hidden=true;renderScene();});
document.addEventListener('keydown',e=>{
  if(e.isComposing||e.keyCode===229)return;if(e.code==='Escape'){e.preventDefault();stopDemo();engine.cancel('Esc 退出');return;}
  const key={F1:'L',F2:'R',F3:'V',F4:'S'}[e.code];if(key){e.preventDefault();if(!e.repeat){stopDemo();engine.down(key);}return;}
  if(!$('#modal-backdrop').hidden){if(e.code==='Tab'){const els=[...$('#modal').querySelectorAll('button:not(:disabled),textarea,input,summary')],at=els.indexOf(document.activeElement);e.preventDefault();els[(at+(e.shiftKey?-1:1)+els.length)%els.length]?.focus();}return;}
  if(engine.mode==='radial'&&e.code.startsWith('Arrow')){e.preventDefault();selectRadial(radialIndex+(['ArrowLeft','ArrowUp'].includes(e.code)?-1:1));}
  else if(engine.mode==='radial'&&e.code==='Enter'){e.preventDefault();chooseRadial();}
  else if(engine.mode==='page'&&['ArrowLeft','ArrowRight'].includes(e.code)){e.preventDefault();nudge(e.code==='ArrowLeft'?-1:1);}
  else if(engine.mode==='compare'&&['ArrowLeft','ArrowRight'].includes(e.code)){e.preventDefault();nudge(e.code==='ArrowLeft'?-1:1);}
});
document.addEventListener('keyup',e=>{const key={F1:'L',F2:'R',F3:'V',F4:'S'}[e.code];if(key){e.preventDefault();engine.up(key);}});
$('#modal-backdrop').addEventListener('click',e=>{if(e.target===$('#modal-backdrop'))engine.cancel('已取消');});
function suspend(){stopDemo();engine.cancel('失焦 / 隐藏，停止在途操作');}
window.addEventListener('blur',suspend);window.addEventListener('pagehide',suspend);document.addEventListener('visibilitychange',()=>{if(document.hidden)suspend();});
ready=true;reset();
function frame(t){engine.tick(t,lastTime?(t-lastTime)/1000:0);lastTime=t;laserPoints=laserPoints.filter(p=>t-p.at<850);if((laserPoints.length||laserWasVisible)&&$('#laser-trail'))$('#laser-trail').innerHTML=laserPoints.length>1?`<path d="${laserPoints.map((p,i)=>`${i?'L':'M'}${p.x} ${p.y}`).join(' ')}" stroke="#e9bf70" stroke-width="4" fill="none" opacity=".85"/>`:'';laserWasVisible=laserPoints.length>0;requestAnimationFrame(frame);}requestAnimationFrame(frame);
