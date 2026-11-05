// 构建离线评审页：打包 three + 注入两个方案的网格（gzip+base64）与 ID 参考图。
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';
const dir = path.dirname(fileURLToPath(import.meta.url));
const NM = path.resolve(dir, '../../../../../prototype/node_modules');
const esbuild = (await import(path.join(NM, 'esbuild/lib/main.js'))).default;
const out = await esbuild.build({ entryPoints: [path.join(dir, 'r2_view.js')], bundle: true, write: false, format: 'iife', minify: true,
  alias: { three: path.join(NM, 'three/build/three.module.js') }, nodePaths: [NM],
  plugins: [{ name: 'three-ex', setup(b) { b.onResolve({ filter: /^three\/examples\// }, a => ({ path: path.join(NM, a.path) })); } }] });
const js = out.outputFiles[0].text.replaceAll('</script', '<\\/script');
const data = {};
const VARS = (process.env.VARIANTS || 'A,B').split(',');
for (const v of VARS) data[v] = JSON.parse(zlib.gunzipSync(await fs.readFile(path.join(dir, `../out_r2/mesh_${v}.json.gz`))).toString());
const packed = zlib.gzipSync(JSON.stringify(data), { level: 9 }).toString('base64');
const idimg = (await fs.readFile(path.join(dir, 'id_main.jpg'))).toString('base64');
const html = `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>智慧呆毛 外形评审</title>
<style>
:root{--bg:#e7e3e0;--ink:#2c2a28;--mute:#6f6a65;--line:#cfc8c1;--card:#f6f4f1;--acc:#3a3632}
*{box-sizing:border-box}body{margin:0;font:14px/1.55 -apple-system,system-ui,"PingFang SC",sans-serif;color:var(--ink);background:var(--bg)}
main{display:grid;grid-template-columns:minmax(0,1fr) 300px;height:100vh}
#stage{position:relative;overflow:hidden}#stage canvas{display:block}
aside{background:var(--card);border-left:1px solid var(--line);padding:18px 18px 24px;overflow:auto}
h1{font-size:17px;margin:0 0 2px;letter-spacing:.5px}small{color:var(--mute)}
h2{font-size:13px;margin:18px 0 8px;color:var(--mute);font-weight:600}
.row{display:flex;flex-wrap:wrap;gap:6px}
button{border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:6px;padding:6px 10px;cursor:pointer;font:inherit}
button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
#id{position:absolute;right:14px;top:14px;width:170px;border-radius:6px;box-shadow:0 2px 10px #0002;opacity:.96}
#idcap{position:absolute;right:14px;top:244px;width:170px;text-align:center;color:var(--mute);font-size:12px}
p{margin:6px 0;color:var(--mute);font-size:12.5px}#loading{position:absolute;left:20px;top:20px;color:var(--mute)}
@media(max-width:760px){main{grid-template-columns:1fr;grid-template-rows:62vh auto;height:auto}#stage{height:62vh}aside{border-left:0;border-top:1px solid var(--line)}#id{width:110px}#idcap{display:none}}
</style>
<main><div id="stage"><div id="loading">载入中…</div><img id="id" src="data:image/jpeg;base64,${idimg}" alt="V18 ID 主视"><div id="idcap">V18 ID 主视（参考）</div></div>
<aside><h1>智慧呆毛 · 外形评审</h1><small id="size"></small>
<h2>版本</h2><div class="row" id="vbtn"></div>
<p id="vnote"></p>
<h2>视角</h2><div class="row"><button data-view="hero">参考图同角（右前）</button><button data-view="back">右后</button><button data-view="left">左前</button><button data-view="front">正视</button><button data-view="right">右视</button><button data-view="top">俯视</button></div>
<h2>检查</h2><div class="row"><button id="zebra">斑马纹（光顺度）</button><button id="seams">零件缝</button></div>
<p>斑马纹连续、弯曲平缓表示曲面光顺；条纹断开或急折处即曲率突变。</p>
<h2>说明</h2><p>几何为 FreeCAD 实体外表面三角化，非概念图。截面参数由三次样条控制、顶底按圆弧收口。主板与内部结构待方案选定后加入。</p></aside></main>
<script>(async()=>{try{const b=Uint8Array.from(atob('${packed}'),c=>c.charCodeAt(0));window.__R2=await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();${js}}catch(e){document.getElementById('loading').textContent='载入失败：'+e.message;window.__err=e.message;throw e}})();</script></html>`;
const target = path.join(dir, '../out_r2/MD-R2_外形评审.html');
await fs.writeFile(target, html);
console.log('wrote', target, Buffer.byteLength(html));
