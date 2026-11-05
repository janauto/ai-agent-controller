import * as THREE from 'three';
import { createReferenceProduct } from '../src/reference-product.js';
export function mountController(host) {
  try {
    const renderer=new THREE.WebGLRenderer({antialias:true,alpha:true});
    renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    renderer.setClearColor(0x000000,0);
    renderer.toneMapping=THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.4;
    host.append(renderer.domElement);
    const scene=new THREE.Scene();
    const camera=new THREE.PerspectiveCamera(32,1,1,1000);
    camera.position.set(170,160,230);camera.lookAt(0,59,0);
    scene.add(new THREE.HemisphereLight(0xffffff,0x666b62,2.8));
    const key=new THREE.DirectionalLight(0xfff7e5,4);key.position.set(-120,240,160);scene.add(key);
    const fill=new THREE.DirectionalLight(0xffffff,2);fill.position.set(150,100,-90);scene.add(fill);
    const product=createReferenceProduct('lower');scene.add(product.group);
    const render=()=>renderer.render(scene,camera);
    new ResizeObserver(()=>{const r=host.getBoundingClientRect();renderer.setSize(r.width,r.height);camera.aspect=r.width/r.height;camera.updateProjectionMatrix();render();}).observe(host);
    return {press(id,on){product.setPressed(id,on?1:0);render();}};
  }catch(error){
    host.textContent='ID—06 · C 背键布局';
    return {press(){}};
  }
}
