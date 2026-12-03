// ==UserScript==
// @name ACN native feasibility synthetic probe
// @namespace acn-validation-only
// @version 0.0.1
// @match https://www.anycard.ca/swap/loadcard
// @noframes
// @run-at document-idle
// @sandbox DOM
// @grant GM_getValue
// @grant GM_setValue
// @grant GM_addValueChangeListener
// @downloadURL none
// @updateURL none
// ==/UserScript==
(function(){
'use strict';
if(window.top!==window||location.origin!=='https://www.anycard.ca'||location.pathname!=='/swap/loadcard'||location.search||location.hash)return;
const key='acn.validation.synthetic.only.v1';
let expected=GM_getValue(key,0),release=null;
const box=document.createElement('section');box.id='acn-native-probe';
const status=document.createElement('output');status.id='probe-status';status.textContent='READY';
const remote=document.createElement('output');remote.id='probe-remote';remote.textContent='NONE';
const set=x=>{status.textContent=x};
function button(name,action){const b=document.createElement('button');b.type='button';b.textContent=name;b.addEventListener('click',e=>{if(!e.isTrusted)return;Promise.resolve().then(action).catch(()=>set('ERROR'))});box.append(b)}
button('Synthetic prompt',()=>{let raw=window.prompt('Synthetic feasibility only');const good=raw==='SYNTH-ONLY-INTAKE';raw=null;set(good?'PROMPT_OK':'PROMPT_FAILED')});
button('Read revision',()=>{expected=GM_getValue(key,0);set('READ_'+expected)});
button('Hold lock and write',()=>navigator.locks.request(key,{mode:'exclusive',ifAvailable:true},async lock=>{
  if(!lock){set('LOCK_BUSY');return}
  if(GM_getValue(key,0)!==expected){set('STALE');return}
  const wait=new Promise(resolve=>{release=resolve});set('LOCK_HELD');await wait;release=null;
  GM_setValue(key,expected+1);
  if(GM_getValue(key,0)!==expected+1){set('READBACK_FAILED');return}
  expected++;set('WRITE_OK_'+expected)
}));
button('Release synthetic lock',()=>{if(release)release()});
GM_addValueChangeListener(key,(k,o,n,r)=>{if(r===true)remote.textContent='REMOTE_'+n});
box.append(status,remote);document.body.append(box);
})();
