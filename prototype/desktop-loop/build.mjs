import {build} from 'esbuild';
import {readFile,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const base=new URL('./',import.meta.url);
const bundle=await build({entryPoints:[fileURLToPath(new URL('main.js',base))],bundle:true,write:false,minify:true,format:'iife',target:['es2022'],legalComments:'inline'});
const [html,css,license]=await Promise.all([readFile(new URL('template.html',base),'utf8'),readFile(new URL('style.css',base),'utf8'),readFile(new URL('../node_modules/three/LICENSE',base),'utf8')]);
const output=html.replace('/*__STYLE__*/',()=>css).replace('/*__SCRIPT__*/',()=>bundle.outputFiles[0].text.replaceAll('</script','<\\/script')).replace('</head>',()=>`<!-- Three.js MIT license\n${license}\n--></head>`);
for(const name of ['AI键盘-硬软交互闭环原型.html']){
  const path=new URL('../'+name,base);await writeFile(path,output);console.log(`Built ${fileURLToPath(path)} (${Math.round(Buffer.byteLength(output)/1024)} KB)`);
}
