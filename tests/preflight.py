from pathlib import Path
import re, subprocess
from html.parser import HTMLParser
root=Path(__file__).resolve().parents[1]
for p in sorted(root.glob("src/*.mjs"))+sorted(root.glob("tests/*.mjs")):
    subprocess.run(["node","--check",str(p)],check=True)
class Scan(HTMLParser):
    def __init__(self): super().__init__(); self.ids=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a:
            assert a["id"] not in self.ids
            self.ids.add(a["id"])
        if tag in ("script","link"):
            value=a.get("src",a.get("href",""))
            assert value.startswith("./") and (root/value).is_file()
s=Scan();s.feed((root/"index.html").read_text())
app=(root/"src/app.mjs").read_text()
assert set(re.findall(r"\$\('([^']+)'\)",app)) <= s.ids
for p in (root/"src").glob("*.mjs"):
    source=p.read_text()
    for ref in re.findall(r"from ['\"]([^'\"]+)['\"]",source):
        assert ref.startswith("./") and (p.parent/ref).is_file()
    assert not re.search(r"\.innerHTML\s*=|\.insertAdjacentHTML\(|\.submit\(|\.requestSubmit\(|\.readText\(|\bfetch\(",source)
assert "0.1.0" in (root/"src/domain.mjs").read_text() and "v0.1.0" in (root/"index.html").read_text()
print("Structural, module, UI ID and restricted source preflight passed.")
