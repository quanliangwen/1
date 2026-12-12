from pathlib import Path
W=Path(__file__).resolve().parent;O=W.parent/'alibaba_b1_six_case_fixed_affinity_20261212_work'
s=(O/'publish.py').read_text(encoding='utf-8')
s=s.replace('CCMCKP/alibaba_b1_six_case_fixed_affinity_20261212','CCMCKP/alibaba_L_only_ablation_20261212').replace('ccmckp-alibaba-b1-six-case-fixed-affinity-20261212','ccmckp-alibaba-L-only-ablation-20261212').replace('B1_Six_Case_Fixed_Affinity_Comparison.xlsx','B1_Controlled_L_Ablation_Comparison.xlsx').replace('ARM_SUMMARY.csv','GROUP_SUMMARY_24.csv')
s=s.replace('CCMCKP: complete six-case fixed-affinity original and repaired B1 comparison; 30 seeds per case and version','CCMCKP: controlled L-only ablation on fixed six cases; 720 repaired-B1 runs, paired training draws and preplanned exact OOS inference')
s=s.replace("p.suffix=='.xlsx'","p.suffix.lower() in ['.xlsx','.png','.npz','.pkl','.zip','.gz','.tar']")
s=s.replace('dict(**a,download_url=','dict(a,download_url=')
a=s.index("body=f'''");b=s.index("\nr=session.get(BASE+'/releases/tags/'",a)
s=s[:a]+"body=f'''只改变训练样本量L的控制变量实验。六个固定基准×4档L×30组配对训练抽样，共720次修复版B1求解；固定类别、20个物品、成本、时限、21分钟训练窗和9分钟未来窗。每组内四档嵌套，共用求解种子和CPU；每次600秒、0.99门槛、lss_called=false。运行前公开冻结方案，全部结果封存后精确复算OOS，以18项配对符号检验及Holm校正分析正向掉点。\n\n包含真实训练输入、抽样来源索引、720次完整原始记录、Excel、CSV、精确计数、图和验证。\n\n[报告](https://github.com/quanliangwen/1/tree/{commit}/{PREFIX})\n\nCommit: `{commit}`'''"+s[b:]
s=s.replace("name='CCMCKP B1修复版六例固定绑核30次对照'","name='固定同一问题只改变L的720次修复版B1配对实验'")
(W/'publish.py').write_text(s,encoding='utf-8');compile(s,'publish.py','exec')
p=W/'build_workbook.mjs';q=p.read_text(encoding='utf-8').replace("tests.getRange('J5:K22').setNumberFormat('0.000000')","tests.getRange('J5:K22').setNumberFormat('0.000E+00')");p.write_text(q,encoding='utf-8')
print('PUBLISHER_READY')
