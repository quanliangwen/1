from pathlib import Path
import json,csv,hashlib,statistics
W=Path(__file__).resolve().parent;S=W/'stage';S.mkdir(exist_ok=True);L=W.parent/'B1_v2_4_跨分片去重数据_8例30seed_600s_20261205';D=Path(r'E:/CCMCKP/10.28/统一/B1/数据处理/Alibaba_微服务数据_路线1跨分片去重冻结版_20261205')
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
oldp=read(L/'SOLVER_PROTOCOL.json');oldm=read(D/'DATASET_METADATA.json');newm=read(W.parent/'alibaba_plan2_3d_20261211_work/dataset/DATASET_METADATA.json')
with (L/'case_summary_8.csv').open(encoding='utf-8-sig',newline='') as f:groups=list(csv.DictReader(f))
with (L/'run_results_240.csv').open(encoding='utf-8-sig',newline='') as f:runs=list(csv.DictReader(f))
assert len(groups)==8 and len(runs)==240
out=[]
for c in groups:
 rr=[r for r in runs if int(r['case_index'])==int(c['case_index'])];assert len(rr)==30
 out.append(dict(case_index=int(c['case_index']),instance=c['instance'],T_ms=int(c['T_ms']),registered=30,valid=int(c['internal_valid_runs']),training_LSS_mean=statistics.mean(float(r['training_LSS']) for r in rr if r['internal_valid']=='True'),future_MC_mean=float(c['OOS_probability_mean_valid']),future_MC_min=float(c['OOS_probability_min_valid']),future_MC_max=float(c['OOS_probability_max_valid']),future_pass_count=int(c['OOS_strict_ge_099_runs']),future_estimator='1,000,000 independent empirical product Monte Carlo draws per unique scheme; not exact integer counts'))
z=dict(status='DESCRIPTIVE_HISTORICAL_CONTEXT_ONLY',historical_solver_version=oldp['algorithm_version'],current_solver_version='B1_v2_4_Eval_FFT_CDF_NoSubCap',historical_training_metric='LSS estimate, different acceptance pipeline',historical_training_window_ms=oldm['training_window_ms'],historical_future_window_ms=oldm['future_window_ms'],current_training_window_ms=newm['training_window_ms'],current_future_window_ms=newm['future_window_ms'],historical_min_future_n=oldm['minimum_future_observations'],current_min_future_n=newm['minimum_future_count'],historical_scales=oldm['training_scales'],historical_N=oldm['options_per_service'],historical_L=500,current_N=20,current_L=[1000,1500,1800],old_and_new_cases_are_identical=False,formal_L_only_ablation=False,causal_effect_of_L_or_significance_test_supported=False,confounds=['service sets and qualification filters','m','N and whole-Pod tier mapping','training window length3 versus21minutes','future window27 versus9minutes','cost and T construction','solver revision and LSS versus exact-CDF acceptance','MC versus exact future estimator'],historical_groups=out,sources={str(p):sha(p) for p in [L/'SOLVER_PROTOCOL.json',L/'case_summary_8.csv',L/'run_results_240.csv',L/'OOS_PROTOCOL.json',D/'DATASET_METADATA.json']})
(S/'LEGACY_L500_CONTEXT.json').write_text(json.dumps(z,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (S/'LEGACY_L500_DESCRIPTIVE.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
print('FOUND_LEGACY_EIGHT_CASES',oldp['algorithm_version'],'FUTURE_MIN',oldm['minimum_future_observations'],'ONLY_DESCRIPTIVE_COMPARISON')
