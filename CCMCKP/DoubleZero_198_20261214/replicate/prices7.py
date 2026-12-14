"""Test the actual join key of metro_prices without treating any unidentified price as zero."""
from report7 import *
import mmap
def examine(n):
    d=load(n)
    mp={}
    if 'metro_prices' in d['datafields']:
        with Path(f'snap/{n}.json').open('rb') as file:
            with mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ) as m:
                key=b'"metro_prices":'
                start=m.rfind(key)
                assert start>0
                start+=len(key)
                mp=json.JSONDecoder().raw_decode(m[start:start+16384].decode().lstrip())[0] or {}
    lp={k for k in d['fields'] if re.search('cost|price|rental|charge|fee',k,re.I)}
    return dict(epoch=n,metro_prices_in_snapshot=int('metro_prices' in d['datafields']),keys=len(mp),
        exchange_matches=len(set(mp)&set(d['cities'])),active_link_matches=len(set(mp)&set(d['links'])),
        link_cost_fields='|'.join(sorted(lp)),metro_value_set='|'.join(map(str,sorted(set(mp.values())))))
if __name__=='__main__':
    rows=[examine(n) for n in range(31,229)]
    write('price_keys.csv',rows)
    print({k:sum(x[k] for x in rows) for k in ('metro_prices_in_snapshot','keys','exchange_matches','active_link_matches')},set(x['link_cost_fields'] for x in rows))
