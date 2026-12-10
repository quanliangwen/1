"""Freeze-dependent pool export. 2024 rows first become readable in this step."""
import json
from collections import defaultdict
import numpy as np
from product_common import ROOT, archives, monthly, option_name, write_json

def main():
    selection=json.loads((ROOT/'metadata/SELECTION_FROZEN.json').read_text(encoding='utf-8'))
    options=[o for market in selection['markets'] for o in market['options']]
    keymap={(o['origin'],o['dest'],o['carrier']):tuple(o['key']) for o in options}
    report=dict(status='RUNNING',training_years=[2022,2023],holdout_years=[2024],options={},months={})
    for period,years in [('train',{2022,2023}),('holdout',{2024})]:
        data=defaultdict(list);audits=[]
        for info in archives('ontime_product',years):
            df,audit=monthly(info);audits.append(audit)
            for key,g in df.loc[df.valid].groupby(['origin','dest','carrier'],sort=False):
                if key in keymap:
                    data[keymap[key]].append(g[['date','delay']].to_numpy(dtype=np.int32))
            print('POOL',period,audit['file'],audit['valid'],flush=True)
        folder=ROOT/'processed'/f'{period}_pools';folder.mkdir(parents=True,exist_ok=True)
        for o in options:
            key=tuple(o['key']);arr=np.concatenate(data[key]) if data[key] else np.empty((0,2),np.int32)
            arr=arr[np.argsort(arr[:,0],kind='stable')]
            if len(arr):assert set(arr[:,0]//10000)<=years
            if period=='train':assert len(arr)==o['train_valid']>=600
            np.savez_compressed(folder/(option_name(key)+'.npz'),flight_date=arr[:,0],arr_delay_min=arr[:,1])
            report['options'].setdefault(option_name(key),{})[period+'_valid']=len(arr)
        report['months'][period]=audits
    counts=[x['holdout_valid'] for x in report['options'].values()]
    report.update(status='PASS',holdout_min=int(min(counts)),holdout_median=float(np.median(counts)),
                  holdout_max=int(max(counts)),holdout_under_200=[k for k,v in report['options'].items() if v['holdout_valid']<200],
                  policy='No options changed in response to holdout counts')
    write_json(ROOT/'metadata/STEP2_POOLS_AND_HOLDOUT.json',report)
    print('POOLS COMPLETE',report['holdout_min'],report['holdout_median'],report['holdout_max'],flush=True)

if __name__=='__main__':main()
