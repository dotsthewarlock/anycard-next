import {KEY,empty,validate} from './domain.mjs';
export function load(storage){const raw=storage.getItem(KEY);if(raw===null)return {raw,state:empty()};try{return {raw,state:validate(JSON.parse(raw))}}catch{return {raw,state:null}}}
export async function persist(storage,locks,expected,state){
  const next=validate(state), encoded=JSON.stringify(next);
  if(!locks||typeof locks.request!=='function')throw Error('Safe write locking unavailable. Use a supported browser in a secure context.');
  return locks.request(KEY,{mode:'exclusive'},()=>{
    if(storage.getItem(KEY)!==expected)throw Error('Stored state changed. Reload before writing.');
    storage.setItem(KEY,encoded);
    if(storage.getItem(KEY)!==encoded)throw Error('Write could not be verified. Reload and inspect recovery state.');
    return {raw:encoded,state:next};
  });
}
