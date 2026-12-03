export const VERSION = '0.1.0';
export const KEY = 'anycard-next.workspace.v1';
export const LIMIT = 1000;
export const MAX_BYTES = 2000000;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const exact = (x, keys) => x && typeof x === 'object' && !Array.isArray(x) && Object.keys(x).length === keys.length && keys.every(k=>Object.hasOwn(x,k));
const iso = x => typeof x==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(x) && Number.isFinite(Date.parse(x)) && new Date(x).toISOString()===x;
const validPair = (code,pin) => typeof code==='string' && typeof pin==='string' && /^[A-Za-z0-9-]{1,128}$/.test(code) && /^[A-Za-z0-9-]{1,64}$/.test(pin);
export function empty(){return {schema:1,records:[]}}
export function validate(state){
  if(!exact(state,['schema','records'])||state.schema!==1||!Array.isArray(state.records)||state.records.length>LIMIT) throw Error('Invalid workspace schema or record limit.');
  const ids=new Set();
  for(const r of state.records){
    if(!exact(r,['id','createdAt','status','processedAt'])||!uuid.test(r.id)||typeof r.id!=='string'||ids.has(r.id)||!iso(r.createdAt)||!['pending','processed'].includes(r.status)||(r.status==='pending'?r.processedAt!==null:!iso(r.processedAt))) throw Error('Invalid or duplicate record.');
    ids.add(r.id);
  }
  return {schema:1,records:state.records.map(r=>({id:r.id,createdAt:r.createdAt,status:r.status,processedAt:r.processedAt}))};
}
export function parsePairs(raw){
  if(typeof raw!=='string'||raw.length>200000) throw Error('Input exceeds size limit.');
  const lines=raw.split(/\r?\n/).map(l=>l.trim()).filter(Boolean);
  if(!lines.length||lines.length>LIMIT) throw Error('Enter 1–1000 card pairs.');
  const pairs=new Map();let duplicates=0,invalid=0,conflicts=0;
  for(const line of lines){const p=line.split(/\s+/);if(p.length!==2||!validPair(...p)){invalid++;continue}if(pairs.has(p[0])){if(pairs.get(p[0])===p[1])duplicates++;else conflicts++;}else pairs.set(p[0],p[1]);}
  if(invalid||conflicts)throw Error('No changes: '+invalid+' invalid line(s), '+conflicts+' conflicting pair(s).');
  return {pairs:[...pairs].map(([code,pin])=>({code,pin})),duplicates};
}
export function newRecord(id=crypto.randomUUID(),now=new Date().toISOString(),processedAt=null){return {id,createdAt:now,status:processedAt?'processed':'pending',processedAt}}
export function changeStatus(state,id,status,now=new Date().toISOString()){
  if(!['pending','processed'].includes(status)||!state.records.some(r=>r.id===id)) throw Error('Invalid status change.');
  return validate({schema:1,records:state.records.map(r=>r.id===id?{...r,status,processedAt:status==='processed'?(r.processedAt||now):null}:r)});
}
export function removeRecord(state,id){return validate({schema:1,records:state.records.filter(r=>r.id!==id)})}
export function merge(base,incoming){
  const a=validate(base), b=validate(incoming), byId=new Map(a.records.map(r=>[r.id,r]));let duplicates=0;
  for(const r of b.records){if(byId.has(r.id)){if(JSON.stringify(byId.get(r.id))!==JSON.stringify(r)) throw Error('Conflicting record ID: choose replacement or cancel.');duplicates++;}else byId.set(r.id,r)}
  return {state:validate({schema:1,records:[...byId.values()]}),duplicates};
}
export function backup(state){return JSON.stringify(validate(state),null,2)}
export function parseImport(text,idFactory=()=>crypto.randomUUID(),now=new Date().toISOString()){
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
