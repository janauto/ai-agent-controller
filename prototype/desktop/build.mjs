import { build } from 'esbuild';
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const bundle = await build({entryPoints:[path.join(here,'main.js')],bundle:true,write:false,minify:true,format:'iife',target:['es2020'],legalComments:'inline'});
const [template,css,license] = await Promise.all([
  readFile(path.join(here,'template.html'),'utf8'),
  readFile(path.join(here,'style.css'),'utf8'),
  readFile(path.join(here,'../node_modules/three/LICENSE'),'utf8'),
]);
const html = template.replace('/*__STYLE__*/',()=>css).replace('/*__SCRIPT__*/',()=>bundle.outputFiles[0].text.replaceAll('</script','<\\/script')).replace('</head>',()=>`<!-- Three.js MIT license\n${license}\n--></head>`);
const output = path.join(here,'../AI键盘-Desktop交互原型.html');
await writeFile(output,html);
console.log(`Built ${output} (${Math.round(Buffer.byteLength(html)/1024)} KB)`);
