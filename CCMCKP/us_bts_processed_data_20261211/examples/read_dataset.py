from pathlib import Path
import pickle,json
import numpy as np
root=Path(__file__).resolve().parents[1]
b=root/'processed/benchmarks/BTS_10_VARN_500_'
groups=pickle.loads((b/'node_to_factor.pkl').read_bytes())
cost=np.loadtxt(b/'cost.txt')
sample=np.loadtxt(b/'0_sample.txt',dtype=np.int32)
future=np.loadtxt(root/'processed/holdout'/b.name/'0_holdout.txt',dtype=np.int32)
meta=json.loads((b/'instance_meta.json').read_text())
print('classes',len(groups),'options',len(cost),'first-class ids',groups[0])
print('factor0 key',meta['options'][0]['key'],'cost USD',cost[0])
print('training sample',sample.shape,'future sample',future.shape)
key='_'.join(map(str,meta['options'][0]['key']))
pool=np.load(root/'processed/train_pools'/(key+'.npz'),allow_pickle=False)
print('full training pool',len(pool['flight_date']),'NPZ columns',pool.files)
