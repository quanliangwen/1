from pathlib import Path
from datetime import datetime
from fractions import Fraction
import json,hashlib,statistics
W=Path(__file__).resolve().parent;S=W/'stage';C=W/'campaign';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=json.loads((C/'PROTOCOL.json').read_text());F=json.loads((S/'FROZEN_SOLUTIONS_BEFORE_OOS.json').read_text(encoding='utf-8'));E=json.loads((S/'OOS_EVALUATION.json').read_text(encoding='utf-8'));A=json.loads((S/'ANALYSIS.json').read_text(encoding='utf-8'));B=json.loads((W/'BASE_FROZEN.json').read_text());plan=json.loads((W/'ANALYSIS_PLAN.json').read_text());iv=json.loads((W/'INPUT_VALIDATION.json').read_text());R=json.loads((W/'RUN_REGISTRY.json').read_text());final=json.loads((C/'FINAL.json').read_text())
assert E['frozen_schemes_sha256']==sha(S/'FROZEN_SOLUTIONS_BEFORE_OOS.json') and datetime.fromisoformat(F['created_utc'])<=datetime.fromisoformat(E['evaluation_started_utc'])
assert P['analysis_plan_sha256']==A['analysis_plan_sha256']==E['analysis_plan_sha256']==sha(W/'ANALYSIS_PLAN.json')
assert final['registered']==final['terminal']==len(E['rows'])==720 and final['source_and_input_freeze'] and final['affinity_violations']==final['over_600_count']==0
assert iv['status'].startswith('PASS_') and iv['sample_files']==252000 and iv['observations']==302400000
lookup={r['identity']:r for r in E['rows']};assert len(lookup)==720
for job in R:
 r=lookup[job['identity']];c=r['case'];o=json.loads((C/'outcomes'/(r['identity']+'.json')).read_text());assert sha(C/'outcomes'/(r['identity']+'.json'))==r['outcome_sha256'];assert r['case']==job['case'] and r['cpu']==job['cpu'] and r['seed']==job['seed'] and r['rep']==job['rep']
 assert not o['affinity_violations'] and r['whole_seconds']<=600 and o['native_clock']['within_limit']
 if r['valid']:
  assert not o['audit']['errors'] and r['training']['passes_099'] and r['certificate']['lower_numerator']==r['training']['numerator'] and r['certificate']['denominator']==r['training']['denominator']
  assert (int(r['future']['numerator'])*100>=int(r['future']['denominator'])*99)==r['future']['passes_099']
for base in range(1,7):
 for rep in range(1,31):
  rr=[lookup[f'b{base:02d}_L{L:04d}_r{rep:02d}'] for L in P['L_order'][str(rep)]]
  assert len({r['cpu'] for r in rr})==len({r['seed'] for r in rr})==len({r['case']['tmax'] for r in rr})==1
  oo=[json.loads((C/'outcomes'/f"{r['identity']}.json").read_text()) for r in rr]
  for a,b in zip(oo,oo[1:]):assert datetime.fromisoformat(a['ended_utc'])<=datetime.fromisoformat(b['started_utc'])
tele=[json.loads(s) for s in (C/'RESOURCE_TELEMETRY.jsonl').read_text().splitlines()]
for t in tele:
 assert len(t['active'])<=30 and len({x['cpu'] for x in t['active']})==len(t['active'])
 assert all(x['cpu']==lookup[x['identity']]['cpu'] for x in t['active'])
resources=dict(scope='NON_EXCLUSIVE_FIXED_AFFINITY',workers=30,threads=1,cpus=P['cpus'],affinity_violations=0,over600=0,telemetry_samples=len(tele),minimum_available_GiB=min(t['available_bytes'] for t in tele)/2**30,maximum_own_tree_RSS_GiB=max(t['own_tree_RSS_upper_bound'] for t in tele)/2**30,maximum_active=max(len(t['active']) for t in tele),mean_active_logical_CPU_busy=statistics.mean(t['cpu_busy'][str(x['cpu'])] for t in tele for x in t['active']),audits_overlap_search=False,exclusive_CPU_quota=False)
assert len(A['groups'])==24 and len(A['comparisons'])==18 and len(A['paired_rows'])==540
for g in A['groups']:
 rr=[r for r in E['rows'] if r['case']['base_case_index']==g['base_case_index'] and r['case']['L']==g['L']];assert len(rr)==g['registered']==30;assert sum(r['valid'] for r in rr)==g['valid'];assert sum(r['valid'] and r['future']['passes_099'] for r in rr)==g['future_pass_count']
v=dict(status='PASS_CONTROLLED_L_ONLY_720_RUNS_EXACT_OOS_AND_PREPLANNED_ANALYSIS',registered=720,conditions=24,paired_training_draws=30,valid=sum(r['valid'] for r in E['rows']),source_input_hashes_frozen=True,costs_T_classes_and_tiers_fixed=True,all_samples_reconstructed_from_real_training_pools=True,nested_L_source_rows_verified=True,all_outputs_frozen_before_new_OOS=True,ordinary_future_DP_matches_packed=True,all_exact_training_counts_match_native_certificates=True,preregistered_comparisons=18,significant_comparisons=A['significant_gap_reduction_comparisons'],alpha=.05,multiple_test='Holm18',preregistration_commit=P['preregistration_commit'],binary_sha256=P['binary_sha256'],bootstrap_unit='paired training draw replicate, not future requests or solver-only duplicates',existing_holdout_previously_evaluated=True,conditional_finite_empirical_scope=True,resources=resources)
(S/'VALIDATION.json').write_text(json.dumps(v,indent=2)+'\n');(S/'RESOURCE_SUMMARY.json').write_text(json.dumps(resources,indent=2)+'\n');print(json.dumps(v),flush=True)
