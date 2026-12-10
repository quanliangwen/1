"""Train-only selection from official raw products; never opens a 2024 archive."""
import json, math
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from product_common import ROOT, archives, ascii_lines, monthly, histogram_stats, write_json

def main():
    frozen_path=ROOT/'metadata/SELECTION_FROZEN.json'
    if frozen_path.exists(): raise FileExistsError('Selection already frozen; refusing to replace')
    fares={}; citysets=defaultdict(set); fare_audits=[]
    for info in archives('product',{2022,2023}):
        counts=Counter(); per_quarter={}
        for line_no,x in enumerate(ascii_lines(info),1):
            counts['tickets']+=1
            coupons=int(x[3]);assert len(x)==10+11*coupons
            assert int(x[2])==info['year']*10+info['period']
            origin=x[5]; om=int(x[7]); citysets[origin].add(om)
            segments=[]
            for i in range(coupons):
                j=10+11*i
                op,tk=x[j],x[j+2]; miles=int(x[j+5]); dest=x[j+6]; br=x[j+7]; dm=int(x[j+8])
                assert br in {'','X'},f'Unsupported trip-break code {br!r}'
                citysets[dest].add(dm)
                segments.append((origin,dest,om,dm,tk,op,miles,br))
                origin,om=dest,dm
            fare=float(x[0]); pax=float(x[4])
            assert x[6] in {'','*'}
            if x[6]=='*': counts['questionable_fare']+=1; continue
            if fare==99999: counts['bulk_fare_marker']+=1; continue
            if not(math.isfinite(pax) and pax>0 and math.isfinite(fare) and fare>0):
                counts['invalid_fare_or_pax']+=1;continue
            # BTS's FarePerMile = ItinFare / MilesFlown; ground legs are not flown.
            flown=sum(s[6] for s in segments if s[5] not in {'','--'})
            if flown<=0: counts['zero_flown_miles']+=1;continue
            start=0
            for end,s in enumerate(segments):
                if s[7]=='X' or end==coupons-1:
                    if start==end:
                        o,d,oc,dc,tk,op,miles,_=s
                        value=fare*miles/flown
                        if tk not in {'','99','--'} and op not in {'','--'} and 20<=value<=2500:
                            key=(oc,dc,o,d,tk)
                            a=per_quarter.setdefault(key,[0.,0.,0]);a[0]+=pax;a[1]+=pax*value;a[2]+=1
                            counts['eligible_nonstop_markets']+=1
                    start=end+1
        for key,a in per_quarter.items():
            dst=fares.setdefault(key,[0.,0.,0]); dst[0]+=a[0];dst[1]+=a[1];dst[2]+=a[2]
        fare_audits.append(dict(file=Path(info['path']).name,**counts))
        print('FARE TRAIN',info['year'],info['period'],dict(counts),flush=True)
    ambiguous={a:sorted(v) for a,v in citysets.items() if len(v)>1}
    # Ambiguous airport code histories cannot be silently assigned to a city.
    citymap={a:next(iter(v)) for a,v in citysets.items() if len(v)==1}
    write_json(ROOT/'metadata/TRAIN_AIRPORT_CITY_MAP.json',dict(mapping=citymap,ambiguous=ambiguous))
    stats={}; month_audits=[]
    for info in archives('ontime_product',{2022,2023}):
        df,audit=monthly(info);month_audits.append(audit)
        df['om']=df.origin.map(citymap);df['dm']=df.dest.map(citymap)
        df=df.dropna(subset=['om','dm'])
        for (om,dm,o,d,c),g in df.groupby(['om','dm','origin','dest','carrier'],sort=False):
            key=(int(om),int(dm),o,d,c)
            if key not in fares:continue
            a=stats.setdefault(key,dict(scheduled=0,cancelled=0,diverted=0,q4_valid=0,hist=Counter()))
            a['scheduled']+=len(g);a['cancelled']+=int(g.cancelled.sum());a['diverted']+=int(g.diverted.sum())
            valid=g.loc[g.valid,'delay'].to_numpy()
            values,counts=np.unique(valid,return_counts=True)
            a['hist'].update({int(v):int(n) for v,n in zip(values,counts)})
            if info['year']==2023 and info['period']>=10:a['q4_valid']+=len(valid)
        print('DELAY TRAIN',audit,flush=True)
    markets=defaultdict(list)
    for key,a in stats.items():
        if not a['hist']:continue
        s=histogram_stats(a['hist']);pax,weighted,records=fares[key]
        if key[0]==key[1] or s['train_valid']<600 or a['q4_valid']<60 or pax<50 or records<20 or s['train_mean']<=0 or s['train_std']<=0:continue
        oc,dc,o,d,c=key
        item=dict(key=list(key),origin_market=oc,dest_market=dc,origin=o,dest=d,carrier=c,
                  fare_usd=weighted/pax,db1b_passengers=pax,db1b_records=records,
                  train_scheduled=a['scheduled'],train_cancelled=a['cancelled'],train_diverted=a['diverted'],
                  train_cancel_rate=a['cancelled']/a['scheduled'],train_divert_rate=a['diverted']/a['scheduled'],
                  q4_2023_valid=a['q4_valid'],**s)
        markets[key[:2]].append(item)
    counts={str(n):sum(len(v)>=n for v in markets.values()) for n in [4,5,6,8,10]}
    eligible=[]
    for market,options in markets.items():
        options.sort(key=lambda a:tuple(a['key']))
        cheap=min(range(len(options)),key=lambda k:(options[k]['fare_usd'],k))
        safe=min(range(len(options)),key=lambda k:(options[k]['train_p99'],k))
        if len(options)>=4 and cheap!=safe:
            eligible.append(dict(market=list(market),options=options,train_valid=sum(a['train_valid'] for a in options)))
    eligible.sort(key=lambda a:(-a['train_valid'],*a['market']))
    report=dict(status='PASS' if len(eligible)>=50 else 'FAIL_INSUFFICIENT_MARKETS',
                source='Official BTS raw product reconstruction',training_years=[2022,2023],
                qualified_option_count=sum(map(len,markets.values())),market_option_count_distribution=counts,
                nondegenerate_markets=len(eligible),ambiguous_airport_codes=ambiguous,
                fare_quarters=fare_audits,ontime_months=month_audits,
                bulk_marker=99999,credible_marker='',std_ddof=1,
                fare_rule='ItinFare * coupon MilesFlown / itinerary MilesFlown, for one-coupon directional markets',
                provenance_note='Official product encoding; not a byte-identical copy of PREZIP CSV')
    write_json(ROOT/'metadata/STEP1_MARKET_SCAN.json',report)
    assert len(eligible)>=50, f'Only {len(eligible)} eligible markets; do not weaken gates automatically'
    write_json(frozen_path,dict(mode='VARN',training_years=[2022,2023],markets=eligible[:50],
                               selection_rule='qualified valid-flight volume descending; city IDs ascending',
                               source_format='official_product',schema_report='STEP1_MARKET_SCAN.json'),exclusive=True)
    print('FROZEN',50,'markets',sum(len(a['options']) for a in eligible[:50]),'options',flush=True)

if __name__=='__main__':main()
