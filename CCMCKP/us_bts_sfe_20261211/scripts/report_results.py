from pathlib import Path
import json,statistics,shutil,hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
W=Path(__file__).resolve().parents[1];D=W/'repository_stage';(D/'figures').mkdir(parents=True,exist_ok=True)
j=json.loads((W/'metadata/FINAL_EXACT_EVALUATION.json').read_text());assert j['status']=='PASS_INDEPENDENT_EXACT_AUDIT'
methods=['B1_original','B1_SFE_fixed_0995'];labels={'B1_original':'Original B1 (0.990)','B1_SFE_fixed_0995':'B1 + SFE (0.995)'};colors={'B1_original':'#276FBF','B1_SFE_fixed_0995':'#D86821'}
cases=sorted({r['case']['index']:r['case'] for r in j['rows']}.values(),key=lambda c:c['index'])
fig,axes=plt.subplots(4,2,figsize=(11,14),sharey=True,layout='constrained')
for ax,case in zip(axes.flat,cases):
 for method in methods:
  a=[r for r in j['rows'] if r['method']==method and r['case']['index']==case['index'] and r['valid'] and r['oos_2024']['defined']]
  ax.scatter([r['cost_usd'] for r in a],[r['oos_2024']['probability'] for r in a],s=22,alpha=.6,color=colors[method],label=labels[method])
 safe=j['baselines'][str(case['index'])]['safe'];ax.scatter([safe['cost_usd']],[safe['oos_2024']['probability']],marker='*',s=115,color='#222222',label='Safe reference')
 ax.axhline(.99,linestyle='--',color='#888888',linewidth=1,label='Required 0.99')
 ax.set_title(f"m={case['m']}, {case['label']}, T={case['tmax']}");ax.set_xlabel('Cost (USD)');ax.set_ylabel('2024 empirical product reliability');ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=1));ax.grid(alpha=.18)
axes[0,0].legend(fontsize=8,loc='best');fig.suptitle('Cost versus 2024 holdout reliability\n30 fixed search seeds; retrospective evaluation; empirical independence assumption',fontsize=13)
fig.savefig(D/'figures/cost_reliability_2024.png',dpi=180);fig.savefig(D/'figures/cost_reliability_2024.svg');plt.close(fig)
fig,axes=plt.subplots(2,1,figsize=(11,8),layout='constrained');index=range(8);width=.36
for offset,method in [(-width/2,methods[0]),(width/2,methods[1])]:
 s=sorted([x for x in j['summary'] if x['method']==method],key=lambda x:x['case']['index']);positions=[x+offset for x in index]
 axes[0].bar(positions,[100*(x['relative_saving_vs_safe_all_internal']or{}).get('mean',float('nan')) for x in s],width,label=labels[method],color=colors[method])
 axes[1].bar(positions,[100*x['oos_FSR'] for x in s],width,label=labels[method],color=colors[method])
for ax in axes:
 ax.set_xticks(list(index),[f"{c['m']} {c['label']}" for c in cases]);ax.grid(axis='y',alpha=.2);ax.legend(fontsize=9)
axes[0].set_ylabel('Mean saving versus safe (%)\nall internally certified outputs');axes[1].set_ylabel('2024 qualified runs (%)\nfailures included, denominator=30');axes[1].set_ylim(0,105)
fig.suptitle('Cost and holdout qualification by instance\nSolver randomness on fixed data; not independent-year confidence intervals')
fig.savefig(D/'figures/case_summary.png',dpi=180);fig.savefig(D/'figures/case_summary.svg');plt.close(fig)
lookup={(x['method'],x['case']['index']):x for x in j['summary']};table=[]
for c in cases:
 a,b=[lookup[(m,c['index'])] for m in methods]
 def price(row):
  x=row['cost_all_internal_certified'];return f"{x['mean']:.2f}" if x else '—'
 def q(row):
  x=row['oos_probability_all_returned'];return f"{x['mean']:.6f}" if x else '—'
 table.append(f"| {c['m']} | {c['label']} | {price(a)} | {price(b)} | {a['internal_certified']}/30 | {b['internal_certified']}/30 | {q(a)} | {q(b)} | {a['oos_qualified']}/30 | {b['oos_qualified']}/30 |")
