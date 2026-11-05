import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const directory = path.dirname(fileURLToPath(import.meta.url));
const manifest = JSON.parse(await fs.readFile(path.join(directory, 'manifest.json'), 'utf8'));
const variants = manifest.variants;
if (!Array.isArray(variants) || variants.length !== 30) throw new Error('Expected 30 variants.');
const families = [...new Set(variants.map(item => item.family))];
if (families.length !== 6) throw new Error('Expected six families.');
for (const [index, item] of variants.entries()) {
  const expected = String(index + 1).padStart(2, '0');
  if (item.id !== expected || item.image !== 'ID' + expected + '.png') throw new Error('Unexpected ID or image: ' + item.id);
  for (const field of ['name', 'family', 'ergonomics', 'manufacturing']) {
    if (typeof item[field] !== 'string' || !item[field]) throw new Error('Missing ' + field + ' for ' + item.id);
  }
}
const escape = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
const bookmark = '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6.5 4.5h11v15L12 16l-5.5 3.5z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>';
const arrow = '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const filters = families.map((family, index) => '<button class="filter" type="button" data-family="' + escape(family) + '" aria-pressed="false"><span class="family-index">' + String(index + 1).padStart(2, '0') + '</span>' + escape(family) + '<span class="filter-count">' + variants.filter(item => item.family === family).length + '</span></button>').join('');
const cards = variants.map((item, index) => `
  <article class="concept" data-id="${item.id}" data-family="${escape(item.family)}" style="--order:${index % 6}">
    <div class="card-topline"><span class="item-id">ID ${item.id}</span><span class="item-family">${escape(item.family)}</span><button class="save-button" type="button" data-save="${item.id}" aria-pressed="false" aria-label="收藏 ID ${item.id} ${escape(item.name)}">${bookmark}</button></div>
    <button class="image-stage pending" type="button" data-open="${item.id}" aria-label="放大查看 ID ${item.id} ${escape(item.name)}">
      <span class="placeholder"><span class="placeholder-id">${item.id}</span><span class="placeholder-line"></span><span class="placeholder-copy">图像载入中<span>请保留同目录中的原始图片</span></span></span>
      <img class="concept-image" data-image-id="${item.id}" data-image-file="${escape(item.image)}" alt="ID ${item.id} ${escape(item.name)}工业设计概念图" loading="lazy" decoding="async" width="1536" height="1024">
      <span class="view-image">查看方案 ${arrow}</span>
    </button>
    <div class="card-body"><h2><button type="button" data-open="${item.id}">${escape(item.name)}</button></h2><dl><div><dt>握持 / 停放</dt><dd>${escape(item.ergonomics)}</dd></div><div><dt>制造注意</dt><dd>${escape(item.manufacturing)}</dd></div></dl></div>
  </article>`).join('');
const data = JSON.stringify({ created: manifest.created, families, variants: variants.map(({ id, name, family, ergonomics, manufacturing, image }) => ({ id, name, family, ergonomics, manufacturing, image })) }).replace(/</g, '\\u003c').replace(/>/g, '\\u003e').replace(/&/g, '\\u0026').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');

