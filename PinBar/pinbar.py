"""Daily Pin Bars and forward five-session returns. Python 3.10+."""
import argparse, json, os, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests

TARGET='300750.SZ'
FIELDS=['ts_code','trade_date','open','high','low','close','pre_close','vol']
BASE=Path(__file__).resolve().parent

def pro_download(start,end):
    """Fetch full dates via the Tushare Pro HTTPS API, fail on possible truncation."""
    token=os.getenv('TUSHARE_TOKEN') or os.getenv('TS_TOKEN')
    if not token: raise RuntimeError('请先在本机环境变量设置 TUSHARE_TOKEN')
    def request(api,fields,**params):
        time.sleep(1.3)
        r=requests.post('https://api.tushare.pro',json=dict(api_name=api,token=token,
                         params=params,fields=','.join(fields)),timeout=45,allow_redirects=False)
        r.raise_for_status()
        raw=r.json()
        if raw['code']!=0: raise RuntimeError(f'{api} 请求失败，错误码 {raw["code"]}，请核对权限与频率')
        data=raw['data']
        return pd.DataFrame(data['items'],columns=data['fields'])
    cal=request('trade_cal',['cal_date'],exchange='SSE',is_open='1',start_date=start,end_date=end)
    if cal.empty: raise ValueError('交易日历为空')
    root=Path('pro_cache')
    root.mkdir(exist_ok=True)
    for day in sorted(cal.cal_date):
        path=root/(day+'.parquet')
        if not path.exists():
            frame=request('daily',FIELDS,trade_date=day)
            if not 0<len(frame)<6000: raise ValueError(f'{day} 日线为空或疑似截断，请检查日期或分批补全')
            frame.to_parquet(path,index=False)
    return root,sorted(cal.cal_date)

def load_names():
    path=Path('names_raw.json')
    if not path.exists():
        r=requests.get('https://www.cninfo.com.cn/new/data/szse_stock.json',timeout=30)
        r.raise_for_status()
        path.write_bytes(r.content)
    d=json.loads(path.read_bytes())['stockList']
    return {x['code']:x['zwjc'] for x in d if x['category']=='A股'}

def get_bars(root,dates,api_file,out):
    parts=[]
    for date in dates:
        df=pd.read_parquet(root/(date+'.parquet'),columns=FIELDS)
        if df.empty or not df.trade_date.eq(date).all() or df.ts_code.duplicated().any():
            raise ValueError('错误日期或重码 '+date)
        # Exclude B shares and depositary receipts.
        df=df[df.ts_code.str.fullmatch(r'(?:(?:00|30)\d{4}\.SZ|(?:60\d{4}|688\d{3})\.SH|[489]\d{5}\.BJ)')].copy()
        df['trade_date']=int(date)
        parts.append(df)
    d=pd.concat(parts,ignore_index=True)
    del parts
    d['ts_code']=d.ts_code.astype('category')
    if api_file:
        prices=['open','high','low','close']
        k=pd.read_csv(api_file).set_index('trade_date')[prices]
        focus=d.ts_code==TARGET
        old=d[focus].set_index('trade_date')[prices]
        if not set(k.index)==set(old.index):raise ValueError('接口与存档的交易日期不一致')
        k=k.loc[old.index]
        bad=(k-old).abs().max(axis=1)>1e-7
        print('OHLC match',len(k)-bad.sum(),'/',len(k))
        if bad.any():
            pd.concat([old[bad],k[bad]],axis=1,keys=['archive','api']).to_csv(out/'differences.csv')
            raise ValueError('请先核查行情差异')
        d.loc[focus,prices]=k.to_numpy()
    d.sort_values(['ts_code','trade_date'],inplace=True,ignore_index=True)
    return d

def classify(o,h,l,c):
    # Compare in integer fen, including exact boundaries. +1 lower, -1 upper.
    r=h-l
    body=abs(c-o)
    top=h-np.maximum(o,c)
    bottom=np.minimum(o,c)-l
    ok=(r>0)&(body*4<=r)&(bottom>=0)&(top>=0)
    direction=np.where(ok&(bottom*3>=2*r)&(top*10<=r),1,
                  np.where(ok&(top*3>=2*r)&(bottom*10<=r),-1,0))
    return direction.astype('int8'),top,bottom,body