overall=j['overall'];orig=overall[methods[0]];sfe=overall[methods[1]]
body=f'''# B1 SFE 与严格时间校准：实验结果

## 执行结果

完成 8 个冻结实例 × 30 个固定搜索种子 × 2 个版本，共 480 次运行，每次最大 600 秒。仅测试原 B1_v2_4_Eval_FFT_CDF_NoSubCap 和其 SFE 输出增强版本，不运行 DDALS 或其他算法。

- 原 B1：内部认证 **{orig['internal_certified']}/240**；2024 年经验留出达标 **{orig['all_seeds_qualified_cases']}/8 个案例**（{orig['oos_qualified']}/240 次运行）。
- 固定 0.995 SFE：内部认证 **{sfe['internal_certified']}/240**；2024 年经验留出达标 **{sfe['all_seeds_qualified_cases']}/8 个案例**（{sfe['oos_qualified']}/240 次运行）。
- **严格的 2022→2023 门槛校准未能执行：2022 内层 SLA 构造失败，没有选出 P_in*。** 未修改规则强行生成校准结果。
- **2024 是已观察过的回溯评估年份，本轮不称为新盲测。** 可靠性指独立经验分布乘积下、正常完成且非备降航班的延误概率，不是总体概率置信保证。

本次固定 .995 SFE 提高了全部8例的经验留出概率，但只有 m20紧、m20松、m30松三例越过 .99。SFE 成本均高于原 B1，均低于训练内 safe 参考；这不能解释成其余5例也满足业务要求。safe 自身在2024也仅 m50松一例达到 .99，不能视为未来可靠性保证。

## 分实例结果

成本和概率是获得内部认证的返回解的平均值；未返回解仍计入达标率分母。每个方法、每个实例均为 30 个预定种子。

本次每个方法、每个实例的30个种子得到相同的返回解，故不能把90次达标解释成90份独立数据证据；实质是3个案例达标。散点图中重合点对应重复得到同一解。SFE 搜索阶段的原始选择与配对原 B1 一致 {j['nominal_search_matches_original']}/{j['paired_search_comparisons']}，本次结果变化来自后续输出筛选。

| m | SLA | 原 B1 成本/USD | SFE 成本/USD | 原 B1 内认证 | SFE 内认证 | 原 B1 留出概率均值 | SFE 留出概率均值 | 原 B1 留出≥.99 | SFE 留出≥.99 |
|---:|:---:|---:|---:|:---:|:---:|---:|---:|:---:|:---:|
{chr(10).join(table)}

![成本与可靠性](figures/cost_reliability_2024.png)

![按实例的成本与达标率](figures/case_summary.png)

这两张图展示两个预定版本的经验成本与可靠性关系，没有伪造未执行的五点全流程门槛曲线，也没有根据 2024 结果挑选门槛。SVG 同目录可用于论文排版。未预设增强方案必定达到 0.99 或始终低于 safe 的成本。

## 为什么没有校准门槛

完全仅用 2022 年原始数据重建了机场与城市映射、票价、选项资格及 Top50 市场，获得 50 个市场、464 个选项。每选项 ≥600 个有效训练航班、2022Q4 ≥60，DB1B 记录≥20、人数≥50，其余筛选与抽样规则不变。

首选 safe 规则为样本均值+2.33×样本标准差：m=10 的 L_safe=475、U_cheap=466。由于满足 safe≥.995 必须 T≥475，此时 cheap 已达到 .95，无法同时满足 cheap<.95。预定的 P99 全局后备规则也在 m=10、20、50 失败。每个分位点及其前一个整数均已独立整数卷积核验。

因此不存在符合冻结协议的完整 8 案例内层基准。未读取 2023 验证池、未更换城市、训练抽样种子或 SLA，也未只保留通过的子集进行门槛选择。原始冻结协议、失败记录、2022 选择及训练池随包交付，以便复核。此失败不同于“五个门槛都通过实验但没有一个达标”；五点门槛校准实际没有启动。

## SFE 的具体实现

搜索保持原 B1 的 .99 规则。原搜索结束后，在同一 600 秒全局预算内，按确定的候选顺序，使用原生搜索产生的候选档案进行完整整数分钟 CDF 认证；维护低成本前30与高可靠性前30的去重并集。最后从保留并集中取整数证书达到 .995 的最低成本解，无达标候选则记录增强认证失败。候选来源不含外部 safe 解、历史解或验证/留出观测。

该实现将原论文 SFE 的输出增强思想接入 B1，并非 DDALS 的完整复现。认证位于原搜索之后，额外计算与档案维护均计入同一预算；未另加免费计算时长。预算到期可能留下不完整档案，完整性逐运行记录，所有失败保留。这里“高可靠性前30”指本次预算内实际完整认证的候选，不声称覆盖所有未访问解。

程序还实现了通用有理数搜索/输出门槛，支持原定五点网格。由于校准前提失败，本轮只对它做数值边界与 .995 原生冒烟，不把冒烟混入正式结果。旧字段名 passed_099 在改造日志中表示配置门槛下的结果；权威门槛以 search_probability_target/output_probability_target 和整数证书为准。

## 验证及统计解释

原程序、改造默认模式、显式 .990 在同一原生案例获得完全相同的解、成本及 CDF 上下界。另检查五个门槛的整数边界与未决区间；65 个原生证书及 16 个内层分位点边界经独立 Python 整数卷积核验。正式结果的每个有效解也逐一验证成本、分组选择、600 秒上限、无 LSS、内部精确概率，以及其是否落在原证书区间中。

全部 480 次运行终止并固定结果后，才统一读取本轮 2024 评价池。完整记录包括全训练概率、2024 概率、选项样本量、少于200条的稀疏选项、无解与超时。概率计算使用全部可用经验样本，未使用 Monte Carlo 或以组合数量冒充独立观测数量。

30 个搜索种子仅描述固定训练样本上的求解随机性；8 个案例嵌套且共享市场，不能当成 240 份独立真实数据。成本均值、标准差及未来达标子集的成本分别保存，没有据此声称总体可靠性保证或算法排名显著性。

## 文献与预先冻结证据

- [CCMCKP 原论文，IV-C5 SFE](https://arxiv.org/html/2306.14690v2#S4.SS3.SSS5)：提供提高输出解经验可靠性要求的机制依据。
- [原作者固定代码](https://github.com/eddylxf23/CCMCKP/blob/9d2f1a9bb5fe990eedbaf0ef1e688e8ca3709518/src/functions/func_localsearch.py)：.995 输出门槛的实现参照。
- [Bergmeir & Benítez, 2012](https://doi.org/10.1016/j.ins.2011.12.028)：时间序列验证及时间依赖问题。
- [Cawley & Talbot, 2010](https://jmlr.org/papers/v11/cawley10a.html)：参数选择与最终性能评价需要分离。
- [实验前公开冻结协议](https://github.com/quanliangwen/1/tree/090a90d6b22a296995b6e9de5113ca90b4a0f95e/CCMCKP/us_bts_sfe_20261211)。
- [正式运行前冻结的实现、回归与内层失败](https://github.com/quanliangwen/1/tree/b42834bb55994a7788a5bec6c65a7aba5d4fcdcc/CCMCKP/us_bts_sfe_20261211)。

## 文件与重现

metadata/FINAL_EXACT_EVALUATION.json 为完整逐运行审计；CAMPAIGN_RESULTS.json 为原生结果汇总；PROTOCOL_FROZEN.json 为原始冻结协议，CALIBRATION_STATUS.json 记录前提失败。solver_source 为实际测试改造源码，BUILD_VERIFIED.json 记录二进制及源码 SHA256；原 B1 源码和数据见[前次冻结交付](https://github.com/quanliangwen/1/tree/3df95583e5683c45f3b5f4dcbc296a37f79b853f/CCMCKP/us_bts_official_products_20261210)。完整原生日志与输入随 Release 包交付。

从处理包解压后，可运行 `python scripts/evaluate_final.py --dataset-root final_dataset` 重新审计本次固定结果，再执行 `python scripts/report_results.py` 重绘图。构建与启动脚本保存了实际环境的路径；在其他服务器重现时需配置对应 Gurobi SDK、GMP 和有效许可证，不能原样假设实验服务器路径存在。新搜索应写入新输出目录，不覆盖本次证据。

完整从原始数据重建内层时，应在全新目录按 inner_2022/scripts 顺序运行 01、02、03；本次 03 应重现失败，不能把拒绝生成实例当作待修复的软件错误。原始文件从官方 URL 或前次 Release 的同哈希资产获取；本次内层使用16个2022归档（12个月On-Time、4季度DB1B）。内层 raw manifest 从原44归档清单按年份过滤，保留的 expected=44 是继承描述字段，实际 files 为16项；两者的范围差异单独披露，不改写冻结原件。
'''
(D/'README.md').write_text(body,encoding='utf-8',newline='\n')
print('REPORT AND FOUR FIGURE FILES CREATED; visual inspection remains required',flush=True)
