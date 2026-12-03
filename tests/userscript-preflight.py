from pathlib import Path
import hashlib
import re
import subprocess
root=Path(__file__).resolve().parents[1]
p=root/"userscript/anycard-next.user.js"
src=p.read_text()
subprocess.run(["node","--check",str(p)],check=True)
meta=src.split("// ==/UserScript==")[0]
def values(k): return re.findall(r"^// @"+k+r"\s+(.+)$",meta,re.M)
assert values("match")==["https://www.anycard.ca/swap/loadcard"]
assert values("grant")==["GM_registerMenuCommand"]
assert values("sandbox")==["DOM"]
assert values("downloadURL")==["none"] and values("updateURL")==["none"]
assert "// @noframes" in meta
assert not re.search(r"^// @(?:require|resource|connect|include)\b",meta,re.M)
assert not re.search(r"\b(?:fetch|XMLHttpRequest|GM_xmlhttpRequest|unsafeWindow|GM_setValue|GM_getValue|localStorage|sessionStorage)\b",src)
assert not re.search(r"\.innerHTML\s*=|\.submit\(|\.requestSubmit\(|\.click\(|\.readText\(",src)
print("ARTIFACT_SHA256",hashlib.sha256(p.read_bytes()).hexdigest())
print("Metadata, syntax, permissions and disabled runtime boundaries verified.")