def forward(day,stock,factor):
    # Rows sorted by stock, then market session. No bridging gaps or stock boundaries.
    result=np.full(len(day),np.nan)
    if len(day)>5:
        ok=(day[5:]-day[:-5]==5)&(stock[5:]==stock[:-5])
        f=np.ones(len(day)-5)
        for i in range(1,6): f*=factor[i:i+len(f)]
        result[:-5]=np.where(ok,np.round((f-1)*100,9),np.nan)
    return result

def analyze(d,dates,out):
    o,h,l,c=[np.rint(d[k].to_numpy()*100).astype('int32') for k in ['open','high','low','close']]
    valid=(l>0)&(l<=np.minimum(o,c))&(h>=np.maximum(o,c))&(d.vol.to_numpy()>0)
    valid &= np.isfinite(d[['open','high','low','close']].to_numpy()).all(axis=1)
    if not valid.all(): d[~valid].to_csv(out/'invalid.csv',index=False)
    signal,top,bottom,body=classify(o,h,l,c)
    signal[~valid]=0
    day=pd.Categorical(d.trade_date,categories=list(map(int,dates))).codes
    stock=d.ts_code.cat.codes.to_numpy()
    pre=d.pre_close.to_numpy()
    factors=np.divide(d.close.to_numpy(),pre,out=np.full(len(d),np.nan),where=(pre>0)&np.isfinite(pre)&valid)
    ret=forward(day,stock,factors)
    ret[~valid]=np.nan
    ev=signal!=0
    stats=pd.DataFrame({'sid':stock,'dir':signal,'ret':ret,'wins':(ret>0).astype('int8')})
    g=stats.groupby(['sid','dir'],observed=True).agg(n=('ret','count'),win=('wins','sum'),
        mean=('ret','mean'),median=('ret','median'),total=('ret','size')).round(6)
    g2=stats[ev].groupby('sid').agg(n=('ret','count'),win=('wins','sum'),
        mean=('ret','mean'),median=('ret','median'),total=('ret','size')).round(6)
    g2['dir']=2
    g=pd.concat([g,g2.set_index('dir',append=True)]).sort_index()
    codes=d.ts_code.cat.categories.tolist()
    names=load_names()
    info=[[code,names.get(code[:6],'')] for code in codes]
    print('missing names',sum(not name for _,name in info))
    mini=g.reset_index()
    tidy=mini.copy()
    tidy['code']=[codes[i] for i in tidy.sid]
    tidy['name']=[info[i][1] for i in tidy.sid]
    tidy['pct']=(100*tidy.win/tidy.n).round(5)
    tidy['type']=tidy['dir'].map({0:'非信号',2:'全部信号',1:'长下影',-1:'长上影'})
    tidy[['code','name','type','total','n','win','pct','mean','median']].to_csv(out/'stocks.csv',index=False,
        header=['代码','简称','分组','总数','完整样本','上涨次数','上涨概率(%)','平均收益(%)','收益中位数(%)'],encoding='utf-8-sig')
    print(tidy[tidy.code==TARGET].to_string(index=False))
    ratio=lambda x:np.rint(x[ev]/(h[ev]-l[ev])*10000).astype(int)
    e=pd.DataFrame(dict(day=day[ev],sid=stock[ev],kind=signal[ev],ret=ret[ev].round(6),
        upper=ratio(top),lower=ratio(bottom),bull=np.sign(c[ev]-o[ev])))
    e.sort_values(['day','sid'],inplace=True,ignore_index=True)
    e2=pd.DataFrame(dict(date=[dates[i] for i in e.day],code=[codes[i] for i in e.sid],
                 name=[info[i][1] for i in e.sid],kind=np.where(e.kind>0,'长下影','长上影'),
                 upper=e.upper/100,lower=e.lower/100,
                 end=[dates[i+5] if i+5<len(dates) else '' for i in e.day],ret=e.ret))
    e2['reason']=np.where(e2.ret.notna(),'完整',np.where(e2.end=='','样本期末不足五日','缺交易或基准价'))
    e2.to_csv(out/'signals.csv',index=False,header=['信号日期','代码','简称','形态','上影占比(%)','下影占比(%)','第五日','五日收益(%)','状态'],encoding='utf-8-sig')
    summary=pd.DataFrame(dict(date=dates,valid=np.bincount(day[valid],minlength=len(dates)),
        lower=np.bincount(day[signal==1],minlength=len(dates)),upper=np.bincount(day[signal==-1],minlength=len(dates))))
    summary['total']=summary.lower+summary.upper
    summary.to_csv(out/'daily.csv',index=False,header=['交易日','有效日线','长下影','长上影','总计'],encoding='utf-8-sig')
    print('bars',len(d),'invalid',sum(~valid),'codes',len(codes),'signals',len(e),'no forward',e.ret.isna().sum())
    print(summary.tail(),summary.nsmallest(3,'valid'))
    print('peak',summary.loc[summary.total.idxmax()])
    ci={}
    if TARGET in codes:
        mask=stock==codes.index(TARGET)
        f=d.loc[mask,['trade_date','open','high','low','close','pre_close']].copy()
        f['signal']=signal[mask]
        f['r5']=ret[mask]
        f.to_csv(out/'focus_check.csv',index=False)
        ci=bootstrap(signal[mask],ret[mask])
        print('intervals',ci)
    # Integer encoding retains 0.000001 percentage point for event returns.
    e['ret']=(e.ret*1e6).round().astype('Int64')
    return dict(dates=dates,valid=summary.valid.tolist(),info=info,groups=json.loads(mini.to_json(orient='values')),events=json.loads(e.to_json(orient='values')),ci=ci)

