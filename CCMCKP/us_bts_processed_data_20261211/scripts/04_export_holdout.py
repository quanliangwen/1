"""Export holdout text after all training-only thresholds have been frozen."""
import json
import numpy as np
from product_common import ROOT,option_name,write_json

def main():
    assert json.loads((ROOT/'metadata/STEP3_SLA_EXACT.json').read_text())['status']=='PASS'
    counts={}
    for folder in sorted((ROOT/'processed/benchmarks').glob('BTS_*')):
        meta=json.loads((folder/'instance_meta.json').read_text())
        target=ROOT/'processed/holdout'/folder.name;target.mkdir(parents=True,exist_ok=True)
        for option in meta['options']:
            pool=np.load(ROOT/'processed/holdout_pools'/(option_name(option['key'])+'.npz'))
            assert len(pool['flight_date']) and (pool['flight_date']//10000==2024).all()
            assert np.all(np.diff(pool['flight_date'])>=0)
            data=pool['arr_delay_min'];fid=option['factor_id']
            (target/f'{fid}_holdout.txt').write_text(''.join(f'{int(v)}\n' for v in data),encoding='ascii',newline='\n')
            counts[f'{folder.name}/{fid}']=len(data)
    write_json(ROOT/'metadata/HOLDOUT_EXPORT.json',dict(status='PASS',counts=counts,
               location='processed/holdout',not_available_to_solver=True))
    print('EXPORTED physically isolated holdout text',len(counts),'option-instance mappings')

if __name__=='__main__':main()
