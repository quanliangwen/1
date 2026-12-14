from extract import *
import xml.etree.ElementTree as et
def get_digest(buf,etag):
    if '-' not in etag:return 'md5' if hashlib.md5(buf).hexdigest()==etag else 'unverified'
    count=int(etag.split('-')[1])
    for m in [8,16,5,6,7,9,10,12,15,20,24,32,40,50,60,64,80,100,17179870]:
        for k in [1048576,1000000]:
            size=m*k if m<1000 else m
            if (len(buf)+size-1)//size!=count:continue
            if hashlib.md5(b''.join(hashlib.md5(buf[i:i+size]).digest() for i in range(0,len(buf),size))).hexdigest()==etag.split('-')[0]:return 'multipart'+str(size)
    return 'unverified'
def audit(index,n):
    data=load(n)
    raw=Path('snap',f'{n}.json').read_bytes()
    assert len(raw)==index[n][0]==data['bytes'] and hashlib.sha256(raw).hexdigest()==data['sha256']
    test=get_digest(raw,index[n][1])
    # only the serviceability part containing nodes and links
    b=raw.split(b'"users":',1)[0]
    actual=json.loads(b.rstrip()[:-1]+b'}}}')
    links=actual['fetch_data']['dz_serviceability']['links']
    attrs={k:[v.get('link_flags',0),v.get('desired_status',''),v.get('link_topologies',[])] for k,v in links.items() if k in data['links']}
    assert len(attrs)==len(data['links'])
    Path('verify',f'{n}.json').write_text(json.dumps(dict(test=test,attrs=attrs,etag=index[n][1])))
    print(n,test,flush=True)
if __name__=='__main__':
    index={int(x.findtext('{*}Key').split('-')[2]):(int(x.findtext('{*}Size')),x.findtext('{*}ETag').strip('"')) for x in et.parse('s3index').findall('{*}Contents')}
    Path('verify').mkdir(exist_ok=True)
    while True:
        for n in sorted(index):
            if Path('data',str(n)+'.z').exists() and (not Path('verify',f'{n}.json').exists() or json.loads(Path('verify',f'{n}.json').read_text())['test']=='unverified'): audit(index,n)
        if len(list(Path('verify').glob('*.json')))>=198 or '--watch' not in sys.argv:break
        time.sleep(7)