const html = String.raw`<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>30 种形态 · AI 控制器 ID 评审图册</title>
<style>
:root{--paper:#f4f2ed;--card:#fffefa;--ink:#252925;--muted:#777b73;--line:#d9dcd3;--accent:#786233;--accent-soft:#ebe5d7;--sans:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;--serif:"Iowan Old Style","Baskerville","Songti SC","STSong",serif;--mono:"SFMono-Regular","Menlo","Consolas",monospace}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:130px}body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;font-size:14px;line-height:1.6}button,a{-webkit-tap-highlight-color:transparent}button{font:inherit;cursor:pointer;color:inherit}button:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:4px}button{touch-action:manipulation}button:disabled{cursor:default}button svg{width:21px;height:21px;flex:none}a{color:inherit}button[hidden],[hidden]{display:none!important}.frame{width:min(1600px,calc(100% - 80px));margin:0 auto}.masthead{display:flex;justify-content:space-between;align-items:center;gap:20px;padding:26px 0 17px;border-bottom:1px solid var(--ink);font:11px var(--mono);letter-spacing:.14em}.edition{color:var(--muted)}.identity{display:flex;align-items:center;gap:10px}.identity-mark{display:inline-block;width:11px;height:16px;border:1.5px solid var(--ink);transform:skewY(-15deg);background:linear-gradient(transparent 5px,var(--ink) 5px,var(--ink) 6px,transparent 6px)}.introduction{display:flex;justify-content:space-between;align-items:flex-end;gap:48px;padding:32px 0 30px}.eyebrow{display:block;font:11px var(--mono);letter-spacing:.1em;color:var(--accent);margin-bottom:10px}.introduction h1{font-family:var(--serif);font-size:clamp(29px,3vw,43px);font-weight:500;line-height:1.24;letter-spacing:.015em;margin:0}.introduction p{color:#60665d;margin:13px 0 0;font-size:13px;max-width:720px}.sheet-count{display:flex;align-items:baseline;gap:12px;padding-bottom:4px;white-space:nowrap}.sheet-count strong{font:64px/.85 var(--serif);letter-spacing:-.06em;font-weight:400}.sheet-count span{font-size:11px;line-height:1.6;color:var(--muted)}.brief-line{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:18px;border-top:1px solid var(--line);padding:15px 0 19px;color:#62675f;font-size:12px}.brief-label{font-size:10px;font-weight:600;letter-spacing:.1em;color:var(--accent)}.brief-line p{margin:0}.concept-tag{border:1px solid #b8bbae;padding:2px 7px;color:#686d62;font:9px var(--mono);letter-spacing:.08em;white-space:nowrap}.toolbar-wrap{position:sticky;top:0;z-index:5;background:var(--paper);border-top:1px solid var(--line);border-bottom:1px solid var(--line);box-shadow:0 3px 0 #f4f2edaa}.toolbar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;padding:11px 0}.filters{display:flex;flex-wrap:wrap;gap:3px;align-items:center}.filter{display:flex;align-items:center;justify-content:center;gap:7px;min-height:42px;padding:9px 11px;background:transparent;border:1px solid transparent;border-radius:3px;font-size:12px;white-space:nowrap;transition:background .18s,border-color .18s}.filter:hover{background:#eaece5}.filter[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:#fffefa}.family-index{font:9px var(--mono);opacity:.58}.filter-count{font:10px var(--mono);opacity:.58}.saved-filter{display:flex;align-items:center;justify-content:center;gap:8px;border:1px solid #bfc3b7;background:transparent;min-height:42px;padding:8px 12px;border-radius:3px;font-size:12px;white-space:nowrap}.saved-filter svg{width:17px;height:17px}.saved-filter[aria-pressed="true"]{background:var(--accent-soft);border-color:var(--accent);color:#695526}.saved-filter[aria-pressed="true"] svg path{fill:currentColor}.saved-count{font:11px var(--mono)}.results-header{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:23px 0 16px;font-size:12px}.results-title{display:flex;gap:12px;align-items:baseline}.results-title strong{font-size:14px;font-weight:500}.results-count{font:11px var(--mono);color:var(--muted)}.load-state{display:flex;gap:12px;align-items:center;color:var(--muted);font-size:11px}.refresh{background:transparent;border:0;text-decoration:underline;text-underline-offset:4px;padding:8px 0;min-height:35px;font-size:11px;color:#62695d}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:26px 24px;padding-bottom:38px}.concept{background:var(--card);border:1px solid var(--line);border-radius:2px;overflow:hidden;transition:border-color .2s,box-shadow .2s;animation:rise-in .5s both;animation-delay:calc(var(--order)*35ms)}.concept:hover{border-color:#aeb4a5;box-shadow:0 5px 14px #28302206}.concept.is-saved{border-color:#b9a374}.card-topline{display:flex;align-items:center;gap:12px;padding:8px 10px 8px 18px;min-height:52px}.item-id{font:11px var(--mono);letter-spacing:.04em}.item-family{font-size:10px;color:var(--muted);margin-left:auto}.save-button{display:flex;align-items:center;justify-content:center;flex:none;background:transparent;border:0;border-radius:2px;width:36px;height:36px;color:#91978a;transition:color .2s,background .2s}.save-button:hover{color:var(--accent);background:var(--accent-soft)}.save-button[aria-pressed="true"]{color:var(--accent);background:#f0ebdf}.save-button[aria-pressed="true"] svg path{fill:currentColor;stroke:currentColor}.image-stage{position:relative;display:block;width:100%;aspect-ratio:3/2;padding:0;border:0;border-top:1px solid #e6e8df;border-bottom:1px solid #e6e8df;overflow:hidden;background:#eeeee8;isolation:isolate;text-align:left}.concept-image{display:block;width:100%;height:100%;object-fit:contain;opacity:1;position:absolute;inset:0;background:#eeeee8;transition:opacity .3s,transform .45s}.pending .concept-image{opacity:0}.image-stage:not(.pending):hover .concept-image{transform:scale(1.025)}.placeholder{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;flex-direction:column;color:#8a9082;background:linear-gradient(135deg,#eeeee8,#f4f4ee)}.placeholder-id{font:clamp(57px,5vw,85px)/1 var(--serif);letter-spacing:-.06em;color:#c8cdc0}.placeholder-line{display:block;width:40px;height:1px;background:#c3cabc;margin:15px 0 10px}.placeholder-copy{text-align:center;font-size:11px;letter-spacing:.08em}.placeholder-copy span{display:block;font-size:9px;letter-spacing:.01em;margin-top:5px;color:#9da392}.view-image{position:absolute;right:13px;bottom:13px;display:flex;align-items:center;gap:12px;background:#fffdf2f2;color:#49513f;padding:6px 9px;font-size:10px;opacity:0;transform:translateY(4px);transition:opacity .2s,transform .2s}.view-image svg{width:18px;height:18px}.image-stage:hover .view-image,.image-stage:focus-visible .view-image{opacity:1;transform:translateY(0)}.card-body{padding:18px 18px 21px}.card-body h2{font-size:18px;font-weight:500;line-height:1.3;margin:0 0 16px}.card-body h2 button{background:transparent;border:0;padding:0;text-align:left}.card-body h2 button:hover{color:var(--accent)}dl{margin:0}dl>div{display:grid;grid-template-columns:66px 1fr;gap:9px}dl>div+div{margin-top:9px}dt{font-size:10px;color:#8b9085;padding-top:2px}dd{font-size:12px;line-height:1.65;margin:0;color:#636a5d}.empty{border:1px dashed #c8cfbd;min-height:245px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:30px;margin-bottom:38px}.empty strong{font-size:19px;font-weight:400}.empty p{color:var(--muted);font-size:12px;margin-bottom:18px}.text-button{background:transparent;border:1px solid var(--line);padding:8px 16px;border-radius:2px;min-height:40px;font-size:12px}.text-button:hover{border-color:var(--accent);color:var(--accent)}.footnote{padding:23px 0 24px;border-top:1px solid var(--ink);display:grid;grid-template-columns:1fr 1fr;gap:40px;font-size:11px;color:#79806f}.footnote strong{display:block;font-size:11px;color:#4d5645;font-weight:500;margin-bottom:5px}.footnote p{margin:0;max-width:610px}.footer{display:flex;justify-content:space-between;gap:20px;font:9px var(--mono);color:#909787;letter-spacing:.09em;padding:0 0 32px}.no-script{padding:15px;border:1px solid var(--accent);margin:20px 0;color:var(--accent)}dialog{border:1px solid #737d6470;padding:0;background:var(--card);color:var(--ink);width:min(1440px,calc(100vw - 56px));max-width:none;max-height:calc(100dvh - 56px);margin:auto;border-radius:3px;overflow:auto;box-shadow:0 22px 80px #10160f3b}dialog::backdrop{background:#172016b8;backdrop-filter:blur(5px)}.modal-shell{display:flex;flex-direction:column;max-height:calc(100dvh - 58px)}.modal-top{display:flex;justify-content:space-between;align-items:center;gap:20px;padding:15px 20px;border-bottom:1px solid var(--line);flex:none}.modal-ident{display:flex;align-items:center;gap:13px}.modal-id{font:13px var(--mono);letter-spacing:.04em}.modal-family{font-size:11px;color:var(--muted)}.modal-controls{display:flex;align-items:center;gap:6px}.icon-button{width:40px;height:40px;display:flex;align-items:center;justify-content:center;background:transparent;border:1px solid transparent;border-radius:2px}.icon-button:hover{border-color:var(--line);background:var(--paper)}.icon-button[aria-disabled="true"],.icon-button:disabled{opacity:.3}.icon-button svg{width:20px;height:20px}.previous svg{transform:rotate(180deg)}.modal-position{font:10px var(--mono);color:var(--muted);min-width:48px;text-align:center}.close-button{margin-left:12px;border-left:1px solid var(--line);border-radius:0}.modal-content{display:grid;grid-template-columns:minmax(0,1fr) 292px;min-height:0;overflow:auto}.modal-image-wrap{position:relative;background:#eeeFE8;display:flex;align-items:center;justify-content:center;min-height:300px;overflow:hidden}.modal-image-wrap .placeholder-id{font-size:100px}.modal-image{display:block;position:relative;z-index:1;width:100%;height:100%;max-height:calc(100dvh - 194px);min-height:280px;object-fit:contain;opacity:1;transition:opacity .2s}.modal-image-wrap.pending .modal-image{opacity:0}.modal-info{border-left:1px solid var(--line);padding:31px 25px;display:flex;flex-direction:column;align-items:stretch}.modal-info .eyebrow{font-size:10px;margin-bottom:12px}.modal-info h2{font-family:var(--serif);font-size:28px;line-height:1.4;font-weight:500;margin:0 0 30px}.modal-info dl>div{display:block;margin:0 0 23px}.modal-info dt{font-size:10px;letter-spacing:.06em;margin-bottom:7px}.modal-info dd{font-size:13px;line-height:1.85}.modal-save{display:flex;align-items:center;justify-content:center;gap:9px;border:1px solid var(--line);background:transparent;min-height:44px;font-size:12px;margin-top:auto}.modal-save:hover{border-color:var(--accent)}.modal-save[aria-pressed="true"]{border-color:#b39d6c;color:var(--accent);background:var(--accent-soft)}.modal-save[aria-pressed="true"] svg path{fill:currentColor}.modal-note{font-size:10px;color:#878f7d;margin:13px 0 0}.modal-bottom{display:flex;align-items:center;justify-content:space-between;gap:20px;border-top:1px solid var(--line);padding:14px 20px;font-size:10px;color:var(--muted);flex:none}.modal-bottom a{font-size:11px;text-decoration:none;color:#59624e}.modal-bottom a:hover{text-decoration:underline}.key-hint{font-family:var(--mono);font-size:10px;color:#8a937f}.toast{position:fixed;z-index:20;left:50%;bottom:28px;transform:translateX(-50%);background:#293324;color:#f5f4e9;padding:11px 20px;border-radius:3px;font-size:12px;box-shadow:0 4px 18px #11190e22;max-width:calc(100vw - 40px);text-align:center;pointer-events:none}.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap}body.modal-open{overflow:hidden}@keyframes rise-in{from{opacity:0;transform:translateY(9px)}to{opacity:1;transform:translateY(0)}}
@media(min-width:1780px){.frame{width:min(1800px,calc(100% - 96px))}.grid{grid-template-columns:repeat(4,minmax(0,1fr))}.card-body h2{font-size:18px}}
@media(max-width:1150px){.frame{width:calc(100% - 48px)}.toolbar{justify-content:flex-start;gap:7px}.filter{padding:8px 8px}.saved-filter{margin-left:auto}.grid{gap:20px 17px}.card-body{padding:16px 15px 18px}dl>div{display:block}dt{padding:0;margin-bottom:3px}.card-body h2{font-size:17px;margin-bottom:12px}.modal-content{grid-template-columns:minmax(0,1fr) 250px}.modal-info{padding:25px 20px}.modal-info h2{font-size:25px}}
@media(max-width:850px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.introduction{gap:24px}.brief-line{grid-template-columns:auto 1fr}.concept-tag{display:none}.filters{min-width:0;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:thin;padding-bottom:2px}.toolbar{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px}.saved-filter{margin-left:0;min-height:39px;background:var(--paper);font-size:11px;padding:5px 9px}.results-header{padding-top:21px;min-height:71px}.load-state{display:none}.modal-content{grid-template-columns:1fr}.modal-image{max-height:55dvh;min-height:200px}.modal-image-wrap{min-height:200px}.modal-info{border-left:0;border-top:1px solid var(--line);padding:22px;display:grid;grid-template-columns:1fr auto;gap:0 20px}.modal-info .eyebrow{grid-column:1 / -1}.modal-info h2{margin:0 0 20px;font-size:25px}.modal-info dl{grid-column:1 / -1;display:grid;grid-template-columns:1fr 1fr;gap:22px}.modal-info dl>div{margin-bottom:12px}.modal-save{grid-column:2;grid-row:2;margin:0;align-self:start;padding:0 13px;white-space:nowrap}.modal-note{grid-column:1 / -1}.modal-bottom{padding:12px 18px}.key-hint{display:none}}
@media(max-width:560px){.frame{width:calc(100% - 32px)}.masthead{padding-top:20px;font-size:9px;letter-spacing:.08em}.edition{font-size:8px}.introduction{padding:25px 0 23px;align-items:center}.introduction h1{font-size:28px;max-width:230px}.introduction p{font-size:11px;line-height:1.8;max-width:245px;margin-top:10px}.sheet-count{flex-direction:column;gap:9px;align-items:center}.sheet-count strong{font-size:47px}.sheet-count span{font-size:9px}.eyebrow{font-size:9px}.brief-line{gap:10px;align-items:start;padding:12px 0 16px;font-size:10px}.brief-label{font-size:9px;padding-top:3px;white-space:nowrap}.toolbar{padding:7px 0}.filter{font-size:11px;min-height:39px}.grid{grid-template-columns:1fr;gap:21px}.card-topline{padding-left:17px}.card-body{padding:18px}.card-body h2{font-size:19px;margin-bottom:16px}dl>div{display:grid;grid-template-columns:67px 1fr;gap:8px}dt{margin:0}.item-family{font-size:11px}.view-image{opacity:1;transform:none}.footnote{grid-template-columns:1fr;gap:18px;font-size:10px;padding:20px 0}.footer{font-size:8px;padding-bottom:23px}.results-title{gap:8px}.results-title strong{font-size:12px}.results-count{font-size:10px}dialog{width:calc(100vw - 16px);max-height:calc(100dvh - 16px)}.modal-shell{max-height:calc(100dvh - 18px)}.modal-top{padding:8px 10px;gap:8px}.modal-ident{gap:8px}.modal-family{font-size:9px}.modal-id{font-size:11px}.modal-controls{gap:1px}.icon-button{width:34px;height:39px}.modal-position{min-width:34px;font-size:9px}.close-button{margin-left:2px}.modal-info{padding:20px 17px;gap:0 12px}.modal-info h2{font-size:22px}.modal-info dl{gap:15px}.modal-info dd{font-size:12px;line-height:1.7}.modal-save{font-size:10px;min-height:37px;padding:0 9px}.modal-save svg{width:17px}.modal-bottom{font-size:9px;padding:11px 14px;gap:12px}.modal-bottom a{font-size:10px}.modal-note{font-size:9px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*::before,*::after{animation:none!important;transition:none!important}}
@media print{body{background:white}.toolbar-wrap,.save-button,.view-image,.load-state,.toast,dialog,.saved-filter{display:none!important}.frame{width:100%}.grid{grid-template-columns:repeat(3,1fr);gap:14px}.concept{break-inside:avoid;animation:none}.introduction{padding:20px 0}.footnote{break-inside:avoid}}
</style>
</head>
<body>
<header class="frame">
  <div class="masthead"><div class="identity"><span class="identity-mark" aria-hidden="true"></span><span>AI CONTROLLER / ID STUDIES</span></div><span class="edition">REVIEW EDITION · 2026.09.08</span></div>
  <div class="introduction"><div><span class="eyebrow">形态研究 · 01—30</span><h1>握在手中，放在桌上。</h1><p>沿着斜立座的方向，比较长期手持的接触面、放下后的姿态，以及可继续深化的结构。</p></div><div class="sheet-count" aria-label="30 个概念，6 个方向"><strong>30</strong><span>个概念<br>6 个方向</span></div></div>
  <div class="brief-line"><span class="brief-label">固定交互</span><p>斜顶近 L、远 R；语音键贴壳，绘图键位于其下方的同一指腹面。掌带在掌侧。</p><span class="concept-tag">CONCEPT / NOT VALIDATED</span></div>
</header>
<div class="toolbar-wrap"><div class="frame toolbar"><nav class="filters" aria-label="按方案族筛选"><button class="filter" type="button" data-family="all" aria-pressed="true">全部方向 <span class="filter-count">30</span></button>__FILTERS__</nav><button class="saved-filter" id="saved-filter" type="button" aria-pressed="false">__BOOKMARK__<span>仅看收藏</span><span class="saved-count" id="saved-count">0</span></button></div></div>
<main class="frame" id="main">
  <noscript><p class="no-script">启用 JavaScript 后可加载图片、筛选、放大与收藏。下方保留完整方案说明。</p></noscript>
  <div class="results-header"><div class="results-title"><strong id="results-title">全部方向</strong><span class="results-count" id="results-count">30 / 30</span></div><div class="load-state"><span id="load-count">已载入 0 / 30 张</span><button class="refresh" id="refresh-images" type="button" title="重新载入未显示的图片">重试载入</button></div></div>
  <div class="grid" id="grid">__CARDS__</div>
  <div class="empty" id="empty" hidden><strong id="empty-title">这里还没有收藏</strong><p id="empty-copy">点击方案右上角的书签，将值得继续讨论的方向留下。</p><button type="button" class="text-button" id="reset-filters">查看全部方案</button></div>
  <aside class="footnote" aria-label="评审说明"><div><strong>先选方向，再做工程验证。</strong><p>这些生成图用于比较外观、握持意图与桌面姿态。图中的比例、手型、按键位置和分件细节可能偏离设计约束，需逐项核对；图像不等于已验证的产品。</p></div><div><strong>下一轮需要验证什么？</strong><p>白模握持与长按疲劳、四键可达性、结构堆叠与装配、壁厚与脱模、材料耐磨及停放稳定性。此处不代表已完成 CAD、选型装壳或制造确认。</p></div></aside>
  <footer class="footer"><span>INDUSTRIAL DESIGN / REVIEW ARCHIVE</span><span>本地收藏 · 无需登录</span></footer>
</main>
<dialog id="viewer" aria-labelledby="modal-title">
  <div class="modal-shell"><div class="modal-top"><div class="modal-ident"><span class="modal-id" id="modal-id"></span><span class="modal-family" id="modal-family"></span></div><div class="modal-controls"><button class="icon-button previous" id="previous" type="button" aria-label="上一个方案">__ARROW__</button><span class="modal-position" id="modal-position"></span><button class="icon-button" id="next" type="button" aria-label="下一个方案">__ARROW__</button><button class="icon-button close-button" id="close-viewer" type="button" aria-label="关闭放大图"><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg></button></div></div>
  <div class="modal-content"><div class="modal-image-wrap pending" id="modal-image-wrap"><div class="placeholder"><span class="placeholder-id" id="modal-placeholder-id"></span><span class="placeholder-line"></span><span class="placeholder-copy">图像载入中<span>可以先阅读方案，再继续浏览</span></span></div><img class="modal-image" id="modal-image" alt=""></div><section class="modal-info"><span class="eyebrow">形态概念 / CONCEPT</span><h2 id="modal-title"></h2><dl><div><dt>握持 / 停放意图</dt><dd id="modal-ergonomics"></dd></div><div><dt>制造注意</dt><dd id="modal-manufacturing"></dd></div></dl><button class="modal-save" id="modal-save" type="button" aria-pressed="false">__BOOKMARK__<span id="modal-save-label">加入候选收藏</span></button><p class="modal-note">生成图仅作概念评审。人体工学、结构与制造尚未验证。</p></section></div>
  <div class="modal-bottom"><span>按当前筛选顺序浏览 <span class="key-hint">· ← → 切换 / ESC 关闭</span></span><a id="open-original" href="#" target="_blank" rel="noopener">打开原始图片 ↗</a></div></div>
</dialog>
<div class="toast" id="toast" role="status" hidden></div><p class="sr-only" id="announcer" aria-live="polite"></p>
<script type="application/json" id="gallery-data">__DATA__</script>
<script>
(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('gallery-data').textContent);
  const items = data.variants;
  const byId = new Map(items.map(item => [item.id, item]));
  const cards = Array.from(document.querySelectorAll('.concept'));
  const images = Array.from(document.querySelectorAll('.concept-image'));
  const $ = id => document.getElementById(id);
  const dialog = $('viewer');
  const loaded = new Set();
  const key = 'ai-controller-id30-2026-09-08:shortlist';
  let family = 'all';
  let savedOnly = false;
  let saved = new Set();
  let storageAvailable = true;
  let storageNotified = false;
  let collection = [];
  let currentId = null;
  let toastTimer;
  let requestVersion = 0;
  let lastFocus = null;
  try {
    const initial = JSON.parse(localStorage.getItem(key) || '[]');
    if (Array.isArray(initial)) saved = new Set(initial.filter(id => byId.has(id)));
  } catch { storageAvailable = false; }

  function toast(message) {
    clearTimeout(toastTimer);
    $('toast').textContent = message;
    $('toast').hidden = false;
    toastTimer = setTimeout(() => { $('toast').hidden = true; }, 3600);
    $('announcer').textContent = message;
  }
  function persist() {
    if (storageAvailable) {
      try { localStorage.setItem(key, JSON.stringify(Array.from(saved))); }
      catch { storageAvailable = false; }
    }
    if (!storageAvailable && !storageNotified) {
      storageNotified = true;
      toast('当前浏览器限制本地存储，收藏仅在本次打开期间保留。');
      return false;
    }
    return storageAvailable;
  }
  function visibleItems() {
    return items.filter(item => (family === 'all' || item.family === family) && (!savedOnly || saved.has(item.id)));
  }
  function syncSavedControls() {
    document.querySelectorAll('[data-save]').forEach(button => {
      const id = button.dataset.save;
      const isSaved = saved.has(id);
      button.setAttribute('aria-pressed', String(isSaved));
      button.setAttribute('aria-label', (isSaved ? '取消收藏 ' : '收藏 ') + 'ID ' + id + ' ' + byId.get(id).name);
      button.closest('.concept').classList.toggle('is-saved', isSaved);
    });
    $('saved-count').textContent = saved.size;
    if (currentId) {
      const isSaved = saved.has(currentId);
      $('modal-save').setAttribute('aria-pressed', String(isSaved));
      $('modal-save-label').textContent = isSaved ? '已加入候选 · 取消' : '加入候选收藏';
    }
  }
  function applyFilters(announce) {
    const visible = visibleItems();
    const ids = new Set(visible.map(item => item.id));
    cards.forEach(card => { card.hidden = !ids.has(card.dataset.id); });
    document.querySelectorAll('[data-family].filter').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.family === family)));
    $('saved-filter').setAttribute('aria-pressed', String(savedOnly));
    const label = (family === 'all' ? '全部方向' : family) + (savedOnly ? ' · 收藏' : '');
    $('results-title').textContent = label;
    $('results-count').textContent = visible.length + ' / ' + items.length;
    $('grid').hidden = visible.length === 0;
    $('empty').hidden = visible.length !== 0;
    $('empty-title').textContent = savedOnly && saved.size ? '这个方向还没有收藏' : '这里还没有收藏';
    $('empty-copy').textContent = savedOnly && saved.size ? '切换其他方向，或查看全部方案继续比较。' : '点击方案右上角的书签，将值得继续讨论的方向留下。';
    if (announce) $('announcer').textContent = label + '，' + visible.length + ' 个方案。';
  }
  function toggleSaved(id) {
    if (!byId.has(id)) return;
    if (saved.has(id)) saved.delete(id); else saved.add(id);
    const alreadyWarned = storageNotified;
    const persisted = persist();
    syncSavedControls();
    applyFilters(false);
    if (persisted || alreadyWarned) toast((saved.has(id) ? '已收藏 ' : '已移出收藏 ') + 'ID ' + id + ' · ' + byId.get(id).name);
  }
  function imageSource(item, retry) {
    return item.image + (retry ? '?review=' + Date.now() : '');
  }
  function updateLoadCount() { $('load-count').textContent = '已载入 ' + loaded.size + ' / ' + items.length + ' 张'; }
  function loadThumbnail(img, retry) {
    if (img.dataset.state === 'ready' || img.dataset.state === 'loading') return;
    const item = byId.get(img.dataset.imageId);
    img.dataset.state = 'loading';
    img.onload = () => {
      img.dataset.state = 'ready';
      img.closest('.image-stage').classList.remove('pending');
      loaded.add(item.id);
      updateLoadCount();
      if (dialog.open && currentId === item.id && $('modal-image-wrap').classList.contains('pending')) loadModalImage(item, true);
    };
    img.onerror = () => { img.dataset.state = 'pending'; };
    img.src = imageSource(item, retry);
  }
  function refreshImages(manual) {
    images.forEach(img => { if (img.dataset.state === 'pending') loadThumbnail(img, true); });
    if (dialog.open && currentId && $('modal-image-wrap').classList.contains('pending')) loadModalImage(byId.get(currentId), true);
    if (manual) toast('正在重新载入未显示的图片。');
  }
  function loadModalImage(item, retry) {
    const version = ++requestVersion;
    const img = $('modal-image');
    img.alt = 'ID ' + item.id + ' ' + item.name + '工业设计概念图';
    img.onload = () => {
      if (version !== requestVersion || currentId !== item.id) return;
      $('modal-image-wrap').classList.remove('pending');
      $('open-original').hidden = false;
    };
    img.onerror = () => {
      if (version !== requestVersion || currentId !== item.id) return;
      $('modal-image-wrap').classList.add('pending');
      $('open-original').hidden = true;
    };
    img.src = imageSource(item, retry);
  }
  function showCurrent() {
    const item = byId.get(currentId);
    if (!item) return;
    $('modal-id').textContent = 'ID ' + item.id;
    $('modal-family').textContent = item.family;
    $('modal-title').textContent = item.name;
    $('modal-ergonomics').textContent = item.ergonomics;
    $('modal-manufacturing').textContent = item.manufacturing;
    $('modal-placeholder-id').textContent = item.id;
    $('modal-position').textContent = String(collection.indexOf(item.id) + 1).padStart(2, '0') + ' / ' + String(collection.length).padStart(2, '0');
    $('previous').disabled = collection.length < 2;
    $('next').disabled = collection.length < 2;
    $('open-original').href = item.image;
    $('open-original').hidden = true;
    $('modal-image-wrap').classList.add('pending');
    syncSavedControls();
    loadModalImage(item, false);
  }
  function openViewer(id) {
    if (!byId.has(id)) return;
    collection = visibleItems().map(item => item.id);
    if (!collection.includes(id)) collection = [id];
    currentId = id;
    lastFocus = document.activeElement;
    showCurrent();
    dialog.showModal();
    document.body.classList.add('modal-open');
    $('close-viewer').focus();
  }
  function step(direction) {
    if (!dialog.open || collection.length < 2) return;
    const index = collection.indexOf(currentId);
    currentId = collection[(index + direction + collection.length) % collection.length];
    showCurrent();
  }
  document.querySelectorAll('.filter[data-family]').forEach(button => button.addEventListener('click', () => {
    family = button.dataset.family;
    applyFilters(true);
  }));
  $('saved-filter').addEventListener('click', () => { savedOnly = !savedOnly; applyFilters(true); });
  $('reset-filters').addEventListener('click', () => { savedOnly = false; family = 'all'; applyFilters(true); document.querySelector('.filter').focus(); });
  $('grid').addEventListener('click', event => {
    const save = event.target.closest('[data-save]');
    if (save) { toggleSaved(save.dataset.save); return; }
    const open = event.target.closest('[data-open]');
    if (open) openViewer(open.dataset.open);
  });
  $('modal-save').addEventListener('click', () => { if (currentId) toggleSaved(currentId); });
  $('previous').addEventListener('click', () => step(-1));
  $('next').addEventListener('click', () => step(1));
  $('close-viewer').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener('close', () => {
    currentId = null;
    requestVersion++;
    document.body.classList.remove('modal-open');
    if (lastFocus && lastFocus.isConnected && !lastFocus.closest('[hidden]')) lastFocus.focus();
    else $('saved-filter').focus();
  });
  dialog.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft') { event.preventDefault(); step(-1); }
    if (event.key === 'ArrowRight') { event.preventDefault(); step(1); }
  });
  $('refresh-images').addEventListener('click', () => refreshImages(true));
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refreshImages(false); });
  window.addEventListener('storage', event => {
    if (event.key !== key) return;
    try { const value = JSON.parse(event.newValue || '[]'); if (Array.isArray(value)) { saved = new Set(value.filter(id => byId.has(id))); syncSavedControls(); applyFilters(false); } } catch {}
  });
  syncSavedControls();
  applyFilters(false);
  images.forEach(img => loadThumbnail(img, false));
  setInterval(() => { if (!document.hidden) refreshImages(false); }, 12000);
})();
</script>
</body>
</html>`
  .replace('__FILTERS__', filters)
  .replace('__CARDS__', cards)
  .replace('__DATA__', data)
  .replaceAll('__BOOKMARK__', bookmark)
  .replaceAll('__ARROW__', arrow);

const inlineScript = html.match(/<script>\s*([\s\S]*?)<\/script>/)?.[1];
if (!inlineScript) throw new Error('Missing inline script.');
new vm.Script(inlineScript, { filename: 'gallery-inline.js' });
if ((html.match(/class="concept"/g) || []).length !== 30) throw new Error('Card count mismatch.');
if (/__FILTERS__|__CARDS__|__DATA__|__BOOKMARK__|__ARROW__/.test(html)) throw new Error('Unresolved placeholder.');
const embedded = JSON.parse(html.match(/<script type="application\/json" id="gallery-data">([\s\S]*?)<\/script>/)?.[1] || 'null');
if (JSON.stringify(embedded.variants.map(item => item.id)) !== JSON.stringify(variants.map(item => item.id))) throw new Error('Embedded manifest mismatch.');
await fs.writeFile(path.join(directory, 'index.html'), html, 'utf8');
console.log('Built offline gallery: 30 concepts, 6 families. Inline JavaScript and embedded data checks passed.');
console.log(path.join(directory, 'index.html'));