def bootstrap(s,r,length=20,times=10000):
    # Resample consecutive blocks of paired observations, preserving overlap locally.
    rng=np.random.default_rng(300750)
    n=len(r)
    if n<length:return {}
    i=(rng.integers(0,n,(times,(n+length-1)//length,1),dtype=np.int32)+np.arange(length,dtype=np.int32))%n
    i=i.reshape(times,-1)[:,:n]
    def rate(condition):
        ok=(condition&np.isfinite(r))[i]
        count=ok.sum(axis=1)
        return np.divide((ok&(r[i]>0)).sum(axis=1)*100,count,out=np.full(times,np.nan),where=count>0)
    ref=rate(s==0)
    ci={}
    for k in [2,1,-1]:
        x=rate(s!=0 if k==2 else s==k)
        gap=x-ref
        if np.isfinite(gap).sum()>=0.9*times:
            ci[k]=np.round(np.nanpercentile(gap,[2.5,97.5]),3).tolist()
    return ci

def build():
    p=argparse.ArgumentParser()
    p.add_argument('--pro',action='store_true')
    p.add_argument('--start',default='20220101')
    p.add_argument('--end',default='20250815')
    p.add_argument('--api-file',type=Path)
    p.add_argument('--out',type=Path,default=Path('results'))
    a=p.parse_args()
    if a.pro: root,dates=pro_download(a.start,a.end)
    else:
        root=Path('archive')
        dates=sorted(x for x in (root/'dates.txt').read_text().splitlines() if a.start<=x<=a.end)
    if not dates or len(set(dates))!=len(dates): raise ValueError('日期范围无效')
    a.out.mkdir(exist_ok=True,parents=True)
    data=analyze(get_bars(root,dates,a.api_file,a.out),dates,a.out)
    data['source']='Tushare Pro · daily' if a.pro else 'Tushare 日线公开存档'
    if a.api_file:data['source']+=' + 宁德时代 get_k_data'
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    (a.out/'metrics.json').write_text(payload,encoding='utf-8')
    render(a.out)

def render(out):
    html=(BASE/'template.html').read_text(encoding='utf-8')
    (out/'PinBar.html').write_text(html.replace('__PAYLOAD__',(out/'metrics.json').read_text(encoding='utf-8')),encoding='utf-8')
if __name__=='__main__': build()

