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
        page.evaluate("Storage.prototype.setItem=function(){throw new DOMException('Synthetic denied','QuotaExceededError')}")
        page.locator("#raw").fill("SYNTH-C TEST-PIN")
        page.locator("#generate").click()
        page.get_by_text("Synthetic denied",exact=True).wait_for()
        assert page.locator("#total").inner_text()=="2" and page.locator("#raw").input_value()=="SYNTH-C TEST-PIN"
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
        # Controlled local fixture: explicit invocation, fake approved location, no network.
        assert page.evaluate("""async()=>{const {fillManually,bookmarklet}=await import('./src/assist.mjs');if(!bookmarklet.startsWith('javascript:')||!decodeURIComponent(bookmarklet.slice(11)).includes('fillManually'))return false;const wrap=document.createElement('div');wrap.style.position='absolute';const a=document.createElement('input'),b=document.createElement('input');a.placeholder='Card Number';b.placeholder='Card PIN';wrap.append(a,b);document.body.append(wrap);let events=0;wrap.addEventListener('input',()=>events++);wrap.addEventListener('submit',()=>events++);const loc={origin:'https://www.anycard.ca',pathname:'/swap/loadcard',search:'',hash:''};const ok=fillManually(wrap,loc,()=> 'SYNTH-X TEST-PIN',()=>{});const result=ok&&a.value==='SYNTH-X'&&b.value==='TEST-PIN'&&events===0;wrap.remove();return result}""")
        for width in (360,768,1280):
            page.set_viewport_size({"width":width,"height":800})
            for scheme in ("light","dark"):
                page.emulate_media(color_scheme=scheme,reduced_motion="reduce")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),(width,scheme)
                page.keyboard.press("Tab")
                assert page.evaluate("document.activeElement !== document.body")
        assert not errors,errors
        assert not external,external
        print("Chromium interaction, storage, import, conflict, helper, responsive/theme and keyboard smoke checks passed; no external requests.")
        browser.close()
finally: server.shutdown()
