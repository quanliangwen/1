from pathlib import Path
import shutil
W=Path(__file__).resolve().parent;O=W.parent/'alibaba_b1_lattice_fix_20261212_work'
OLDROOT='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_lattice_fix_20261212'
NEWROOT='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_six_case_fixed_affinity_20261212'
for folder in ['readers']:
 shutil.copytree(O/folder,W/folder,dirs_exist_ok=True)
for n in ['exact_product.py','fast_integer_reader.py']:shutil.copy2(O/n,W/n)
s=(O/'monitor.py').read_text().replace(OLDROOT,NEWROOT);(W/'monitor.py').write_text(s,encoding='utf-8')
s=(O/'collect.py').read_text().replace(OLDROOT,NEWROOT).replace("==60 and f['source_and_input_freeze']","==300 and f['source_and_input_freeze']")
s=s.replace("for name in ['lattice_test.cpp','real_lattice_probe.cpp','lattice_unit.log','integration/AUDIT.json','integration/outcome.json','integration/clock.json']:","for name in ['lattice_test.cpp','real_lattice_probe.cpp','integration/AUDIT.json','integration/outcome.json','integration/clock.json']:")
(W/'collect.py').write_text(s,encoding='utf-8')
s=(O/'freeze_current.py').read_text().replace("final['terminal']==60","final['terminal']==300")
s=s.replace("for arm in ['original','repaired']:\n for rep in range(1,31):", "for case in P['cases']:\n for arm in ['original','repaired']:\n  for rep in range(1,31):")
# Indent the original per-rep body and per-arm representative calculation once.
a=s.index("  identity=f'{arm}_r{rep:02d}'");b=s.index('payload=dict(')
block=s[a:b];block='\n'.join(' '+l if l else l for l in block.split('\n'));s=s[:a]+block+s[b:]
s=s.replace("identity=f'{arm}_r{rep:02d}'","identity=f'i{case[\"index\"]:02d}_{arm}_r{rep:02d}'")
s=s.replace("r=dict(identity=identity,arm=arm", "r=dict(case=case,identity=identity,arm=arm")
s=s.replace("D/'processed/benchmarks/ALI3D_60_20_1800_/cost.txt'","D/'processed/benchmarks'/case['instance']/'cost.txt'")
s=s.replace("r['arm']==arm and r['valid']","r['arm']==arm and r['case']['index']==case['index'] and r['valid']")
s=s.replace("reps[arm]=", "reps[str(case['index'])+'_'+arm]=").replace('registered=60','registered=300')
compile(s,'freeze_current.py','exec');(W/'freeze_current.py').write_text(s,encoding='utf-8')
print('POSTPROCESSING_PREPARED')
