from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import threading, json
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}"
key="anycard-next.workspace.v1"
try:
    with sync_playwright() as p:
        browser=p.chromium.launch()
        print("CHROMIUM",browser.version)
        context=browser.new_context(permissions=["clipboard-read","clipboard-write"],accept_downloads=True)
        external=[]
        def route(r):
            if r.request.url.startswith(url+"/"): r.continue_()
            else: external.append(r.request.url);r.abort()
        context.route("**/*",route)
        page=context.new_page()
        page.on("dialog",lambda d:d.accept())
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url+"/index.html")
        page.get_by_text("Workspace loaded.",exact=False).wait_for()
        page.locator("#raw").fill("SYNTH-A TEST-PIN\nSYNTH-A TEST-PIN")
        page.locator("#generate").click()
        page.get_by_text("1 record(s) saved; 1 duplicate(s) skipped.",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="1"
        assert "SYNTH" not in page.evaluate("(k)=>localStorage.getItem(k)",key)
        page.get_by_role("button",name="Copy pair").click()
        page.get_by_text("Pair copied.",exact=False).wait_for()
        assert page.evaluate("()=>navigator.clipboard.readText()")=="SYNTH-A TEST-PIN"
        assert page.locator("#processed").inner_text()=="0"
        page.get_by_role("button",name="Mark processed").click()
        page.get_by_text("Status saved.",exact=True).wait_for()
        assert page.locator("#processed").inner_text()=="1"
        with page.expect_download() as d: page.locator("#export").click()
        saved=Path(d.value.path()).read_text()
        assert "SYNTH" not in saved and "TEST-PIN" not in saved
        page.reload()
        page.get_by_text("Workspace loaded.",exact=False).wait_for()
        assert page.get_by_role("button",name="Copy pair").is_disabled()
        assert page.locator("#processed").inner_text()=="1"
        def upload(s):
            page.locator("#import-file").set_input_files({"name":"synthetic.json","mimeType":"application/json","buffer":s.encode()})
        upload('{"schema":1,"records":[{"code":"SYNTH","pin":"TEST-PIN"}]}')
        page.get_by_text("Invalid or duplicate record.",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="1"
        upload(saved)
        page.locator("#preview").wait_for(state="visible")
        page.locator("#cancel-import").click()
        assert page.locator("#total").inner_text()=="1"
        upload(json.dumps([{"code":"SYNTH-B","pin":"TEST-PIN"}]))
        page.locator("#preview").wait_for(state="visible")
        page.locator("#append").click()
        page.get_by_text("Import saved.",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="2"
        assert "SYNTH" not in page.evaluate("(k)=>localStorage.getItem(k)",key)
        before_failure=page.evaluate("(k)=>localStorage.getItem(k)",key)
        page.evaluate("()=>{Storage.prototype.setItem=function(){throw new DOMException('Synthetic denied','QuotaExceededError')}}")
        page.locator("#raw").fill("SYNTH-C TEST-PIN")
        page.locator("#generate").click()
        page.get_by_text("Synthetic denied",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="2" and page.locator("#raw").input_value()=="SYNTH-C TEST-PIN"
        assert page.evaluate("(k)=>localStorage.getItem(k)",key)==before_failure
        print("Quota failure: original persisted state and unsaved input preserved.")
        page.reload()
        page.get_by_text("Workspace loaded.",exact=False).wait_for()
        peer=context.new_page()
        peer.goto(url+"/index.html")
        peer.get_by_text("Workspace loaded.",exact=False).wait_for()
        peer.get_by_role("button",name="Mark pending").click()
        peer.get_by_text("Status saved.",exact=True).wait_for()
        page.get_by_text("Workspace changed in another tab.",exact=False).wait_for()
        assert page.locator("#generate").is_disabled()
        peer.close()
        page.locator("#reload").click()
        page.get_by_text("Workspace loaded.",exact=False).wait_for()
        page.evaluate("(k)=>{localStorage.setItem(k,'broken')}",key)
        page.reload()
        page.get_by_text("Stored workspace is invalid.",exact=False).wait_for()
        assert page.locator("#generate").is_disabled()
        assert page.evaluate("(k)=>localStorage.getItem(k)",key)=="broken"
        upload(saved)
        page.locator("#preview").wait_for(state="visible")
        assert page.evaluate("(k)=>localStorage.getItem(k)",key)=="broken"
        page.locator("#replace").click()
        page.get_by_text("Replacement saved.",exact=True).wait_for()
        assert json.loads(page.evaluate("(k)=>localStorage.getItem(k)",key))==json.loads(saved)
        page.locator("#filter").select_option("pending")
        assert page.get_by_text("No matching records.",exact=True).is_visible()
        page.locator("#filter").select_option("all")
        page.get_by_role("button",name="Mark pending").click()
        page.get_by_text("Status saved.",exact=True).wait_for()
        page.get_by_role("button",name="Delete",exact=True).click()
        page.get_by_text("Record deleted.",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="0"
        page.locator("#raw").fill("SYNTH-D TEST-PIN")
        page.locator("#generate").click()
        page.get_by_text("1 record(s) saved;",exact=False).wait_for()
        page.locator("#clear-queue").click()
        assert page.get_by_role("button",name="Copy pair").is_disabled()
        assert page.locator("#total").inner_text()=="1"
        page.locator("#clear-history").click()
        page.get_by_text("History cleared.",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="0"
        print("Corrupt storage recovery, explicit restore, filter, delete and clear checks passed.")
        # Controlled local fixture: explicit invocation, fake approved location, no network.
        assert page.evaluate("""async()=>{const {fillManually,bookmarklet}=await import('./src/assist.mjs');if(!bookmarklet.startsWith('javascript:')||!decodeURIComponent(bookmarklet.slice(11)).includes('fillManually'))return false;const wrap=document.createElement('div');wrap.style.position='absolute';const a=document.createElement('input'),b=document.createElement('input');a.placeholder='Card Number';b.placeholder='Card PIN';wrap.append(a,b);document.body.append(wrap);let events=0;wrap.addEventListener('input',()=>events++);wrap.addEventListener('submit',()=>events++);const loc={origin:'https://www.anycard.ca',pathname:'/swap/loadcard',search:'',hash:''};const ok=fillManually(wrap,loc,()=> 'SYNTH-X TEST-PIN',()=>{});const result=ok&&a.value==='SYNTH-X'&&b.value==='TEST-PIN'&&events===0;wrap.remove();return result}""")
        page.locator("#raw").fill("SYNTH-E TEST-PIN")
        page.locator("#generate").click()
        page.get_by_text("1 record(s) saved;",exact=False).wait_for()
        page.locator("details summary").click()
        for width in (360,768,1280):
            page.set_viewport_size({"width":width,"height":800})
            for scheme in ("light","dark"):
                page.emulate_media(color_scheme=scheme,reduced_motion="reduce")
                overflow=page.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,offenders:[...document.querySelectorAll("main *")].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&(r.right>innerWidth+1||r.left< -1)}).slice(0,12).map(e=>({tag:e.tagName,id:e.id,cls:e.className,left:Math.round(e.getBoundingClientRect().left),right:Math.round(e.getBoundingClientRect().right)}))})""")
                assert overflow["scroll"]<=width and not overflow["offenders"],(width,scheme,overflow)
                page.locator("#raw").focus()
                page.keyboard.press("Tab")
                assert page.locator("#generate").evaluate("(e)=>e===document.activeElement")
                assert page.locator("#generate").evaluate("(e)=>getComputedStyle(e).outlineStyle!=='none'")
                assert page.locator("#generate").evaluate("(e)=>e.getBoundingClientRect().height>=44")
                ratios=page.evaluate("""()=>{const s=getComputedStyle(document.documentElement);const L=n=>{let h=s.getPropertyValue(n).trim().slice(1);if(h.length===3)h=[...h].map(x=>x+x).join('');const v=h.match(/../g).map(x=>parseInt(x,16)/255).map(x=>x<=0.04045?x/12.92:((x+0.055)/1.055)**2.4);return v[0]*0.2126+v[1]*0.7152+v[2]*0.0722};return [['--ink','--bg'],['--ink','--card'],['--ink','--soft'],['--muted','--bg'],['--muted','--card'],['--on','--primary'],['--primary','--card'],['--danger','--card'],['--danger','--bg'],['--line','--card'],['--line','--bg']].map(([a,b])=>{const x=L(a),y=L(b);return [a,b,(Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)]})}""")
                assert all(r[2]>=(3 if r[0]=="--line" else 4.5) for r in ratios), (scheme,ratios)
        print("Six viewport/theme combinations, semantic contrast, focus and target checks passed.")
        assert not errors,errors
        assert not external,external
        print("Chromium interaction, storage, import, conflict, helper, responsive/theme and keyboard smoke checks passed; no external requests.")
        browser.close()
finally: server.shutdown()
