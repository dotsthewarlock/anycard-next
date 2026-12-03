from pathlib import Path
import hashlib, http.server, threading, socket, os, sys, json, time
from playwright.sync_api import sync_playwright
home=Path(os.environ['HOME'])
root=Path(sys.argv[1]).resolve()
ext=root/'extension'
artifact=(root/'candidate.user.js').read_bytes()
probe=(root/'probe.user.js').read_bytes()
assert hashlib.sha256(artifact).hexdigest()=='cf634fd5ffc4cd95c6f54834611da4e700922231313a188b3595466be1dd65a1'
assert os.getuid()!=0 and {n for _,n in socket.if_nameindex()}=={'lo'}, 'Network namespace not isolated'
with socket.socket() as s:
    s.settimeout(1)
    assert s.connect_ex(('192.0.2.1',443))!=0, 'Unexpected external route'
print('NETWORK_ISOLATION_VERIFIED: loopback only, nonroot, clean profile, candidate digest matched',flush=True)
url='https://www.anycard.ca/swap/loadcard'
fixture="""<!doctype html><html><body><h1>Offline synthetic fixture</h1><script>
window.pageReads=0;window.prompt=function(){window.pageReads++;return 'PAGE_INTERCEPTED'};
window.observed=[];document.addEventListener('input',e=>window.observed.push(String(e.target.value||'')),true);
new MutationObserver(()=>{if(document.body.innerText.includes('SYNTH-ONLY-INTAKE'))window.observed.push('secret')}).observe(document.body,{subtree:true,childList:true,characterData:true});
</script></body></html>"""
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        data={'/candidate.user.js':artifact,'/probe.user.js':probe}.get(self.path)
        if data is None:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type','application/javascript; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
