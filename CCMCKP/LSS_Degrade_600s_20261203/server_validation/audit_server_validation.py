import datetime,hashlib,itertools,json,pathlib,pickle,socket,sys
import numpy as np
root=pathlib.Path(__file__).resolve().parent
folder=root/'benchmark/benchmark/LAB_3_5_30_'
rd=root/'results/server_validation_600s'
r=json.loads((rd/'lab_3_5_30_t14_seed832273_600s.json').read_text())
e=json.loads((rd/'execution.json').read_text())
classes=pickle.loads((folder/'node_to_factor.pkl').read_bytes());cost=np.loadtxt(folder/'cost.txt')
samples={i:np.loadtxt(folder/f'{i}_sample.txt') for ids in classes.values() for i in ids}
feasible=[]
for sol in itertools.product(*classes.values()):
 a,b,c=[samples[i] for i in sol]
 prob=float(np.mean(a[:,None,None]+b[None,:,None]+c[None,None,:] <= r['tmax']))
 if prob>=r['confidence']:feasible.append((float(sum(cost[list(sol)])),prob,list(sol)))
feasible.sort()
best=r['best'];a,b,c=[samples[i] for i in best['solution']]
prob=float(np.mean(a[:,None,None]+b[None,:,None]+c[None,None,:] <= r['tmax']))
checks=dict(exit_code_zero=e['returncode']==0,completed=e['status']=='completed',time_limit_status=r['status']=='time_limit',configured_600_seconds=r['time_limit_s']==600,linux_alarm=r['timer_backend']=='SIGALRM',elapsed_within_tolerance=599.9 <= r['elapsed_s'] <= 602,wall_within_tolerance=599.9 <= e['wall_elapsed_s'] <= 610,positive_iterations=r['iterations']>0,positive_evaluations=r['evaluations']>0,feasible_found=r['feasible_found'],group_membership_valid=all(s in classes[i] for i,s in enumerate(best['solution'])),cost_matches=bool(abs(best['cost']-sum(cost[best['solution']]))<1e-10),empirically_feasible=prob>=r['confidence'],matches_empirical_global_optimum=abs(best['cost']-feasible[0][0])<1e-10,source_unchanged=e['runner_sha256']==hashlib.sha256((root/'run_lss_degrade.py').read_bytes()).hexdigest(),inputs_unchanged=all(hashlib.sha256((folder/n).read_bytes()).hexdigest()==h for n,h in r['input_sha256'].items()),history_in_budget=all(x['found_at_s']<=600 for x in r['history']))
report=dict(passed=all(checks.values()),checks=checks,host=socket.gethostname(),audit_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),configured_s=600,actual_search_s=r['elapsed_s'],actual_process_wall_s=e['wall_elapsed_s'],iterations=r['iterations'],evaluations=r['evaluations'],best=best,empirical_probability=prob,global_empirical_optimum=feasible[0],solutions_enumerated=125,sample_combinations_per_solution=27000,probability_scope='Empirical product distribution of supplied samples; not population-distribution feasibility proof',acceptance_tolerances_s={'search':[599.9,602],'process_wall':[599.9,610]})
(rd/'AUDIT.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
(rd/'SERVER_SHA256.json').write_text(json.dumps({str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in list(rd.glob('*'))+[root/'run_lss_degrade.py',root/'run_server_validation.py',root/'audit_server_validation.py'] if f.is_file() and f.name!='SERVER_SHA256.json'},indent=2))
print(json.dumps(report,indent=2))
sys.exit(0 if report['passed'] else 1)
