"""Read-only evaluator for a frozen final solution; never used for dataset construction.

Use the actual instance name and frozen capacity in CASES_ALI3D.json.
"""
from pathlib import Path
from collections import Counter
import argparse,json,math,pickle,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def product_probability(arrays,T):
 dp={0:1};den=1
 for values in arrays:
  hist=Counter(map(int,values));den*=len(values);nxt={}
  for k,n in dp.items():
   for value,count in hist.items():
    if k+value<T:nxt[k+value]=nxt.get(k+value,0)+n*count
  dp=nxt
 n=sum(dp.values());return dict(numerator=str(n),denominator=str(den),probability=n/den,
                               strict_p99_pass=n*100>=den*99,tolerance_985_pass=n*200>=den*197)
def main():
 p=argparse.ArgumentParser();p.add_argument('--instance',required=True);p.add_argument('--capacity',type=int,required=True)
 p.add_argument('--selection',required=True);p.add_argument('--output',type=Path);p.add_argument('--cost-reference',type=float)
 p.add_argument('--certificate-json',type=Path,required=True);p.add_argument('--runtime-seconds',type=float)
 a=p.parse_args();assert a.capacity>0
 d=ROOT/'processed/benchmarks'/a.instance;groups=pickle.loads((d/'node_to_factor.pkl').read_bytes());selection=list(map(int,a.selection.split(',')))
 assert len(selection)==len(groups) and all(f in groups[i] for i,f in enumerate(selection))
 manifest=json.loads((ROOT/'processed/benchmarks/BENCHMARK_MANIFEST.json').read_text(encoding='utf-8'))[a.instance]
 for name in ['cost.txt','node_to_factor.pkl']+[f'{f}_sample.txt' for f in selection]:
  assert hashlib.sha256((d/name).read_bytes()).hexdigest()==manifest[name],name
 costs=np.loadtxt(d/'cost.txt');meta=json.loads((d/'instance_meta.json').read_text(encoding='utf-8'))
 training=[];future=[]
 for i,f in enumerate(selection):
  values=np.loadtxt(d/f'{f}_sample.txt',dtype=np.float64)
  assert np.all(np.isfinite(values)) and np.all(values>0) and np.all(values==np.floor(values))
  training.append(values.astype(np.int64));j=f//len(groups);dm=meta['selected_services'][i]
  with np.load(ROOT/'processed/future_pools'/f'{dm}_tier{j:02d}.npz') as z:future.append(z['rt'].astype(np.int64))
 result=dict(instance=a.instance,capacity=a.capacity,selection=selection,cost_proxy=float(costs[selection].sum()),
             train=product_probability(training,a.capacity),future=product_probability(future,a.capacity),
             evaluation_scope='Exact empirical independent product, not actual request-chain P99 or population lower confidence bound')
 result['proxy_cost_saving_vs_safe']=1-result['cost_proxy']/meta['SLA_exact_verification']['safe_cost']
 if a.certificate_json:
  certificate=json.loads(a.certificate_json.read_text(encoding='utf-8'))
  if 'BE_RO_model' in certificate:
   matches=[q['certificate'] for q in certificate['BE_RO_model']['certified_pool'] if q['selection']==selection]
   assert matches,'Selected final solution has no native certificate in this run'
   certificate=matches[0]
  certificate=certificate.get('grid',certificate.get('certificate',certificate))
  lo=int(certificate['lower_numerator']);hi=int(certificate['upper_numerator']);den=int(certificate['denominator'])
  n=int(result['train']['numerator']);dtrain=int(result['train']['denominator'])
  assert lo*dtrain<=n*den<=hi*dtrain,'Training exact probability is outside native certificate'
  result['native_certificate_interval_check']='PASS'
 if a.runtime_seconds is not None:result['reported_solver_runtime_seconds']=a.runtime_seconds
 if a.cost_reference is not None:result['proxy_cost_saving_vs_reference']=1-result['cost_proxy']/a.cost_reference
 text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
 if a.output:a.output.write_text(text,encoding='utf-8')
 print(text)
if __name__=='__main__':main()