local=f'http://127.0.0.1:{server.server_port}'
with sync_playwright() as p:
    ctx=p.chromium.launch_persistent_context(str(home/'profile'),channel='chromium',headless=True,chromium_sandbox=True,args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}','--disable-background-networking','--disable-sync','--no-first-run','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
    try:
        ctx.set_default_timeout(8000)
        def route(r):
            u=r.request.url
            if u==url and r.request.is_navigation_request():r.fulfill(status=200,content_type='text/html',body=fixture)
            elif u in (local+'/candidate.user.js',local+'/probe.user.js'):r.continue_()
            elif u.startswith('chrome-extension://'):r.continue_()
            else:r.abort()
        ctx.route('**/*',route)
        workers=ctx.service_workers
        worker=next((w for w in workers if w.url.startswith('chrome-extension://')),None)
        if not worker:worker=ctx.wait_for_event('serviceworker',predicate=lambda w:w.url.startswith('chrome-extension://'),timeout=15000)
        eid=worker.url.split('/')[2]
        info=worker.evaluate("()=>({id:chrome.runtime.id,version:chrome.runtime.getManifest().version,mv:chrome.runtime.getManifest().manifest_version})")
        assert info['version']=='5.5.1' and info['mv']==3
        print('EXTENSION_LOADED',json.dumps(info),flush=True)
        # Unpacked identity may differ if the verified package lacks a manifest key. Record and do not equate with store installation.
        print('STORE_ID_MATCH',eid=='dhdgffkkebhmkfjojejmpbldmpobfkfo',flush=True)
        settings=ctx.new_page();settings.goto('chrome://extensions/?id='+eid)
        toggle=settings.locator('#allow-user-scripts').locator('cr-toggle')
        toggle.wait_for(state='visible')
        if not toggle.evaluate('(e)=>e.checked'):toggle.click()
        assert toggle.evaluate('(e)=>e.checked')
        print('USER_SCRIPT_PERMISSION_ENABLED_VIA_CHROME_UI',flush=True)
        def install(filename,name):
            page=ctx.new_page()
            try:page.goto(local+'/'+filename,wait_until='domcontentloaded',timeout=10000)
            except Exception:pass
            deadline=time.monotonic()+20
            while time.monotonic()<deadline:
                for tab in ctx.pages:
                    if not tab.url.startswith('chrome-extension://'+eid+'/'):continue
                    for label in ('Install','Reinstall'):
                        control=tab.get_by_role('button',name=label,exact=True)
                        if control.count()==1 and control.is_visible():
                            assert name in tab.locator('body').inner_text(), 'Installer identity not shown'
                            control.click()
                            print('INSTALL_CONFIRM_CLICKED',filename,flush=True)
                            return
                page.wait_for_timeout(300)
            print('INSTALLER_DIAGNOSTIC',[(t.url.split('?')[0][:200], t.title()[:100]) for t in ctx.pages],flush=True)
            raise AssertionError('Actual installer confirmation unavailable')
        install('candidate.user.js','AnyCard Next')
        install('probe.user.js','ACN native feasibility synthetic probe')
        a=ctx.new_page();a.goto(url);a.locator('#acn-native-probe').wait_for(timeout=20000)
        print('ACTUAL_PROBE_EXECUTED',flush=True)
        # Read-only extension registration introspection, not proof of actual candidate menu invocation.
        try:
            registered=worker.evaluate("async()=>{if(!chrome.userScripts)return null;return (await chrome.userScripts.getScripts()).map(s=>({id:s.id,matches:s.matches,containsCandidate:s.js.some(x=>(x.code||'').includes('Open AnyCard Next (restricted candidate)'))}))}")
            print('REGISTERED_SCRIPT_SUMMARY',json.dumps(registered),flush=True)
        except Exception:print('REGISTERED_SCRIPT_INTROSPECTION_UNAVAILABLE',flush=True)
        a.on('dialog',lambda d:d.accept('SYNTH-ONLY-INTAKE') if d.type=='prompt' else d.dismiss())
        a.get_by_role('button',name='Synthetic prompt',exact=True).click()
        a.wait_for_function("document.querySelector('#probe-status').textContent==='PROMPT_OK'")
        assert a.evaluate("window.pageReads===0 && window.observed.length===0 && !document.body.innerText.includes('SYNTH-ONLY-INTAKE')")
        print('F1_SYNTHETIC_NATIVE_PROMPT_PAGE_OVERRIDE_AND_DOM_OBSERVER_CHECK_PASSED',flush=True)
        b=ctx.new_page();b.goto(url);b.locator('#acn-native-probe').wait_for(timeout=20000)
        def status(page,value):page.wait_for_function("(v)=>document.querySelector('#probe-status').textContent===v",arg=value)
        for page in (a,b):page.get_by_role('button',name='Read revision',exact=True).click();status(page,'READ_0')
        a.get_by_role('button',name='Hold lock and write',exact=True).click();status(a,'LOCK_HELD')
        b.get_by_role('button',name='Hold lock and write',exact=True).click();status(b,'LOCK_BUSY')
        a.get_by_role('button',name='Release synthetic lock',exact=True).click();status(a,'WRITE_OK_1')
        b.wait_for_function("document.querySelector('#probe-remote').textContent==='REMOTE_1'")
        b.get_by_role('button',name='Hold lock and write',exact=True).click();status(b,'STALE')
        b.get_by_role('button',name='Read revision',exact=True).click();status(b,'READ_1')
        b.get_by_role('button',name='Hold lock and write',exact=True).click();status(b,'LOCK_HELD')
        b.get_by_role('button',name='Release synthetic lock',exact=True).click();status(b,'WRITE_OK_2')
        print('F2_NATIVE_TWO_TAB_LOCK_STALE_READBACK_REMOTE_NOTIFICATION_PASSED',flush=True)
        # No claim of F3 exact artifact runtime until its real menu command is observed and invoked.
        assert a.locator('#acn-userscript-candidate').count()==0
        print('F3_EXACT_CANDIDATE_INSTALL_ATTEMPT_COMPLETED; MENU_INVOCATION_NOT_VERIFIED; OWNER_G12_NOT_TESTED',flush=True)
    finally:ctx.close()
server.shutdown()
