import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { direction, bounds, intersects } from './interaction.js';

test('small hand jitter stays inside the dead zone',()=>{
  for(const p of [[0,0],[53,0],[0,-53],[25,25]])assert.equal(direction(...p),null);
  assert.equal(direction(54,0),'right');
});
test('four deliberate directions are distinguishable',()=>{
  assert.equal(direction(-90,12),'left');assert.equal(direction(90,-12),'right');
  assert.equal(direction(10,-90),'up');assert.equal(direction(-10,90),'down');
});
test('ambiguous diagonals and a return to the origin do not execute',()=>{
  for(const p of [[75,75],[-75,75],[75,-75],[-75,-75],[90,80],[5,4]])assert.equal(direction(...p),null);
});
test('accidental drawing taps and narrow strokes cannot become regions',()=>{
  assert.equal(bounds([{x:1,y:1}]),null);
  assert.equal(bounds(Array.from({length:8},(_,i)=>({x:10,y:i*20}))),null);
  assert.deepEqual(bounds([{x:20,y:10},{x:100,y:10},{x:100,y:60},{x:20,y:60},{x:20,y:10}]),{x:20,y:10,right:100,bottom:60});
});
test('only content intersecting the actual drawn region can enter the context',()=>{
  const region={x:20,y:20,right:100,bottom:80};
  assert.equal(intersects(region,{x:25,y:25,right:80,bottom:60}),true);
  assert.equal(intersects(region,{x:110,y:20,right:200,bottom:80}),false);
  assert.equal(intersects(region,{x:20,y:100,right:100,bottom:150}),false);
});
test('the deliverable needs no remote scripts, styles, fonts or images',async()=>{
  const html=await readFile(new URL('../AI键盘-Desktop交互原型.html',import.meta.url),'utf8');
  assert.doesNotMatch(html,/<script[^>]+src\s*=/i);
  assert.doesNotMatch(html,/<link[^>]+rel=["']stylesheet/i);
  assert.doesNotMatch(html,/<(?:img|iframe)[^>]+src=["']https?:/i);
  assert.doesNotMatch(html,/\/\*__(?:STYLE|SCRIPT)__\*\//);
  assert.match(html,/Three\.js MIT license/);
});
