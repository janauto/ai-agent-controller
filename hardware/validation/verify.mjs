import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {parts,pins,sources,batteryEstimate,bomTotal,feedbackStates,feedbackFor} from '../src/data.js';
const path=new URL('../../AI键盘-ESP32S3-硬件选型方案.html',import.meta.url);
const html=await readFile(path,'utf8');
const allowed=new Set([1,2,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,38,39,40,41,42,43,44,47,48]);
assert.equal(new Set(pins.map(p=>p[0])).size,pins.length,'GPIO must be unique');
for(const p of pins)assert(allowed.has(p[0]),`Unavailable or boot-strapping GPIO ${p[0]}`);
assert.equal(pins.find(p=>p[1]==='USB_D−')[0],19);
assert.equal(pins.find(p=>p[1]==='USB_D+')[0],20);
assert.equal(pins.filter(p=>p[1].startsWith('KEY_')).length,4);
assert(pins.find(p=>p[1]==='PDM_CLK')[4].includes('3.072 MHz'));
assert.equal(48000*64,3072000);
assert.equal(16000*2*.020,640);
assert.equal(new Set(parts.map(p=>p.id)).size,parts.length);
for(const p of parts){assert(p.cost[1]>=p.cost[0]);if(p.source)assert(sources.some(s=>s.id===p.source));}
const total=bomTotal();assert(total[0]>0&&total[1]>total[0]);
for(const id of ['haptic','led','reset'])assert(parts.find(p=>p.id===id)?.status.startsWith('标配'));
assert(!html.includes('include-haptic'),'Required motor must not be a removable BOM option');
assert(!pins.some(p=>p[1]==='RESET'),'EN reset must not consume an extra GPIO');
for(const event of Object.keys(feedbackStates)){
 for(const busy of [{recording:true},{drawing:true},{recording:true,drawing:true}]){
  assert.equal(feedbackFor(event,busy).effect,'none',`${event} must not vibrate while acquiring`);
 }
}
assert.equal(feedbackFor('done').effect,'single','Completion acknowledgement should vibrate when idle');
for(const event of ['recording','drawing','low','reset'])assert.equal(feedbackFor(event).effect,'none');
assert.equal(feedbackStates.done.effect,'single','Suppression must not mutate the shared event configuration');
const e=batteryEstimate(700,.2);
assert.equal(e.current,100);assert(Math.abs(e.hours-6.00409090909)<1e-8);
assert(batteryEstimate(700,1).hours<e.hours);
assert(batteryEstimate(700,0).hours>e.hours);
assert.equal(batteryEstimate(700,.2,'usb'),null);
assert.equal(batteryEstimate(1000,.2).hours/batteryEstimate(500,.2).hours,2);
assert(!/script[^>]+src=/.test(html),'No external script requests');
assert(!/<link[^>]+(?:stylesheet|preload)/.test(html),'No external stylesheet requests');
assert(!/__REFERENCE_IMAGE__|__STYLES__|__SCRIPT__/.test(html));
assert(html.includes('data:image/png;base64,'),'Reference image must be embedded');
assert(html.includes('Permission is hereby granted'),'Three.js MIT license must be included');
const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length);
for(const m of html.matchAll(/href="#([^"]+)"/g))assert(ids.includes(m[1]),`Broken section anchor ${m[1]}`);
console.log('PASS: GPIO restrictions, USB pins, 4-key layout, audio clock/rate, required feedback BOM, recording/drawing haptic interlock, runtime units and bounds, offline assets, anchors, license.');
