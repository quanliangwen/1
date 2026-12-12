from pathlib import Path
W=Path(__file__).resolve().parent;O=W.parent/'alibaba_b1_six_case_fixed_affinity_20261212_work'
s=(O/'publish.py').read_text(encoding='utf-8')
s=s.replace('CCMCKP/alibaba_b1_six_case_fixed_affinity_20261212','CCMCKP/alibaba_original_pilot_960001_20261212').replace('ccmckp-alibaba-b1-six-case-fixed-affinity-20261212','ccmckp-alibaba-original-pilot-960001-20261212')
s=s.replace("['README.md','B1_Six_Case_Fixed_Affinity_Comparison.xlsx','ARM_SUMMARY.csv']","['README.md','PILOT_SIX_CASES.csv','REUSED_THIRTY_PER_CASE.csv']")
s=s.replace('CCMCKP: complete six-case fixed-affinity original and repaired B1 comparison; 30 seeds per case and version','CCMCKP: original B1 seed960001 six-case pilot with packaged exact OOS and distinct L500 historical context')
a=s.index("body=f'''");b=s.index("\nr=session.get(BASE+'/releases/tags/'",a)
s=s[:a]+"body=f'''同一组六个冻结算例，原版B1_v2_4_Eval_FFT_CDF_NoSubCap种子960001摸底。只上传25MiB训练包，保持600秒完整墙钟、0.99、严格sum<T、lss_called=false、FFT+Exact CDF。方案封存后实际调用随包05_evaluate_oos_exact.py并用独立整数多项式复算。既有原版每例30次单独复用，不冒充本轮新增。旧L500八例与本六例不同，不作控制L的显著性比较。\n\n[报告](https://github.com/quanliangwen/1/tree/{commit}/{PREFIX})\n\nCommit: `{commit}`'''"+s[b:]
s=s.replace("name='CCMCKP B1修复版六例固定绑核30次对照'","name='原版B1种子960001六例摸底与随包精确OOS复核'")
s=s.replace("xlsx_url=f'https://github.com/quanliangwen/1/raw/{commit}/{PREFIX}/B1_Six_Case_Fixed_Affinity_Comparison.xlsx'","pilot_csv_url=f'https://github.com/quanliangwen/1/raw/{commit}/{PREFIX}/PILOT_SIX_CASES.csv'")
(W/'publish.py').write_text(s,encoding='utf-8');compile(s,'publish.py','exec');print('PUBLISHER_PREPARED')
