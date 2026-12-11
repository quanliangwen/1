"""Read-only, pinned source acquisition. Never print source configuration objects."""
from pathlib import Path, PurePosixPath
from concurrent.futures import ThreadPoolExecutor
import io, zipfile, json, hashlib, time, threading
from curl_cffi import requests

W = Path(__file__).resolve().parents[1]
for name in ['raw/sebs', 'raw/sebs_flow', 'metadata', 'stage']:
    (W / name).mkdir(parents=True, exist_ok=True)
sha = lambda b: hashlib.sha256(b).hexdigest()
lock = threading.Lock()
def say(*args):
    with lock: print(*args, flush=True)
def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
def get_bytes(url, headers=None, limit=250_000_000):
    for attempt in range(4):
        try:
            r = requests.get(url, headers=headers or {}, impersonate='chrome', stream=True, timeout=90)
            if r.status_code not in (200, 206):
                code = r.status_code; r.close(); raise RuntimeError('HTTP ' + str(code))
            if headers and 'Range' in headers:
                assert r.status_code == 206, 'Server ignored bounded byte-range request'
                begin = int(headers['Range'].split('=')[1].split('-')[0])
                assert r.headers.get('Content-Range', '').startswith('bytes ' + str(begin) + '-')
            chunks = []; count = 0
            for b in r.iter_content(1 << 20):
                count += len(b)
                if count > limit: r.close(); raise RuntimeError('Download exceeded limit')
                chunks.append(b)
            r.close(); return b''.join(chunks)
        except Exception:
            if attempt == 3: raise
            time.sleep(2)
def target(root, rel):
    pp = PurePosixPath(rel)
    assert not pp.is_absolute() and '..' not in pp.parts
    out = root.joinpath(*pp.parts)
    assert out.resolve().is_relative_to(root.resolve())
    out.parent.mkdir(parents=True, exist_ok=True)
    return out

class RemoteZip(io.RawIOBase):
    def __init__(self, url, size):
        self.url=url; self.size=size; self.pos=0; self.cache=[]; self.network=0
    def seek(self, n, whence=0):
        self.pos = n if whence==0 else self.pos+n if whence==1 else self.size+n
        return self.pos
    def tell(self): return self.pos
    def seekable(self): return True
    def readable(self): return True
    def fetch(self, a, b):
        data=get_bytes(self.url, {'Range':f'bytes={a}-{b}'}, limit=b-a+1)
        assert len(data)==b-a+1
        self.cache.append((a,data)); self.network+=len(data)
        return data
    def read(self,n=-1):
        if n<0:n=self.size-self.pos
        n=min(n,self.size-self.pos)
        if n==0:return b''
        a=self.pos
        for start, data in self.cache:
            if start<=a and a+n<=start+len(data):
                self.pos+=n; return data[a-start:a-start+n]
        assert n<32_000_000
        data=self.fetch(a,min(self.size-1,a+max(n,65536)-1));self.pos+=n
        return data[:n]

def fetch_sebs():
    url='https://zenodo.org/records/5357597/files/artifact.zip?download=1'
    stream=RemoteZip(url,3740144966)
    z=zipfile.ZipFile(stream)
    infos=z.infolist()
    index=[dict(path=x.filename,bytes=x.file_size,zip_bytes=x.compress_size,crc32=f'{x.CRC:08x}',offset=x.header_offset) for x in infos]
    save_json(W/'metadata/SEBS_ZIP_INDEX.json',index)
    selected=[x for x in infos if not x.is_dir() and (
        x.filename.startswith('data/performance/') or
        (x.filename.startswith(('analysis/','experiments/')) and x.file_size<200_000 and x.filename.endswith(('.py','.sh','.md','.json'))) or
        x.filename=='README.md')]
    needed=[]
    for x in selected:
        p=target(W/'raw/sebs',x.filename)
        if not p.exists() or p.stat().st_size!=x.file_size: needed.append(x)
    ranges=[]
    for x in sorted(needed,key=lambda x:x.header_offset):
        a=x.header_offset;b=a+30+len(x.filename.encode('utf-8'))+65536+x.compress_size
        b=min(stream.size-1,b)
        if ranges and a<=ranges[-1][1]+65536 and b-ranges[-1][0]<16_000_000:
            ranges[-1]=(ranges[-1][0],max(b,ranges[-1][1]))
        else:ranges.append((a,b))
    say('SEBS selected members',len(selected),'uncompressed MB',round(sum(x.file_size for x in selected)/1e6,1),'network ranges',len(ranges))
    for i,(a,b) in enumerate(ranges):
        stream.fetch(a,b)
        say('SEBS range',i+1,'/',len(ranges),'received MB',round(stream.network/1e6,1))
    receipts=[]
    for x in selected:
        p=target(W/'raw/sebs',x.filename)
        if x in needed:
            data=z.read(x) # zipfile validates the member CRC32
            assert len(data)==x.file_size
            p.write_bytes(data)
        data=p.read_bytes()
        import zlib
        assert zlib.crc32(data)==x.CRC
        receipts.append(dict(path=x.filename,bytes=len(data),sha256=sha(data),crc32=f'{x.CRC:08x}'))
    out=dict(source='SeBS Middleware 2021 artifact v2',url=url,archive_size=stream.size,
             archive_published_md5='d281625f001a3693ef13ee3983658e7f',
             archive_full_download=False,full_archive_md5_verified=False,
             acquisition='HTTP byte ranges; original ZIP member CRC32 and member SHA256 verified',
             network_bytes=stream.network,members=receipts)
    save_json(W/'metadata/SEBS_SOURCE_MANIFEST.json',out)
    say('SEBS COMPLETE',len(receipts))

def fetch_flow():
    repo='spcl/sebs-flow-artifact'
    commit='b3f0be1d29532ef7942562f5f3f198cddc5cfd6a'
    url='https://codeload.github.com/'+repo+'/zip/'+commit
    archive=W/'raw/sebs-flow-source.zip'
    old=W/'metadata/SEBS_FLOW_SOURCE_MANIFEST.json'
    if old.exists() and json.loads(old.read_text())['commit']==commit and archive.exists():
        data=archive.read_bytes()
    else:
        say('SEBS-FLOW downloading pinned archive',commit)
        data=get_bytes(url)
        archive.write_bytes(data)
    z=zipfile.ZipFile(io.BytesIO(data)); receipts=[]
    for x in z.infolist():
        if x.is_dir():continue
        rel='/'.join(PurePosixPath(x.filename).parts[1:])
        p=target(W/'raw/sebs_flow',rel); body=z.read(x);p.write_bytes(body)
        receipts.append(dict(path=rel,bytes=len(body),sha256=sha(body),crc32=f'{x.CRC:08x}'))
    save_json(W/'metadata/SEBS_FLOW_SOURCE_MANIFEST.json',dict(source=repo,commit=commit,url=url,
        archive_bytes=len(data),archive_sha256=sha(data),members=receipts))
    say('SEBS-FLOW COMPLETE',len(receipts),'archive MB',round(len(data)/1e6,1))

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[pool.submit(fetch_sebs),pool.submit(fetch_flow)]
        for job in jobs:job.result()
    say('ALL SOURCES VERIFIED')
