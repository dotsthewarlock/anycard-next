// ==UserScript==
// @name         AnyCard Next (MVP candidate - restricted)
// @namespace    https://github.com/dotsthewarlock/anycard-next
// @version      0.1.0
// @description  Restricted metadata-only candidate; no credential intake or provider automation
// @match        https://www.anycard.ca/swap/loadcard
// @noframes
// @run-at       document-idle
// @sandbox      DOM
// @grant        GM_registerMenuCommand
// @downloadURL  none
// @updateURL    none
// ==/UserScript==

(function(){
'use strict';
// Domain logic adapted from the immutable static candidate. No provider code or network requests.
const VERSION = '0.1.0';
const KEY = 'anycard-next.userscript.workspace.v1';
const LIMIT = 1000;
const MAX_BYTES = 2000000;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const exact = (x, keys) => x && typeof x === 'object' && !Array.isArray(x) && Object.keys(x).length === keys.length && keys.every(k=>Object.hasOwn(x,k));
const iso = x => typeof x==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(x) && Number.isFinite(Date.parse(x)) && new Date(x).toISOString()===x;
const validPair = (code,pin) => typeof code==='string' && typeof pin==='string' && /^[A-Za-z0-9-]{1,128}$/.test(code) && /^[A-Za-z0-9-]{1,64}$/.test(pin);
function empty(){return {schema:1,records:[]}}
function validate(state){
  if(!exact(state,['schema','records'])||state.schema!==1||!Array.isArray(state.records)||state.records.length>LIMIT) throw Error('Invalid workspace schema or record limit.');
  const ids=new Set();
  for(const r of state.records){
    if(!exact(r,['id','createdAt','status','processedAt'])||!uuid.test(r.id)||typeof r.id!=='string'||ids.has(r.id)||!iso(r.createdAt)||!['pending','processed'].includes(r.status)||(r.status==='pending'?r.processedAt!==null:!iso(r.processedAt))) throw Error('Invalid or duplicate record.');
    ids.add(r.id);
  }
  return {schema:1,records:state.records.map(r=>({id:r.id,createdAt:r.createdAt,status:r.status,processedAt:r.processedAt}))};
}
function parsePairs(raw){
  if(typeof raw!=='string'||raw.length>200000) throw Error('Input exceeds size limit.');
  const lines=raw.split(/\r?\n/).map(l=>l.trim()).filter(Boolean);
  if(!lines.length||lines.length>LIMIT) throw Error('Enter 1–1000 card pairs.');
  const pairs=new Map();let duplicates=0,invalid=0,conflicts=0;
  for(const line of lines){const p=line.split(/\s+/);if(p.length!==2||!validPair(...p)){invalid++;continue}if(pairs.has(p[0])){if(pairs.get(p[0])===p[1])duplicates++;else conflicts++;}else pairs.set(p[0],p[1]);}
  if(invalid||conflicts)throw Error('No changes: '+invalid+' invalid line(s), '+conflicts+' conflicting pair(s).');
  return {pairs:[...pairs].map(([code,pin])=>({code,pin})),duplicates};
}
function newRecord(id=crypto.randomUUID(),now=new Date().toISOString(),processedAt=null){return {id,createdAt:now,status:processedAt?'processed':'pending',processedAt}}
function changeStatus(state,id,status,now=new Date().toISOString()){
  if(!['pending','processed'].includes(status)||!state.records.some(r=>r.id===id)) throw Error('Invalid status change.');
  return validate({schema:1,records:state.records.map(r=>r.id===id?{...r,status,processedAt:status==='processed'?(r.processedAt||now):null}:r)});
}
function removeRecord(state,id){return validate({schema:1,records:state.records.filter(r=>r.id!==id)})}
function merge(base,incoming){
  const a=validate(base), b=validate(incoming), byId=new Map(a.records.map(r=>[r.id,r]));let duplicates=0;
  for(const r of b.records){if(byId.has(r.id)){if(JSON.stringify(byId.get(r.id))!==JSON.stringify(r)) throw Error('Conflicting record ID: choose replacement or cancel.');duplicates++;}else byId.set(r.id,r)}
  return {state:validate({schema:1,records:[...byId.values()]}),duplicates};
}
function backup(state){return JSON.stringify(validate(state),null,2)}
function parseImport(text,idFactory=()=>crypto.randomUUID(),now=new Date().toISOString()){
  if(typeof text!=='string'||text.length>MAX_BYTES)throw Error('Import exceeds size limit.');
  let obj;try{obj=JSON.parse(text)}catch{throw Error('Invalid JSON.')}
  if(obj&&Object.hasOwn(obj,'schema'))return {state:validate(obj),kind:'Next backup',duplicates:0,discarded:0};
  const keys=['anycard.rawData.v1','anycard.generatedCards.v1','anycard.processedCards.v1'];
  const unpack=v=>{if(typeof v==='string'){try{return JSON.parse(v)}catch{throw Error('Invalid legacy JSON value.')}}return v};
  let raw='',generated=[],processed={};
  if(Array.isArray(obj)){generated=obj;}
  else if(obj&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).some(k=>keys.includes(k))){
    if(Object.keys(obj).some(k=>!keys.includes(k)))throw Error('Unknown legacy envelope fields.');
    raw=obj[keys[0]]??'';generated=unpack(obj[keys[1]]??[]);processed=unpack(obj[keys[2]]??{});
  }else if(obj&&typeof obj==='object'&&Object.keys(obj).length){processed=obj}
  else throw Error('Unrecognized import format.');
  if(typeof raw!=='string'||!Array.isArray(generated)||generated.length>LIMIT||!processed||typeof processed!=='object'||Array.isArray(processed)||Object.keys(processed).length>LIMIT)throw Error('Invalid legacy envelope.');
  const map=new Map();let duplicates=0,discarded=0;
  function add(code,pin){if(!validPair(code,pin))throw Error('Invalid legacy pair.');if(map.has(code)){if(map.get(code).pin!==pin)throw Error('Conflicting legacy pair.');duplicates++;}else map.set(code,{pin,at:null});discarded++;}
  if(raw.trim()){const p=parsePairs(raw);duplicates+=p.duplicates;p.pairs.forEach(x=>add(x.code,x.pin));}
  for(const r of generated){if(!exact(r,['code','pin']))throw Error('Invalid legacy generated record.');add(r.code,r.pin)}
  for(const [code,r] of Object.entries(processed)){if(!validPair(code,'X')||!exact(r,['processedAt'])||!iso(r.processedAt))throw Error('Invalid legacy processed record.');if(!map.has(code))map.set(code,{pin:null,at:r.processedAt});else map.get(code).at=r.processedAt;discarded++;}
  if(!map.size||map.size>LIMIT)throw Error('Legacy import is empty or exceeds record limit.');
  const state=validate({schema:1,records:[...map.values()].map(x=>newRecord(idFactory(),now,x.at))});
  return {state,kind:'Legacy metadata conversion',duplicates,discarded};
}

// F2 prospective adapter. Deliberately not connected to runtime; mocks do not prove TM locks.
function decodeEnvelope(raw){
  if(raw===null)return {revision:0,state:empty()};
  let v;try{v=JSON.parse(raw)}catch{throw Error('Invalid stored envelope.')}
  if(!exact(v,['revision','state'])||!Number.isSafeInteger(v.revision)||v.revision<1)throw Error('Invalid stored envelope.');
  return {revision:v.revision,state:validate(v.state)};
}
async function persistMetadata(io,locks,expected,next){
  const clean=validate(next);
  if(!locks||typeof locks.request!=='function')throw Error('Write coordination unavailable.');
  return locks.request(KEY,{mode:'exclusive',ifAvailable:true},async lock=>{
    if(!lock)throw Error('Another writer is active.');
    const current=await io.get(KEY);
    if(current!==expected)throw Error('Stored revision changed.');
    const revision=decodeEnvelope(current).revision+1;
    if(!Number.isSafeInteger(revision))throw Error('Revision exhausted.');
    const encoded=JSON.stringify({revision,state:clean});
    await io.set(KEY,encoded);
    if(await io.get(KEY)!==encoded)throw Error('Write not verified; stop and recover.');
    return encoded;
  });
}
function allowedLocation(loc,topLevel){return topLevel===true&&loc.origin==='https://www.anycard.ca'&&loc.pathname==='/swap/loadcard'&&!loc.search&&!loc.hash}
// F1 prospective parsing and credential-free migration tested outside runtime.
// No credential prompt, provider field writes, GM storage writes or file import in this candidate.
// Runtime is a volatile metadata-only workspace, not a complete MVP.
const STYLE=":host{all:initial;color-scheme:light dark;position:fixed;z-index:2147483000;top:12px;right:12px;width:min(420px,calc(100vw - 24px));max-height:calc(100vh - 24px);font:16px/1.45 system-ui,sans-serif;color:#191b23}*{box-sizing:border-box}section{background:#fff;color:#191b23;border:1px solid #737d8c;border-radius:20px;padding:16px;display:grid;grid-template-columns:minmax(0,1fr);gap:12px;max-height:calc(100vh - 24px);overflow:auto}h2,p,ul{margin:0}h2{font-size:1.25rem}p,li{overflow-wrap:anywhere}header,.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}header{justify-content:space-between}button{font:inherit;color:inherit;background:transparent;border:1px solid #737d8c;border-radius:22px;padding:8px 12px;min-height:44px;max-width:100%;overflow-wrap:anywhere;cursor:pointer}button:focus-visible{outline:3px solid #345ca8;outline-offset:3px}button.primary{background:#345ca8;color:#fff;border-color:transparent}button:disabled{opacity:.55;cursor:not-allowed}ul{padding:0;list-style:none;display:grid;gap:8px}li{padding:10px;border:1px solid #737d8c;border-radius:12px;display:grid;gap:6px}small{font-size:.85rem}#summary{background:#e3ecff;border-radius:12px;padding:10px}textarea{font:inherit;width:100%;min-width:0;min-height:90px;resize:vertical;border:1px solid #737d8c;border-radius:8px;background:transparent;color:inherit}textarea:focus-visible{outline:3px solid #345ca8;outline-offset:3px}@media(prefers-color-scheme:dark){section{background:#20242d;color:#e5e8f0;border-color:#8491a4}button,li,textarea{border-color:#8491a4}button.primary{background:#b5c7ff;color:#13234b}button:focus-visible,textarea:focus-visible{outline-color:#b5c7ff}#summary{background:#293a5c}}@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}";
function mount(doc,loc,isTop){
  if(!allowedLocation(loc,isTop)||!doc.body)return null;
  const host=doc.createElement('div');
  host.id='acn-userscript-candidate';
  const root=host.attachShadow({mode:'closed'});
  let state=empty(),closed=false;
  const el=(tag,text,cls)=>{const n=doc.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
  const css=el('style',STYLE);root.append(css);
  const panel=el('section');panel.setAttribute('role','region');panel.setAttribute('aria-label','AnyCard Next restricted candidate');root.append(panel);
  function valid(){return !closed&&host.isConnected&&allowedLocation(loc,isTop)}
  function button(label,fn,cls){const n=el('button',label,cls);n.type='button';n.addEventListener('click',e=>{if(!e.isTrusted||!valid())return;try{fn()}catch{status.textContent='Operation rejected. No change confirmed.'}});return n}
  const header=el('header'),title=el('h2','AnyCard Next · '+VERSION),close=button('Close',dispose);header.append(title,close);panel.append(header);
  panel.append(el('p','Restricted candidate. Anonymous session records only. Do not enter real credentials. Persistent storage, credential intake, provider preparation and import are disabled pending native isolation verification.'));
  const summary=el('p');summary.id='summary';panel.append(summary);
  const status=el('p','Ready. Session history is not saved.');status.setAttribute('role','status');status.setAttribute('aria-live','polite');panel.append(status);
  const actions=el('div',undefined,'row');panel.append(actions);
  const add=button('Add anonymous record',()=>{state=validate({schema:1,records:[...state.records,newRecord()]});render();status.textContent='Anonymous record added.'},'primary');
  const clear=button('Clear session',()=>{if(!window.confirm('Clear all anonymous session records?'))return;state=empty();render();status.textContent='Session cleared.'});
  const exportButton=button('Show metadata backup',()=>{out.value=backup(state);out.hidden=false;out.focus();status.textContent='Metadata backup shown. Save manually in a private location; it contains anonymous record history.'});
  actions.append(add,clear,exportButton);
  const out=el('textarea');out.readOnly=true;out.hidden=true;out.setAttribute('aria-label','Anonymous metadata backup');panel.append(out);
  const records=el('ul');records.setAttribute('aria-label','Anonymous records');panel.append(records);
  function render(){
    out.value='';out.hidden=true;
    const processed=state.records.filter(x=>x.status==='processed').length;
    summary.textContent=state.records.length+' total · '+(state.records.length-processed)+' pending · '+processed+' processed';
    records.replaceChildren();
    state.records.forEach((r,i)=>{
      const li=el('li');li.append(el('strong','Record '+(i+1)+' · '+r.status),el('small',r.id.slice(0,8)));
      const row=el('div',undefined,'row');
      row.append(button(r.status==='processed'?'Mark pending':'Mark processed',()=>{state=changeStatus(state,r.id,r.status==='processed'?'pending':'processed');render();status.textContent='Status updated in session.'}),button('Delete',()=>{if(!window.confirm('Delete this anonymous record?'))return;state=removeRecord(state,r.id);render();status.textContent='Record deleted.'}));li.append(row);records.append(li)
    });
    add.disabled=state.records.length>=LIMIT;
  }
  function dispose(){closed=true;state=empty();out.value='';host.remove();window.removeEventListener('pagehide',dispose)}
  doc.body.append(host);render();close.focus();window.addEventListener('pagehide',dispose,{once:true});
  return {dispose,active:()=>valid()};
}
// Node-only synthetic harness exports pure functions, never expose a page global.
if(typeof window==='undefined'&&typeof module==='object'&&module.exports){
  module.exports={VERSION,KEY,empty,validate,parsePairs,newRecord,changeStatus,removeRecord,merge,backup,parseImport,decodeEnvelope,persistMetadata,allowedLocation};return;
}
if(typeof GM_registerMenuCommand!=='function'||!allowedLocation(window.location,window.top===window))return;
let active=null;
GM_registerMenuCommand('Open AnyCard Next (restricted candidate)',()=>{
  if(!allowedLocation(window.location,window.top===window))return;
  if(active?.active())return;
  active=mount(document,window.location,window.top===window);
});
})();
