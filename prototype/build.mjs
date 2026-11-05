import { build } from 'esbuild';
import { readFile, writeFile } from 'node:fs/promises';
const bundle = await build({entryPoints:['src/main.js'],bundle:true,write:false,minify:true,format:'iife',target:['es2020'],legalComments:'inline'});
const [template, css, license, reference] = await Promise.all([readFile('src/template.html','utf8'),readFile('src/style.css','utf8'),readFile('node_modules/three/LICENSE','utf8'),readFile('../reference/selected-ID01-six-views.png')]);
const script = bundle.outputFiles[0].text.replaceAll('</script','<\\/script');
const html=template.replace('/*__STYLES__*/',()=>css).replace('/*__SCRIPT__*/',()=>script).replace('__REFERENCE_IMAGE__',()=>`data:image/png;base64,${reference.toString('base64')}`).replace('</head>',()=>`<!-- Three.js license:\n${license}\n-->\n</head>`);
await writeFile('AI键盘-握持交互原型.html',html);
console.log(`Built offline HTML: ${Math.round(Buffer.byteLength(html)/1024)} KB`);
