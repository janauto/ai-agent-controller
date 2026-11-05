import test from 'node:test';
import assert from 'node:assert/strict';
import {Device,CONFIG,packet,sector} from './device.js';
import {createDocument,place,edit,range,replace,undo,position} from './editor.js';
const setup=()=>{const events=[];const d=new Device(e=>events.push(e));return {d,events,keys:()=>events.filter(e=>e.type==='key')};};
const tap=(d,k,t)=>{d.down(k,t);d.up(k,t+30);};

test('short G toggles a layer without generating Enter; long G only draws',()=>{
  const {d,events,keys}=setup();tap(d,'G',0);assert.equal(d.mode,'keyboard');assert.equal(keys().length,0);tap(d,'G',100);assert.equal(d.mode,'pointer');
  d.down('G',200);d.tick(400);d.up('G',410);assert.equal(d.mode,'pointer');assert.equal(events.filter(e=>e.type==='draw-start').length,1);assert.equal(events.filter(e=>e.type==='draw-end').length,1);
});
test('Enter never repeats, Backspace starts immediately then repeats at the proposed rate',()=>{
  const {d,keys}=setup();tap(d,'G',0);d.down('L',100);d.tick(1100);d.up('L',1200);assert.deepEqual(keys().map(e=>e.key),['Enter']);
  d.down('R',1300);d.tick(1899);assert.equal(keys().length,2);d.tick(1900);d.tick(2010);assert.equal(keys().length,4);d.up('R',2100);d.tick(9000);assert.equal(keys().length,4);
});
test('G long hold modifies arrows and Enter, and releases without leaving keyboard mode',()=>{
  const {d,keys}=setup();tap(d,'G',0);d.down('G',100);d.tick(280);d.tilt(9,0,300);d.tick(365);d.down('L',400);d.up('L',430);d.up('G',460);
  assert.deepEqual(keys().map(e=>[e.key,e.shift]),[['ArrowRight',true],['Enter',true]]);assert.equal(d.mode,'keyboard');assert.equal(d.shift,false);
});
test('jitter and ambiguous diagonals do not emit; direction uses entry/exit hysteresis',()=>{
  const {d,keys}=setup();tap(d,'G',0);d.tilt(5,0,100);d.tick(500);assert.equal(keys().length,0);
  d.tilt(7,0,600);d.tick(665);assert.equal(keys().length,1);d.tilt(5,0,700);assert.equal(d.axis.dir,'right');d.tick(1145);assert.equal(keys().length,2);
  d.tilt(3,0,1200);d.tick(2000);assert.equal(keys().length,2);assert.equal(sector(10,10),null);
});
test('neutral stops repetition and a long suspended frame does not replay a burst',()=>{
  const {d,keys}=setup();tap(d,'G',0);d.tilt(-9,0,100);d.tick(165);d.tick(9000);assert.equal(keys().length,2);d.neutral();d.tick(12000);assert.equal(keys().length,2);
});
test('V single tap opens commands only after the double-click window',()=>{
  const {d,events}=setup();tap(d,'V',0);d.tick(329);assert.equal(d.overlay,false);d.tick(330);assert.equal(d.overlay,'commands');assert.equal(events.filter(e=>e.type==='command-open').length,1);
});
test('V double tap and long voice never also fire the deferred single tap',()=>{
  const {d,events}=setup();tap(d,'V',0);tap(d,'V',100);d.tick(1000);assert.equal(events.filter(e=>e.type==='recenter').length,1);assert.equal(events.filter(e=>e.type==='command-open').length,0);
  d.down('V',1200);d.tick(1500);d.up('V',1600);d.tick(3000);assert.equal(events.filter(e=>e.type==='voice-start').length,1);assert.equal(events.filter(e=>e.type==='voice-preview').length,1);assert.equal(events.filter(e=>e.type==='command-open').length,0);
});
test('commands own arrows and confirmation without leaking keys to the document',()=>{
  const {d,events,keys}=setup();tap(d,'G',0);tap(d,'V',100);d.tick(430);d.tilt(9,0,450);d.tick(515);tap(d,'L',550);
  assert.equal(keys().length,0);assert.equal(events.filter(e=>e.type==='menu-step').length,1);assert.equal(events.filter(e=>e.type==='confirm').length,1);
});
test('selection lock modifies navigation but never copy, Tab, delete or ordinary Enter',()=>{
  const {d,keys}=setup();tap(d,'G',0);d.selectionLock=true;for(const key of ['ArrowLeft','Copy','Tab','Backspace','Enter'])d.key(key);
  assert.deepEqual(keys().map(e=>e.shift),[true,false,false,false,false]);
});
test('disconnect clears repetition and requires a fresh release before a held key can restart',()=>{
  const {d,keys}=setup();tap(d,'G',0);d.down('R',100);d.disconnect();d.tick(5000);d.reconnect();d.down('R',5100);assert.equal(keys().length,1);assert.equal(d.mode,'pointer');
  d.up('R',5150);tap(d,'G',5200);tap(d,'R',5300);assert.equal(keys().length,2);
});
test('focus loss cancels a pending single tap and clears modifiers',()=>{
  const {d,events}=setup();tap(d,'V',0);d.loseFocus();d.tick(1000);assert.equal(events.filter(e=>e.type==='command-open').length,0);assert.equal(d.focusValid,false);assert.equal(d.shift,false);d.restoreFocus();assert.equal(d.mode,'pointer');
});
test('mode cannot change underneath a held Backspace and turn its release into a mouse click',()=>{
  const {d,events}=setup();tap(d,'G',0);d.down('R',100);tap(d,'G',150);d.up('R',250);assert.equal(d.mode,'keyboard');assert.equal(events.filter(e=>e.type==='mouse').length,0);
});
test('all platform key packets balance their keydowns and keyups including modifiers',()=>{
  for(const os of ['mac','windows'])for(const key of ['Enter','Delete','Tab','Home','End','Copy','Undo','Redo','ArrowLeft']){
    const down=new Set();for(const e of packet(key,{shift:true,word:true,os,command:key==='Enter'})){if(e.edge==='down'){assert(!down.has(e.key));down.add(e.key);}else{assert(down.has(e.key));down.delete(e.key);}}assert.equal(down.size,0);
  }
  assert.deepEqual(packet('Enter',{command:true,os:'windows'}).map(e=>e.key),['Control','Enter','Enter','Control']);
});
test('Backspace and forward Delete remove different characters and undo restores the caret',()=>{
  const d=createDocument('甲乙丙');place(d,1);edit(d,'Backspace');assert.equal(d.text,'乙丙');undo(d);assert.equal(d.text,'甲乙丙');assert.equal(d.focus,1);assert.equal(d.anchor,1);edit(d,'Delete');assert.equal(d.text,'甲丙');
});
test('emoji grapheme clusters are never half-deleted',()=>{
  const d=createDocument('甲👩‍💻乙');place(d,'甲👩‍💻'.length);edit(d,'Backspace');assert.equal(d.text,'甲乙');undo(d);place(d,1);edit(d,'Delete');assert.equal(d.text,'甲乙');
});
test('Shift selection preserves its anchor, deletion removes the range, undo restores both',()=>{
  const d=createDocument('甲乙丙丁');place(d,1);edit(d,'ArrowRight',{shift:true});edit(d,'ArrowRight',{shift:true});assert.deepEqual(range(d),{start:1,end:3});edit(d,'Backspace');assert.equal(d.text,'甲丁');undo(d);assert.deepEqual(range(d),{start:1,end:3});assert.equal(d.text,'甲乙丙丁');
});
test('up/down retain preferred logical column through short lines; boundaries are safe',()=>{
  const d=createDocument('甲乙丙丁\n短\n一二三四');place(d,3);edit(d,'ArrowDown');assert.equal(position(d).column,2);edit(d,'ArrowDown');assert.equal(position(d).column,4);edit(d,'ArrowUp');edit(d,'ArrowUp');assert.equal(d.focus,3);
  const empty=createDocument('\n甲');place(empty,0);edit(empty,'Home');assert.equal(empty.focus,0);assert.equal(edit(empty,'Backspace'),false);
});
test('Enter replaces a selection once, and undo/redo preserve content',()=>{
  const d=createDocument('甲乙丙');place(d,1,2);edit(d,'Enter');assert.equal(d.text,'甲\n丙');undo(d);assert.equal(d.text,'甲乙丙');undo(d,true);assert.equal(d.text,'甲\n丙');replace(d,'测试');assert.equal(d.text,'甲\n测试丙');
});
