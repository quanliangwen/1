"""2022-only training materialization. Does not read any validation data."""
import json
from collections import defaultdict
import numpy as np
from product_common import ROOT,archives,monthly,option_name,write_json
selection=json.loads((ROOT/'metadata/SELECTION_FROZEN.json').read_text())
options=[o for m in selection['markets'] for o in m['options']]
keymap={(o['origin'],o['dest'],o['carrier']):tuple(o['key']) for o in options};data=defaultdict(list);audits=[]
for info in archives('ontime_product',{2022}):
 df,audit=monthly(info);audits.append(audit)
 for key,g in df.loc[df.valid].groupby(['origin','dest','carrier'],sort=False):
  if key in keymap:data[keymap[key]].append(g[['date','delay']].to_numpy(dtype=np.int32))
 print('TRAIN POOL',audit['file'],flush=True)
folder=ROOT/'processed/train_pools';folder.mkdir(parents=True,exist_ok=False)
counts={}
for o in options:
 key=tuple(o['key']);arr=np.concatenate(data[key]);arr=arr[np.argsort(arr[:,0],kind='stable')]
 assert set(arr[:,0]//10000)=={2022};assert len(arr)==o['train_valid']>=600
 np.savez_compressed(folder/(option_name(key)+'.npz'),flight_date=arr[:,0],arr_delay_min=arr[:,1]);counts[option_name(key)]=len(arr)
write_json(ROOT/'metadata/TRAIN_POOLS.json',dict(status='PASS',years=[2022],options=counts,months=audits))
