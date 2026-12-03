from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
script=(root/"userscript/anycard-next.user.js").read_text()
url="https://www.anycard.ca/swap/loadcard"
fixture='<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><form><input placeholder="Card Number"><input placeholder="Card PIN"><button>Submit</button></form><script>window.submissions=0;document.querySelector("form").addEventListener("submit",e=>{e.preventDefault();window.submissions++})</script></body></html>'
with sync_playwright() as p:
    b=p.chromium.launch(args=["--host-resolver-rules=MAP * ~NOTFOUND","--disable-background-networking"])
    print("CHROMIUM",b.version)
    ctx=b.new_context(service_workers="block")
    seen=[]
    def route(r):
        if r.request.is_navigation_request() and r.request.url in (url,url+"?blocked=1","https://example.invalid/"):
            r.fulfill(status=200,content_type="text/html",body=fixture)
        else:
            seen.append(r.request.url);r.abort()
    ctx.route("**/*",route)
    # Exact artifact, test-only GM menu shim. Capture closed root in harness only; not a native isolation test.
    ctx.add_init_script("""(()=>{const original=Element.prototype.attachShadow;Element.prototype.attachShadow=function(o){const root=original.call(this,o);if(this.id==='acn-userscript-candidate')window.__fixtureRoot=root;return root};window.GM_registerMenuCommand=(name,fn)=>{window.__fixtureMenu=fn}}"""+")();\n"+script)
    page=ctx.new_page()
    page.on("dialog",lambda d:d.accept())
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("https://example.invalid/")
    assert page.evaluate("typeof window.__fixtureMenu")== "undefined"
    page.goto(url+"?blocked=1")
    assert page.evaluate("typeof window.__fixtureMenu")== "undefined"
    page.goto(url)
    assert page.evaluate("typeof window.__fixtureMenu")== "function"
    assert page.locator("#acn-userscript-candidate").count()==0
    page.evaluate("()=>window.__fixtureMenu()")
    page.evaluate("()=>window.__fixtureMenu()")
    assert page.locator("#acn-userscript-candidate").count()==1
    def click(label):
        # Real trusted pointer input, not synthetic dispatch. Closed-root query is harness-only.
        xy=page.evaluate("""label=>{const e=[...window.__fixtureRoot.querySelectorAll('button')].find(x=>x.textContent===label);e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}""",label)
        page.mouse.click(*xy)
    def summary(): return page.evaluate("()=>window.__fixtureRoot.querySelector('#summary').textContent")
    page.evaluate("()=>[...window.__fixtureRoot.querySelectorAll('button')].find(e=>e.textContent==='Add anonymous record').click()")
    assert summary().startswith("0 total")
    click("Add anonymous record")
    assert summary().startswith("1 total")
    click("Mark processed")
    assert "1 processed" in summary()
    click("Mark pending")
    assert "1 pending" in summary()
    click("Show metadata backup")
    assert page.evaluate("()=>JSON.parse(window.__fixtureRoot.querySelector('textarea').value).records.length")==1
    assert page.evaluate("()=>Object.keys(JSON.parse(window.__fixtureRoot.querySelector('textarea').value).records[0]).sort().join(',')")=="createdAt,id,processedAt,status"
    for width in (360,768,1280):
        page.set_viewport_size({"width":width,"height":800})
        for scheme in ("light","dark"):
            page.emulate_media(color_scheme=scheme,reduced_motion="reduce")
            assert page.evaluate("""()=>{const h=document.querySelector('#acn-userscript-candidate').getBoundingClientRect(),r=window.__fixtureRoot.querySelector('section');return h.left>=0&&h.right<=innerWidth&&r.scrollWidth<=r.clientWidth+1}"""),(width,scheme)
            assert page.evaluate("()=>[...window.__fixtureRoot.querySelectorAll('button')].every(e=>e.getBoundingClientRect().height>=44)")
    assert page.locator('input[placeholder="Card Number"]').input_value()==""
    assert page.locator('input[placeholder="Card PIN"]').input_value()==""
    assert page.evaluate("window.submissions")==0
    click("Delete")
    assert summary().startswith("0 total")
    click("Add anonymous record")
    click("Clear session")
    assert summary().startswith("0 total")
    click("Close")
    assert page.locator("#acn-userscript-candidate").count()==0
    page.reload()
    assert page.locator("#acn-userscript-candidate").count()==0
    assert not errors,errors
    assert not seen,seen
    print("Exact artifact, mocked menu, intercepted fixture: scope, deliberate activation, trusted controls, session lifecycle, metadata backup, six viewport/theme combinations; no provider field changes or outbound requests.")
    print("Actual Tampermonkey isolation, storage concurrency and native acceptance NOT TESTED.")
    ctx.close();b.close()
