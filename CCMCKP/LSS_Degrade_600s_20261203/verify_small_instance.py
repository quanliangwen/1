from pathlib import Path
import itertools,json,numpy as np
p=Path('.')
f=p/'results/local_smoke_2s_t14.json';r=json.loads(f.read_text(encoding='utf-8'))
d=p/'benchmark/benchmark/LAB_3_5_30_'
import pickle
classes=pickle.loads((d/'node_to_factor.pkl').read_bytes())
costs=np.loadtxt(d/'cost.txt');samples={i:np.loadtxt(d/f'{i}_sample.txt') for i in range(15)}
feasible=[]
for sol in itertools.product(*classes.values()):
 a,b,c=[samples[i] for i in sol]
 prob=float(np.mean(a[:,None,None]+b[None,:,None]+c[None,None,:] <= 14))
 if prob>=.99: feasible.append((float(sum(costs[list(sol)])),prob,list(sol)))
feasible.sort()
best=r['best']; a,b,c=[samples[i] for i in best['solution']]
p_actual=float(np.mean(a[:,None,None]+b[None,:,None]+c[None,None,:]<=14))
validation=dict(scope='local Windows 2s cooperative timer; server Linux 600s NOT run',instances_enumerated=125,sample_combinations_per_solution=27000,global_optimum=feasible[0],returned_best=best,returned_empirical_confidence=p_actual,group_membership_valid=all(s in classes[i] for i,s in enumerate(best['solution'])),cost_matches=abs(best['cost']-sum(costs[best['solution']]))<1e-10,matches_global_optimum=abs(best['cost']-feasible[0][0])<1e-10,passed=p_actual>=.99 and abs(best['cost']-feasible[0][0])<1e-10)
(p/'results/local_exhaustive_validation.json').write_text(json.dumps(validation,indent=2,default=lambda x:x.item()),encoding='utf-8')
print(json.dumps(validation,indent=2,default=lambda x:x.item()))
