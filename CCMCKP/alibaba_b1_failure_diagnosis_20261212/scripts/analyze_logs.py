from pathlib import Path
from collections import Counter
import sys,json,hashlib,statistics,csv
W=Path(__file__).resolve().parent;OLD=Path(r'E:/codex/CCMCKP/alibaba_plan2_b1_oos_20261212_work');C=OLD/'campaign'
sys.path.insert(0,str(OLD/'implementation/readers'))
from record_reader import record_root
S=W/'stage';S.mkdir(exist_ok=True)
dump=lambda p,z:p.write_text(json.dumps(z,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
sid=lambda s:hashlib.sha256(json.dumps(s,separators=(',',':')).encode()).hexdigest()[:20]
runs=[];registry={};calls=[];success=None
for ci in [5,6]:
 for rep in range(1,31):
  ident=f'i{ci:02d}_r{rep:02d}';o=json.loads((C/'outcomes'/f'{ident}.json').read_text());root=record_root(C,o);raw=json.loads((root/'S10_search.json').read_text());m=raw['BE_RO_model']
  res=json.loads((root/'RESULT.json').read_text()) if (root/'RESULT.json').exists() else None
  if ci==6 and res:success=res['selection']
  archive=m['archive'];queries=m['queries'];native=m['native_calls'];aids=[]
  if ci==6:
   for a in archive:
    key=sid(a['selection']);aids.append(key)
    if key not in registry:registry[key]=dict(selection=a['selection'],cost=a['cost'],private_fft=a['private_probability'],seen_in_runs=[])
    registry[key]['seen_in_runs'].append(ident)
  for k,a in enumerate(native):
   q={key:a.get(key) for key in ['start','finish','elapsed','cdf_cap_sec','slice_deadline','state','hard_timeout','expired','private_probability','cost','passed_099']}
   q.update(run_id=ident,case_index=ci,call_index=k+1,candidate_id=sid(a['selection']),selection=a['selection'],certificate=a.get('certificate'));calls.append(q)
  timing={}
  if (root/'BE_RO_TIMING.json').exists():timing=json.loads((root/'BE_RO_TIMING.json').read_text())
  eligible=[a for a in archive if a['private_probability'] is not None and a['private_probability']>=.99];eligible.sort(key=lambda a:(a['cost'],-a['private_probability'],a['selection']))
  rr=dict(run_id=ident,case_index=ci,rep=rep,seed=o['seed'],valid=o['audit']['valid'],rc=o['rc'],whole_seconds=o['whole_seconds'],started_utc=o['started_utc'],ended_utc=o['ended_utc'],archive_count=len(archive),archive_set_sha256=hashlib.sha256(json.dumps(sorted(aids)).encode()).hexdigest(),eligible_tier1_ids=[sid(a['selection']) for a in eligible],query_count=len(queries),optimal_query_count=sum(q.get('solver_status')==2 for q in queries),query_time_limit_count=sum(q.get('solver_status') in [9,11] for q in queries),query_seconds=sum(q['finish']-q['start'] for q in queries),last_query_finish=max(q['finish'] for q in queries),first_CDF_start=native[0]['start'] if native else None,native_calls=len(native),CDF_states=dict(Counter(q['state'] for q in native)),hard_timeout_calls=sum(q['hard_timeout'] for q in native),CDF_elapsed_sum=sum(q['elapsed'] for q in native),CDF_cap_sum=sum(q['cdf_cap_sec'] for q in native),CDF_max_elapsed=max(q['elapsed'] for q in native) if native else None,selected=res['selection'] if res else None,cost=res['cost'] if res else None,native_clock=o['native_clock'],audit=o['audit'],timing=timing,failed=json.loads((root/'FAILED.json').read_text()) if (root/'FAILED.json').exists() else None)
  runs.append(rr)
  print('PARSED',ident,'calls',len(native),'states',rr['CDF_states'],flush=True)
assert success
winning=sid(success)
for r in runs:
 if r['case_index']==6:
  r['successful_selection_present_in_archive']=r['run_id'] in registry[winning]['seen_in_runs']
  r['winning_tier1_rank']=r['eligible_tier1_ids'].index(winning)+1 if winning in r['eligible_tier1_ids'] else None
summary=[]
for ci in [5,6]:
 rr=[r for r in runs if r['case_index']==ci];cc=[q for q in calls if q['case_index']==ci]
 summary.append(dict(case_index=ci,registered=len(rr),valid=sum(r['valid'] for r in rr),return_codes=dict(Counter(r['rc'] for r in rr)),total_CDF_calls=len(cc),CDF_states=dict(Counter(q['state'] for q in cc)),hard_timeout_calls=sum(q['hard_timeout'] for q in cc),CDF_elapsed_sum=sum(q['elapsed'] for q in cc),mean_CDF_elapsed_per_run=statistics.mean(r['CDF_elapsed_sum'] for r in rr),mean_CDF_wall_fraction=statistics.mean(r['CDF_elapsed_sum']/r['whole_seconds'] for r in rr),mean_query_seconds=statistics.mean(r['query_seconds'] for r in rr),max_last_query_finish=max(r['last_query_finish'] for r in rr),winning_selection_in_archive_count=sum(r.get('successful_selection_present_in_archive',False) for r in rr)))
dump(S/'RUN_DIAGNOSTICS.json',dict(future_pools_read=False,runs=runs,summary=summary,successful_loose_selection_id=winning))
dump(S/'CDF_CALLS.json',calls);dump(S/'CANDIDATE_REGISTRY.json',registry)
fields=['run_id','case_index','rep','seed','valid','rc','whole_seconds','archive_count','query_count','optimal_query_count','query_time_limit_count','query_seconds','last_query_finish','first_CDF_start','native_calls','hard_timeout_calls','CDF_elapsed_sum','CDF_cap_sum','successful_selection_present_in_archive','archive_set_sha256']
with (S/'RUN_DIAGNOSTICS.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.DictWriter(fp,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(runs)
print('SUMMARY',json.dumps(summary));print('WINNING',winning,'REGISTRY',len(registry));print('SAMPLE_CALL',json.dumps({k:v for k,v in calls[-1].items() if k!='selection'}))
