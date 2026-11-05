const segmenter=new Intl.Segmenter('zh',{granularity:'grapheme'});
const wordSegmenter=new Intl.Segmenter('zh',{granularity:'word'});
export const graphemes=text=>[...segmenter.segment(text)].map(x=>x.segment);
export function createDocument(text=''){return {text,anchor:text.length,focus:text.length,preferredColumn:null,undo:[],redo:[]};}
const snapshot=d=>({text:d.text,anchor:d.anchor,focus:d.focus,preferredColumn:d.preferredColumn});
export const range=d=>({start:Math.min(d.anchor,d.focus),end:Math.max(d.anchor,d.focus)});
export function place(d,start,end=start){d.anchor=Math.max(0,Math.min(start,d.text.length));d.focus=Math.max(0,Math.min(end,d.text.length));d.preferredColumn=null;}
function boundaries(text){return [...segmenter.segment(text)].map(x=>x.index).concat(text.length);}
function adjacent(text,index,dir){const b=boundaries(text);return dir<0?b.filter(n=>n<index).at(-1)??0:b.find(n=>n>index)??text.length;}
function checkpoint(d){d.undo.push(snapshot(d));d.redo=[];if(d.undo.length>100)d.undo.shift();}
export function replace(d,text){const {start,end}=range(d);if(d.text.slice(start,end)===text&&start===end)return false;checkpoint(d);d.text=d.text.slice(0,start)+text+d.text.slice(end);place(d,start+text.length);return true;}
export function adopt(d,text,start,end,direction='forward'){if(d.text!==text)checkpoint(d);d.text=text;place(d,direction==='backward'?end:start,direction==='backward'?start:end);}
export function undo(d,redo=false){const from=redo?d.redo:d.undo,to=redo?d.undo:d.redo;if(!from.length)return false;to.push(snapshot(d));Object.assign(d,from.pop());return true;}
export function position(d){const before=d.text.slice(0,d.focus),line=before.split('\n').length,column=graphemes(before.split('\n').at(-1)).length+1;return {line,column};}
function lineBounds(d,index=d.focus){return {start:d.text.slice(0,index).lastIndexOf('\n')+1,end:(()=>{const e=d.text.indexOf('\n',index);return e<0?d.text.length:e;})()};}
function vertical(d,step){
  const lines=d.text.split('\n'),p=position(d),row=Math.max(0,Math.min(lines.length-1,p.line-1+step));
  d.preferredColumn??=p.column-1;
  return lines.slice(0,row).reduce((n,s)=>n+s.length+1,0)+graphemes(lines[row]).slice(0,d.preferredColumn).join('').length;
}
function wordMove(d,dir){const starts=[...wordSegmenter.segment(d.text)].filter(x=>x.isWordLike).map(x=>x.index);return dir<0?starts.filter(n=>n<d.focus).at(-1)??0:starts.find(n=>n>d.focus)??d.text.length;}
export function edit(d,key,{shift=false,word=false}={}){
  const r=range(d),hasSelection=r.start!==r.end,old=d.focus;let next=old;
  if(key==='Backspace'||key==='Delete'){
    const previous=snapshot(d);
    if(!hasSelection){if(key==='Backspace')d.anchor=adjacent(d.text,d.focus,-1);else d.focus=adjacent(d.text,d.focus,1);}
    if(d.anchor===d.focus)return false;const changed=replace(d,'');if(changed)d.undo[d.undo.length-1]=previous;return changed;
  }
  if(key==='Enter')return replace(d,'\n');
  if(key==='Space')return replace(d,' ');
  if(key==='InsertTab')return replace(d,'\t');
  if(key==='SelectAll'){place(d,0,d.text.length);return true;}
  if(key==='Escape'){place(d,d.focus);return true;}
  if(key==='Undo'||key==='Redo')return undo(d,key==='Redo');
  if(key==='ArrowLeft'||key==='ArrowRight'){
    const dir=key==='ArrowLeft'?-1:1;
    next=hasSelection&&!shift?(dir<0?r.start:r.end):word?wordMove(d,dir):adjacent(d.text,d.focus,dir);d.preferredColumn=null;
  }else if(key==='ArrowUp'||key==='ArrowDown')next=vertical(d,key==='ArrowUp'?-1:1);
  else if(key==='PageUp'||key==='PageDown')next=vertical(d,key==='PageUp'?-4:4);
  else if(key==='Home'||key==='End'){const b=lineBounds(d);next=key==='Home'?b.start:b.end;d.preferredColumn=null;}
  else return false;
  if(!shift)d.anchor=next;d.focus=next;return next!==old||hasSelection;
}
