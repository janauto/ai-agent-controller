import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import * as THREE from '../../../../prototype/node_modules/three/build/three.module.js';
const dir=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(dir,'../../../..');
let src=fs.readFileSync(path.join(root,'prototype/src/reference-product.js'),'utf8');
src=src.slice(0,src.indexOf('function skinKeyGeometry')).replace(/^import .*;\n/gm,'');
const api=new Function('THREE',src+';return {surface,surfaceNormal,frontSample,shellGeometry,capGeometry};')(THREE);
const rings=[];for(let y=1;y<=103;y+=2){const ring=[];for(let a=0;a<=96;a++)ring.push(api.surface(y,a/96*Math.PI*2).toArray());rings.push(ring);}
const meshes=[api.shellGeometry(),api.capGeometry()].map(g=>({vertices:Array.from(g.attributes.position.array),indices:Array.from(g.index.array)}));
const anchors={};for(const [name,y]of[['voice',90],['draw',40]]){let p=api.frontSample(0,y);anchors[name]={point:p.point.toArray(),normal:p.normal.toArray()};}
fs.writeFileSync(path.join(dir,'id-shell.json'),JSON.stringify({units:'mm',source:'prototype/src/reference-product.js',rings,meshes,anchors}));
console.log(JSON.stringify({rings:rings.length,meshes:meshes.map(m=>m.indices.length/3),anchors}));
