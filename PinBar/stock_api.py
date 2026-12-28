"""Check one stock against Tushare legacy K-line data. Requires no Pro credentials."""
from pathlib import Path
import pandas as pd
import tushare as ts
from tushare.stock import cons
from unittest.mock import patch
from contextlib import nullcontext
import sys

def get_quotes(code,start,end):
    def append(frame,other,ignore_index=False):
        return pd.concat([frame,other],ignore_index=ignore_index)
    compat=patch.object(pd.DataFrame,'append',append,create=True) if not hasattr(pd.DataFrame,'append') else nullcontext()
    with compat,patch.dict(cons.P_TYPE,{'http':'https://'}):
        q=ts.get_k_data(code[:6],start=start,end=end,autype=None,retry_count=3)
    if q.empty: raise RuntimeError('No K-line data')
    q=q.drop_duplicates()
    q['trade_date']=q.date.str.replace('-','',regex=False)
    if q.trade_date.duplicated().any(): raise ValueError('Inconsistent duplicate dates')
    return q[['trade_date','open','high','low','close']].sort_values('trade_date')
if __name__=='__main__':
    x=get_quotes('300750.SZ','2022-01-01','2025-08-15')
    print(len(x),x.head(),x.tail())
    x.to_csv('300750_api.csv',index=False)
