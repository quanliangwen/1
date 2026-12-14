"""Verify all 198 source checksums and cross-check derived tables before releasing."""
from report7 import *
import shutil
def table(fn):
    return list(csv.DictReader((dest/fn).open(encoding='utf-8-sig')))
def run():
    audit=json.loads((dest/'audit.json').read_bytes())
    assert audit['epochs']==198 and audit['bytes']==19192048416
    epochs=table('epochs.csv')
    assert [int(row['epoch']) for row in epochs]==list(range(31,229))
    assert all(x['integrity']!='unverified' for x in epochs)
    cases=table('all_cases.csv')
    assert min(int(x['windows']) for x in cases)>0
    prices=table('price_keys.csv')
    assert len(prices)==198
    assert all(not x['link_cost_fields'] and int(x['active_link_matches'])==0 for x in prices)
    paths=table('paths.csv')
    chk=table('rtt_checks.csv')
    assert len(chk)==len(paths)
    by={(x['scheme'],x['item']):x for x in chk}
    for x in paths:
        it='c'+x['stage']+'_i'+x['option']+'_us'
        y=by[x['scheme'],it]
        assert (x['epoch'],x['windows'],x['positive_rtt'],x['missing'])==(y['epoch'],y['windows'],y['valid'],y['lost'])
        assert x['cost']==''
    for x in table('frontier.csv'):
        assert sum(v['scheme']==x['scheme'] for v in paths)==int(x['items'])
    root=dest/'replicate';root.mkdir(exist_ok=True)
    for src in 's3index get7.py extract.py checks7.py graph7.py scan7.py all7.py loose7.py wide7.py transport7.py wan7.py stable7.py report7.py rtt7.py proof7.py coverage7.py prices7.py topo7.py readme7.py finalize7.py'.split():
        shutil.copyfile(src,root/src)
    print('audit passed',len(epochs),len(cases),len(paths),len(table('quotes.csv')))
    files=[f for f in sorted(dest.rglob('*')) if f.is_file() and f.name!='SHA256SUMS']
    (dest/'SHA256SUMS').write_bytes(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(dest).as_posix()+'\n' for f in files).encode())
if __name__=='__main__':run()
