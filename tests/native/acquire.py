import hashlib, io, json, pathlib, struct, subprocess, tempfile, urllib.request, urllib.parse, zipfile, sys, stat
URL = 'https://clients2.google.com/service/update2/crx?response=redirect&prodversion=159.0.8154.6&acceptformat=crx3&x=id%3Ddhdgffkkebhmkfjojejmpbldmpobfkfo%26uc'
EXPECTED_ID = 'dhdgffkkebhmkfjojejmpbldmpobfkfo'
EXPECTED_VERSION = '5.5.1'
MAX = 12 * 1024 * 1024
class OfficialOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        print('REDIRECT_HOST',u.hostname,flush=True)
        allowed=(u.hostname in ('www.tampermonkey.net','tampermonkey.net') or
                 (u.hostname=='clients2.google.com' and u.path=='/service/update2/crx') or
                 (u.hostname=='clients2.googleusercontent.com' and u.path.startswith('/crx/blobs/')))
        if u.scheme != 'https' or not allowed or u.username or u.password or u.port not in (None,443):
            raise ValueError('Non-vendor redirect rejected')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
with urllib.request.build_opener(OfficialOnly()).open(URL, timeout=30) as r:
    data=r.read(MAX+1)
assert 12 <= len(data) <= MAX, 'Package size outside bound'
print('CRX_BYTES',len(data),'CRX_SHA256',hashlib.sha256(data).hexdigest(),flush=True)
assert hashlib.sha256(data).hexdigest()=='b5167937817e636adeba462ed9bf9b32ff01c2888f78a9afc6aa4f8e655fe872','Package digest changed; stop'
magic,version,n=struct.unpack_from('<4sII',data)
assert magic==b'Cr24' and version==3 and 0<n<=1024*1024 and 12+n<len(data), 'Not a bounded CRX3'
def varint(b,i):
    v=0
    for shift in range(0,70,7):
        if i>=len(b): raise ValueError('Truncated protobuf')
        x=b[i];i+=1;v|=(x&127)<<shift
        if x<128:return v,i
    raise ValueError('Overlong protobuf')
def fields(b):
    i=0
    while i<len(b):
        tag,i=varint(b,i);num,wire=tag>>3,tag&7
        if not num:raise ValueError('Invalid field')
        if wire==2:
            size,i=varint(b,i)
            if size>len(b)-i:raise ValueError('Truncated field')
            yield num,b[i:i+size];i+=size
        elif wire==0:
            _,i=varint(b,i)
        elif wire in (1,5):
            i+=8 if wire==1 else 4
            if i>len(b):raise ValueError('Truncated fixed field')
        else:raise ValueError('Unsupported wire type')
def one(b,k):
    vals=[v for n,v in fields(b) if n==k]
    if len(vals)!=1:raise ValueError('Expected unique field')
    return vals[0]
head=data[12:12+n]; archive=data[12+n:]
signed=one(head,10000); crxid=one(signed,1)
assert len(crxid)==16
extension_id=''.join(chr(97+int(h,16)) for h in crxid.hex())
print('CRX_ID',extension_id,flush=True)
assert extension_id==EXPECTED_ID,'CRX ID differs from official Chrome listing'
payload=b'CRX3 SignedData\x00'+struct.pack('<I',len(signed))+signed+archive
verified=False
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td)
    (p/'payload').write_bytes(payload)
    for kind,proof in fields(head):
        if kind not in (2,3):continue
        pub,sig=one(proof,1),one(proof,2)
        if hashlib.sha256(pub).digest()[:16]!=crxid:continue
        (p/'key.der').write_bytes(pub);(p/'sig').write_bytes(sig)
        key=subprocess.run(['openssl','pkey','-pubin','-inform','DER','-in',str(p/'key.der'),'-out',str(p/'key.pem')],capture_output=True)
        if key.returncode:continue
        check=subprocess.run(['openssl','dgst','-sha256','-verify',str(p/'key.pem'),'-signature',str(p/'sig'),str(p/'payload')],capture_output=True)
        if check.returncode==0:verified=True;break
assert verified,'No valid signature from extension-ID-matching key'
print('CRX_ID_KEY_SIGNATURE_VERIFIED',flush=True)
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    infos=[i for i in z.infolist() if i.filename=='manifest.json']
    assert len(infos)==1 and infos[0].file_size<=131072, 'Manifest unavailable or oversized'
    m=json.loads(z.read(infos[0]))
    print('MANIFEST',json.dumps({k:m.get(k) for k in ('manifest_version','version','permissions','optional_permissions','host_permissions','optional_host_permissions')},sort_keys=True),flush=True)
    assert m.get('manifest_version')==3 and m.get('version')==EXPECTED_VERSION,'Package differs from reviewed store version'
    target=pathlib.Path(sys.argv[1]).resolve()
    target.mkdir(mode=0o755,exist_ok=False)
    assert len(z.infolist())<=5000 and sum(i.file_size for i in z.infolist())<=64*1024*1024
    names=set()
    for info in z.infolist():
        rel=pathlib.PurePosixPath(info.filename)
        assert not rel.is_absolute() and '..' not in rel.parts and '\\' not in info.filename
        assert not stat.S_ISLNK(info.external_attr>>16) and info.filename not in names
        names.add(info.filename)
        dest=target.joinpath(*rel.parts)
        assert dest.resolve().is_relative_to(target)
        if info.is_dir():dest.mkdir(parents=True,exist_ok=True)
        else:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as f:f.write(z.read(info))
print('PINNED_PACKAGE_EXTRACTED_WITHOUT_EXECUTION',flush=True)
