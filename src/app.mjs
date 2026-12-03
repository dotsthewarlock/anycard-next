import {empty,validate,parsePairs,newRecord,changeStatus,removeRecord,merge,backup,parseImport,MAX_BYTES} from './domain.mjs';
import {load,persist} from './storage.mjs';
import {bookmarklet} from './assist.mjs';
const $=id=>document.getElementById(id);
const el=(tag,cls,value)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(value!==undefined)n.textContent=String(value);return n};
const btn=(label,run)=>{const n=el('button','',label);n.type='button';n.addEventListener('click',run);return n};
let snapshot={raw:null,state:null},session=new Map(),pendingImport=null,busy=false,storageReadable=false,stale=false,epoch=0;
const state=()=>snapshot.state;
function msg(text,error=false){$('status').textContent=text;$('status').classList.toggle('error',error)}
function wipe(){epoch++;session.clear();$('raw').value='';pendingImport=null;$('import-file').value='';$('preview').hidden=true;}
function refresh(){
  const records=state()?.records??[],count=records.filter(r=>r.status==='processed').length;
  $('total').textContent=records.length;$('pending').textContent=records.length-count;$('processed').textContent=count;
  $('queue-summary').textContent=session.size+' credential pair(s) available this session; history is anonymous.';
  const filter=$('filter').value,box=$('records');box.replaceChildren();
  records.forEach((r,i)=>{
    if(filter!=='all'&&filter!==r.status)return;
    const li=el('li'),label='Record '+(i+1)+' · '+r.status;
    li.append(el('span','record-title',label),el('span','record-meta',r.id.slice(0,8)+' · '+(session.has(r.id)?'Pair available in session':'Metadata only')));
    const actions=el('div','actions');
    const copy=btn('Copy pair',async()=>{const p=session.get(r.id);if(!p)return;try{await navigator.clipboard.writeText(p.code+' '+p.pin);msg('Pair copied. Review, submit manually, then mark status yourself. Clear your clipboard when finished.')}catch{msg('Clipboard blocked. Re-enter the pair or copy from your original source manually.',true)}});
    copy.disabled=!session.has(r.id)||busy||stale;
    const toggle=btn(r.status==='pending'?'Mark processed':'Mark pending',()=>commit(()=>changeStatus(state(),r.id,r.status==='pending'?'processed':'pending'),'Status saved.'));
    const del=btn('Delete',()=>{if(confirm('Delete this anonymous record and its session pair?'))commit(()=>removeRecord(state(),r.id),'Record deleted.',()=>session.delete(r.id))});
    toggle.disabled=del.disabled=busy||stale||!state();actions.append(copy,toggle,del);li.append(actions);box.append(li);
  });
  if(!box.children.length)box.append(el('li','','No matching records.'));
  for(const id of ['generate','clear-history','export','append'])$(id).disabled=busy||stale||!state();
  $('replace').disabled=busy||stale||!storageReadable||!pendingImport;
  $('import-file').disabled=busy||stale;
  $('cancel-import').disabled=busy;
  $('clear-queue').disabled=busy;$('clear-input').disabled=busy;$('raw').disabled=busy;$('reload').disabled=busy;
}
function reload(){wipe();stale=false;try{snapshot=load(localStorage);storageReadable=true;msg(state()?'Workspace loaded. Credentials are not restored.':'Stored workspace is invalid. Preview a valid backup to replace it; no data has been overwritten.',!state())}catch{snapshot={raw:null,state:null};storageReadable=false;msg('Storage unavailable. No changes made.',true)}refresh()}
async function commit(make,success,after=()=>{},allowInvalid=false){
  if(busy||stale||!storageReadable||(!state()&&!allowInvalid))return;
  busy=true;refresh();try{const next=make();snapshot=await persist(localStorage,navigator.locks,snapshot.raw,next);if(stale){wipe();msg('Workspace changed during the operation. Reload before continuing.',true)}else{after();msg(success)}}catch(e){msg(e.message||'Write failed. No success confirmed.',true);try{if(localStorage.getItem('anycard-next.workspace.v1')!==snapshot.raw)stale=true}catch{stale=true}}finally{busy=false;refresh()}
}
$('generate').onclick=()=>{
  let result,added=[],dups=0;try{result=parsePairs($('raw').value);dups=result.duplicates;const known=new Map([...session.values()].map(p=>[p.code,p.pin]));for(const p of result.pairs){if(known.has(p.code)){if(known.get(p.code)!==p.pin)throw Error('Conflicting pair in current session. No changes.');dups++;continue}added.push({r:newRecord(),p})}}catch(e){msg(e.message,true);return}
  if(!added.length){$('raw').value='';msg('No new records; '+dups+' duplicate(s) skipped.');return}
  commit(()=>validate({schema:1,records:[...state().records,...added.map(x=>x.r)]}),added.length+' record(s) saved; '+dups+' duplicate(s) skipped.',()=>{for(const x of added)session.set(x.r.id,x.p);$('raw').value=''});
};
$('clear-input').onclick=()=>{$('raw').value='';msg('Input cleared.')};
$('clear-queue').onclick=()=>{wipe();refresh();msg('Session pairs cleared; anonymous history preserved.')};
$('filter').onchange=refresh;
$('copy-helper').onclick=async()=>{try{await navigator.clipboard.writeText(bookmarklet);msg('Bookmarklet code copied. Install manually.')}catch{msg('Clipboard blocked. Select the bookmarklet code manually.',true)}};
$('helper').value=bookmarklet;
$('export').onclick=()=>{try{const url=URL.createObjectURL(new Blob([backup(state())],{type:'application/json'}));const a=el('a');a.href=url;a.download='anycard-next-backup-v1.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);msg('Metadata backup download initiated; verify the saved file.')}catch{msg('Backup could not be generated.',true)}};
function cancelImport(){epoch++;pendingImport=null;$('import-file').value='';$('preview').hidden=true;refresh()}
$('import-file').onchange=async()=>{const n=++epoch;pendingImport=null;$('preview').hidden=true;refresh();const f=$('import-file').files[0];if(!f)return;try{if(f.size>MAX_BYTES)throw Error('Import exceeds size limit.');const p=parseImport(await f.text());if(n!==epoch||stale)return;pendingImport=p;$('preview-text').textContent=p.kind+': '+p.state.records.length+' anonymous record(s), '+p.duplicates+' duplicate input(s), '+p.discarded+' legacy credential-bearing entries discarded. No records changed yet.';$('preview').hidden=false;msg('Review the import preview before applying.');refresh()}catch(e){if(n===epoch)msg(e.message,true)}};
$('cancel-import').onclick=()=>{cancelImport();msg('Import canceled. No changes.')};
$('append').onclick=()=>{if(pendingImport&&confirm('Append this validated preview? Legacy entries cannot be matched across sessions.'))commit(()=>merge(state(),pendingImport.state).state,'Import saved.',cancelImport)};
$('replace').onclick=()=>{if(pendingImport&&confirm('Replace all stored history with this validated preview? Export an existing valid backup first.'))commit(()=>pendingImport.state,'Replacement saved.',wipe,true)};
$('clear-history').onclick=()=>{if(confirm('Permanently clear all anonymous history and session credentials? Export a backup first.'))commit(empty,'History cleared.',wipe)};
$('reload').onclick=()=>{if(confirm('Reload stored history and discard all transient pairs and input?'))reload()};
window.addEventListener('storage',e=>{if(e.key==='anycard-next.workspace.v1'||e.key===null){stale=true;wipe();refresh();msg('Workspace changed in another tab. Reload before writing.',true)}});
window.addEventListener('pagehide',wipe);
window.addEventListener('pageshow',e=>{if(e.persisted)reload()});
reload();
