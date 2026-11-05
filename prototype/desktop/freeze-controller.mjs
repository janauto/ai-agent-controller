// Deliberate refresh only: desktop builds use the last reviewed outer-shape
// snapshot while the separate hardware/internal-stack project keeps evolving.
import { build } from 'esbuild';
import { readFile, writeFile } from 'node:fs/promises';
const here=new URL('./',import.meta.url);
const result=await build({entryPoints:[new URL('controller.js',here).pathname],bundle:true,write:false,format:'esm',minify:true,target:['es2020'],legalComments:'inline'});
const license=await readFile(new URL('../node_modules/three/LICENSE',here),'utf8');
await writeFile(new URL('vendor/controller-id06.js',here),`/* ID-06 controller snapshot. Review the desktop model after refreshing.\nThree.js MIT license:\n${license}\n*/\n`+result.outputFiles[0].text);
console.log('Controller snapshot refreshed. Rebuild and visually review the Desktop prototype.');
