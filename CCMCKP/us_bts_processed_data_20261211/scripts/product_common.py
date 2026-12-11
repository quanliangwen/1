"""Read official BTS alternative products, never infer reporting carrier as marketing.

The TD export has 71 fields: marketing carrier/flight in 0/1; actual operating
carrier/flight in 4/5; origin/destination/date in 6/7/8. Indices 16/17 are
OAG-minus-CRS time differences, NOT cancellation/diversion indicators.
Cancellation is the reported W code (29), diversion is reported AF (38).
"""
from pathlib import Path
from collections import Counter
import hashlib, json, re, zipfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261210

def write_json(path, obj, exclusive=False):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x' if exclusive else 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False); f.write('\n')

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8<<20),b''): h.update(b)
    return h.hexdigest()

def frozen():
    p=ROOT/'metadata/RAW_PRODUCT_SHA256SUMS.json'
    j=json.loads(p.read_text(encoding='utf-8'))
    assert len(j['files'])==44 and j['status']=='PASS_ARCHIVE_INTEGRITY_ONLY'
    return j

def archives(kind, years):
    return sorted((v for v in frozen()['files'].values() if v['kind']==kind and v['year'] in years),
                  key=lambda v:(v['year'],v['period']))

def ascii_lines(info):
    with zipfile.ZipFile(ROOT/info['path']) as z:
        members=[n for n in z.namelist() if n.lower().endswith('.asc')]
        assert len(members)==1
        with z.open(members[0]) as f:
            for b in f: yield b.decode('ascii').rstrip('\r\n').split('|')

def monthly(info):
    """All records, cleaned and deterministically deduplicated within a month."""
    indices=[0,1,4,5,6,7,8,11,12,15,21,29,38,69,70]
    names=['carrier','flight','op_carrier','op_flight','origin','dest','date','crs_dep',
           'actual_dep','actual_arr','arr_delay','cancel_code','div_landings','form','last_flag']
    with zipfile.ZipFile(ROOT/info['path']) as z:
        member=next(n for n in z.namelist() if n.lower().endswith('.asc'))
        with z.open(member) as f:
            df=pd.read_csv(f,sep='|',header=None,usecols=indices,dtype=str,keep_default_na=False)
    df.columns=names
    raw_rows=len(df)
    df['date']=pd.to_numeric(df['date'],errors='raise').astype(np.int32)
    assert ((df.date//10000)==info['year']).all()
    assert (((df.date//100)%100)==info['period']).all()
    assert set(df.cancel_code.unique()) <= {'','A','B','C','D'}
    div=pd.to_numeric(df.div_landings,errors='raise').astype(np.int16)
    assert set(div.unique()) <= {0,1,2,3,4,5,9}
    df['cancelled']=((df.cancel_code!='') | (div==9)).astype(np.int8)
    df['diverted']=div.between(1,5).astype(np.int8)
    delay=pd.to_numeric(df.arr_delay.replace('',np.nan),errors='raise')
    finite=np.isfinite(delay)
    assert np.equal(delay[finite],np.floor(delay[finite])).all()
    df['valid']=(df.cancelled==0)&(df.diverted==0)&finite
    df['delay']=delay.where(finite,0).clip(lower=0).fillna(0).astype(np.int32)
    # Canonical numeric keys avoid differences caused by zero-padding.
    numeric={col:pd.to_numeric(df[col],errors='raise') for col in ['flight','crs_dep']}
    key_valid=np.logical_and.reduce([np.isfinite(v)&(v==np.floor(v)) for v in numeric.values()])
    invalid_key_rows=int((~key_valid).sum())
    df=df.loc[key_valid].copy()
    for col,value in numeric.items():df[col]=value.loc[key_valid].astype(np.int32)
    key=['date','carrier','flight','origin','dest','crs_dep']
    df['_row']=np.arange(len(df))
    before=len(df)
    # Retain first valid arrival when the same planned flight was reported twice.
    df=df.sort_values(['valid','_row'],ascending=[False,True],kind='stable').drop_duplicates(key)
    df=df.sort_values('_row',kind='stable')
    audit=dict(file=Path(info['path']).name,raw_rows=raw_rows,invalid_key_rows=invalid_key_rows,deduplicated_rows=len(df),
               duplicates=before-len(df),valid=int(df.valid.sum()),cancelled=int(df.cancelled.sum()),
               diverted=int(df.diverted.sum()),fly_return_cancelled=int((div==9).sum()),
               missing_arrival_delay=int((~finite).sum()),forms=df.form.value_counts().to_dict())
    return df,audit

def histogram_stats(hist):
    vals=np.asarray(sorted(hist),dtype=np.float64)
    cnt=np.asarray([hist[int(v)] for v in vals],dtype=np.float64)
    n=int(cnt.sum()); mean=float(vals@cnt/n)
    var=float(((vals-mean)**2)@cnt/max(1,n-1)); std=var**.5
    p99=int(vals[np.searchsorted(np.cumsum(cnt),(99*n+99)//100)])
    skew=float((((vals-mean)**3)@cnt/n)/(std**3)) if std else 0.0
    return dict(train_valid=n,train_mean=mean,train_std=std,train_p99=p99,train_skewness=skew)

def option_name(key): return '_'.join(map(str,key))
