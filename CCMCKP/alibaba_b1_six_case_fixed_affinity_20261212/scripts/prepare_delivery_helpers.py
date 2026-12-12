from pathlib import Path
W=Path(__file__).resolve().parent;O=W.parent/'alibaba_b1_lattice_fix_20261212_work'
s=(O/'publish.py').read_text(encoding='utf-8')
s=s.replace('CCMCKP/alibaba_b1_integer_cdf_fixed_affinity_20261212','CCMCKP/alibaba_b1_six_case_fixed_affinity_20261212').replace('ccmckp-alibaba-b1-integer-cdf-fixed-affinity-20261212','ccmckp-alibaba-b1-six-case-fixed-affinity-20261212').replace('B1_Integer_CDF_Fixed_Affinity_Comparison.xlsx','B1_Six_Case_Fixed_Affinity_Comparison.xlsx')
s=s.replace('CCMCKP: repair integer-lattice CDF and feasibility-first certification; paired fixed-affinity original and repaired 30-run comparison','CCMCKP: complete six-case fixed-affinity original and repaired B1 comparison; 30 seeds per case and version')
a=s.index("body=f'''");b=s.index("\nr=session.get(BASE+'/releases/tags/'",a)
s=s[:a]+"body=f'''B1修复版六例汇总：其余五例修复版及同资源原版各150次，复用60类松约束60次，主对照360次；历史原版180次另列。保持99/100、严格sum<T、600秒和相同30核固定亲和性、单线程。非独占实验。先冻结方案，再评价同一既有未来窗。\n\n[结果与验证报告](https://github.com/quanliangwen/1/tree/{commit}/{PREFIX})\n\nCommit: `{commit}`'''"+s[b:]
s=s.replace("name='CCMCKP B1整数CDF修复及固定绑核对照'","name='CCMCKP B1修复版六例固定绑核30次对照'")
(W/'publish.py').write_text(s,encoding='utf-8')
s=(O/'qa_workbook.py').read_text(encoding='utf-8').replace("O=W/'outputs/alibaba_b1_lattice_ab'","O=W/'outputs'").replace('B1_Integer_CDF_Fixed_Affinity_Comparison.xlsx','B1_Six_Case_Fixed_Affinity_Comparison.xlsx').replace("['对照汇总','逐次记录','同种子配对']","['六例汇总','逐次记录','同种子配对']")
s=s.replace("cells[f'B{i}']","cells[f'C{i}']").replace("cells[f'F{i}']","cells[f'G{i}']").replace("cells[f'C{i}'].find('s:v',ns).text)-g['cost_mean']","cells[f'D{i}'].find('s:v',ns).text)-g['cost_mean']").replace("cells[f'E{i}'].find('s:v',ns).text)-g['future_probability_mean']","cells[f'F{i}'].find('s:v',ns).text)-g['future_probability_mean']")
s=s.replace('run_rows=90,current_runs=60,paired_rows=30','run_rows=540,current_runs=360,paired_rows=180')
(W/'qa_workbook.py').write_text(s,encoding='utf-8')
for p in W.glob('*.py'):compile(p.read_text(encoding='utf-8'),str(p),'exec')
print('DELIVERY_HELPERS_PREPARED')
