from pathlib import Path
import json,hashlib,shutil,tarfile,zipfile,io
W=Path(__file__).resolve().parent;S=W/'stage';C=W/'campaign';A=json.loads((S/'ANALYSIS.json').read_text(encoding='utf-8'));E=json.loads((S/'OOS_EVALUATION.json').read_text(encoding='utf-8'));V=json.loads((S/'VALIDATION.json').read_text());P=json.loads((C/'PROTOCOL.json').read_text());assert V['status'].startswith('PASS_');assert json.loads((S/'SPREADSHEET_QA.json').read_text(encoding='utf-8'))['status'].startswith('PASS_')
TAG='ccmckp-alibaba-L-only-ablation-20261212';URL='https://github.com/quanliangwen/1/releases/download/'+TAG+'/'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def num(v,d=6):return '—' if v is None else f'{v:.{d}f}'
def pct(v):return '—' if v is None else f'{v*100:.6f}%'
lines=['# 固定同一问题只改变训练样本量L的CCMCKP配对实验','',
'本次全部720次是新运行：六个固定基准×L为500、1000、1500、1800四档×30组配对训练抽样。这里的L=500由当前同一组类别、20档物品和训练池重新抽样构造，不是旧版每类10物品的八例。每组四档使用相同求解种子和CPU；各基准的类别、物品、成本、时限和训练/未来时间窗固定。','',
'## 结果如何判断','']
n=A['significant_gap_reduction_comparisons']
if n==0:lines+=['18项预先规定的比较均未达到Holm校正后的典型正向掉点减少证据门槛。本次不能声称增大L已经显著改善泛化，也不能把未检出解释为增大L必然无效；具体幅度、方向和不确定性如下。','']
elif n==18:lines+=['18项预先规定的比较均满足正向掉点更常减少、均值改善为正且Holm校正p<0.05的门槛。该结论仅针对本次固定基准及经验池，不保证每个重复或相邻L之间都单调改善。成本及0.99达标数仍须同时评估。','']
else:lines += [f'18项预先规定的比较中有{n}项满足典型正向掉点减少的证据门槛，其余比较不满足。结果不能概括为“全部六例随L增大都显著改善”；每项比较完整列于下表。','']
lines+=['## 六个固定基准的主要变化','',
'下表达标数的每个分母均为30；掉点单位为百分点，成本为相对代理。固定的是每个物品的成本，算法随训练样本变化可能选中不同物品，因此最终方案成本可以变化。','',
'| 固定基准 | 未来达标次数 L=500→1000→1500→1800 | 正向掉点均值 500→1800 百分点 | 平均方案成本 500→1800 | 成本增幅 | 1800对500达到预定改善证据 |',
'|---|---|---|---|---:|---|']
for base in range(1,7):
 gg=[g for g in A['groups'] if g['base_case_index']==base];a,b=gg[0],gg[-1];q=next(q for q in A['comparisons'] if q['base_case_index']==base and q['L']==1800)
 lines.append(f"| {a['m']}类 {'紧' if a['intensity']=='tight' else '松'} | {' → '.join(str(g['future_pass_count']) for g in gg)} | {num(100*a['positive_gap_mean'])} → {num(100*b['positive_gap_mean'])} | {num(a['cost_mean'],4)} → {num(b['cost_mean'],4)} | {100*(b['cost_mean']/a['cost_mean']-1):.2f}% | {'是' if q['evidence_typical_gap_reduction'] else '未达到'} |")
lines+=['',
'本次六个基准的未来概率均值与达标次数随四档L逐步提高，正向掉点均值下降；这是本轮组均值的观察结果，不保证每次运行或其他数据集也单调改善。L=1800相对500的六项比较均达到预定证据门槛，但60类紧约束仍仅12/30次未来达标，平均未来概率为98.939485%。增大样本量减少了本轮泛化掉点，不能据此承诺所有方案在未来达到0.99。','',
'这项实验保留了0.99训练验收门槛，没有通过提高门槛、重新设置时限或观察未来后挑选训练抽样来获得改善。更多训练样本下方案的平均成本也增加，必须将泛化改善与成本代价一起报告。','']
lines+=['主指标为正向掉点g+=max(p训练−p未来,0)。数值越小，训练到未来的掉点越少；若未来概率高于训练概率，g+=0。带符号掉点、未来0.99欠覆盖、成本和求解成功率均另外保留。','',
'g+减少既可能来自方案的未来概率提高，也可能来自训练概率估计更接近未来而选择方案不变。因此，掉点减少不能单独等同于未来P99达标率提高，必须同时看未来概率、达标次数和成本。','',
'| 固定基准 | L | 成功/30 | 未来达标/30 | 平均相对成本 | 训练精确概率均值 | 未来精确概率均值 | 正向掉点均值 百分点 | 平均墙钟秒 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for g in A['groups']:
 lines.append(f"| {g['m']}类 {'紧' if g['intensity']=='tight' else '松'} T={g['T_ms']} | {g['L']} | {g['valid']} | {g['future_pass_count']} | {num(g['cost_mean'],4)} | {pct(g['train_mean'])} | {pct(g['future_mean'])} | {num(None if g['positive_gap_mean'] is None else 100*g['positive_gap_mean'])} | {num(g['mean_seconds'],3)} |")
lines+=['','成本和概率仅对有效返回方案统计；失败仍在30次成功率及未来达标率的分母中。未来达标要求“有效返回且未来精确概率≥0.99”。没有返回的运行不填概率0，不从历史方案补位，也不重跑补齐。','',
'## 18项预定配对比较','',
'每个基准将1000、1500、1800分别与500比较。均值改善为g+(500)−g+(L)，正值表示掉点减少，单位为百分点。95%区间是配对Bootstrap的描述性均值区间，未作多重比较校正；正式证据标记依据改善方向的配对符号检验、18项Holm校正、正均值改善和30对全部有效共同决定。符号检验检验改善方向频率，不是均值差检验。','',
'| 固定基准编号 | L对比500 | 有效配对 | 改善/变差/相同 | 平均改善 百分点 | 95%均值区间 百分点 | Holm p | 典型改善证据 | 平均成本变化 |','|---|---:|---:|---|---:|---|---:|---|---:|']
for q in A['comparisons']:
 ci=q['mean_positive_gap_decrease_CI95'];lo=None if ci[0] is None else 100*ci[0];hi=None if ci[1] is None else 100*ci[1]
 lines.append(f"| {q['base_case_index']} | {q['L']} | {q['paired_valid']} | {q['improved_pairs']}/{q['worsened_pairs']}/{q['tied_pairs']} | {num(None if q['mean_positive_gap_decrease'] is None else 100*q['mean_positive_gap_decrease'])} | [{num(lo)}, {num(hi)}] | {q['holm_adjusted_p']:.8g} | {'是' if q['evidence_typical_gap_reduction'] else '未达到'} | {num(q['mean_cost_change'],4)} |")
lines+=['','若某比较存在缺失配对，完整配对子集的结果有选择偏差风险；不将其推广为全部运行的泛化改善。未达证据门槛的项目全部保留。相邻L的单调性没有预先作为检验目标，也未在看结果后新增显著性检验。','',
'## 固定了什么与改变了什么','',
'| 项目 | 冻结设置 |','|---|---|',
'| 类别及物品 | 原冻结60服务及20个整Pod组不变，小中大基准分别取前15/30/60服务；同一基准四档L的Pod组成员完全相同 |',
'| 成本 | 分别沿用原ALI3D_15_20_1000_、ALI3D_30_20_1500_、ALI3D_60_20_1800_的cost.txt，所有L、所有重复逐字节相同，不用新样本重算 |',
'| 时限 | 15类59/80ms、30类135/209ms、60类355/479ms，严格sum<T；不按L重新标定 |',
'| 时间窗 | 训练[0,1260000)ms，未来[1260000,1800000)ms，原过滤、去重及跨边界trace排除规则不变 |',
'| 随机性 | 30组独立无放回训练抽样，每组500⊂1000⊂1500⊂1800；四档共用求解种子960001至960030及该重复的CPU |',
'| 算法 | B1_v2_4_Eval_FFT_CDF_NoSubCap_IntLattice_FeasFirst，二进制SHA256 2eafaec77d9aa2374e10efbd9e20097693d970f0ce3df23a961ee0eea5f87f1f，不修改程序或参数 |',
'| 预算与验收 | 每次600秒完整进程墙钟，搜索截止598秒、原生硬保护599秒；允许提前结束；0.99验收，FFT+精确整数CDF，lss_called=false |','',
'每个服务与物品的原始训练池按时间及source_row排序。抽样种子为numpy SeedSequence([20261212,4800,rep,numeric_dm,tier])，无放回生成1800条索引排列；四档取其前缀后再按原池顺序排列。观察值本身不加噪、不复制、不缩放，不添加未来数据。三种类别规模共享相应服务的同一抽样索引，因此不同基准之间不是独立样本；不把六基准×30当作180份独立未来数据。','',
'前24个重复遍历四档L的全部24种运行顺序，余下6个重复采用3个顺序及其反序；每组四档在同一CPU顺序运行，避免把L固定为总在早期或晚期执行。每个基准最多30个优化器并行，六个基准分批顺序执行。无跨运行解或认证缓存，无历史方案热启动。','',
'## 精确OOS和统计推断范围','',
'全部720次求解和独立数学审计完成后，先封存每个返回方案、训练输入与原生输出哈希，再打开未来样本做本轮评价。训练精确计数由独立打包整数多项式方法重算并与原生GMP整数DP证书逐字对照。未来对所选物品使用其全部冻结未来观测，打包整数计数再与随包05_evaluate_oos_exact.py的普通字典整数卷积核对。每个相同方案的OOS只计算一次，封存后的复用不进入优化器。','',
'主检验使用非零配对差的单侧精确符号检验，零差按精确有理数判断并排除；H0为非零配对中改善不比变差更常见。18项p值统一作Holm逐步校正，alpha=0.05。均值效应区间按配对训练抽样重复编号重采样100000次，使用固定种子2026121249；这一Bootstrap区间描述条件抽样效应，不是未知总体P99概率下界。[配对符号检验说明](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm)，[Holm 1979](https://www.jstor.org/stable/4615733)。','',
'结论针对这些固定半合成基准和有限经验池。未来窗此前已经被评价过，因此本次是冻结问题上的控制变量复核，不是新时间段的盲测。OOS概率是独立经验边际乘积，未保留真实跨服务同步请求的联合依赖；成本为相对代理，不能解释为美元或原生生产调用链SLA保证。','',
'## 资源和数据校验','',
f"720次中有效返回{V['valid']}次，无超过600秒或绑核偏移记录。固定CPU为{P['cpus']}，每个不同物理核只用一个逻辑CPU；Gurobi与OMP/BLAS为单线程。资源为非独占，监测选定核及SMT兄弟核负载，不能解释为管理员划定的独占CPU。",'',
f"搜索期最小系统可用内存{V['resources']['minimum_available_GiB']:.2f}GiB，自己的进程树RSS上界峰值{V['resources']['maximum_own_tree_RSS_GiB']:.2f}GiB。审计在全部搜索之后执行，未与优化器竞争同一批核心。",'',
'输入构造包含360套实际训练输入目录，共252000个样本文件、302400000个样本项。独立验收逐个重建并核对所有样本文件，核验同一物品1800个来源索引唯一、四档来源嵌套、全部成本/类别映射字节一致和全部时限一致。求解服务器只接收新训练输入，不接收未来样本。','',
'## 下载与文件用途','',
f"- [汇总结果压缩包]({URL}B1_Controlled_L_Ablation_Results_20261212.zip)：Excel、24组汇总、720次明细、540个配对差、18项检验、精确分子分母、图和脚本。",
f"- [新训练输入包]({URL}Alibaba_L_Only_Paired_Training_Inputs_20261212.tar.gz)：360套输入；其中CASES.json登记720次，紧松共享各自同一训练输入。",
f"- [抽样来源索引]({URL}L_Ablation_Draw_Provenance_20261212.zip)：30组原池索引、种子、原池SHA256和服务映射，用于追溯真实观测。",
'- 六个原始记录分包分别保存各基准120次的原始压缩档、监督器时钟、日志和审计；共享协议与运行时另包保存，均可在同一Release下载。',
'- [原完整处理数据](https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-plan2-3d-20261211/Alibaba_Plan2_3D_Processed_20261211.tar.gz)提供同一训练/未来池。未来池没有复制进新训练包。','',
'训练包解压到独立目录后，inputs/为求解输入，input_manifests/drawNN.json为该重复的哈希清单，anchors/保存固定成本和类别映射。以RUN_REGISTRY.json中的显式instance、tmax、seed、rep调用求解器，并使用相应drawNN.json。不要按L重算cost.txt或T，也不要把抽样索引包当成延迟样本。','',
f"[运行前冻结的实验与统计方案](https://github.com/quanliangwen/1/tree/{P['preregistration_commit']}/CCMCKP/alibaba_L_only_ablation_20261212/preregistration)，提交{P['preregistration_commit']}。全部下载资产的大小与SHA256见DATA_ASSETS.json和PACKAGE_VERIFIED.json。大资产核对GitHub存储摘要、大小及公开首中尾字节范围，小结果包完整公开下载核对SHA256；未假称大资产已完整公开回下载。"]
(S/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
for n in ['BASE_FROZEN.json','ANALYSIS_PLAN.json','INPUTS_FROZEN.json','INPUT_VALIDATION.json','DRAW_MANIFEST.json','INSTANCE_INFO.json','PREREGISTERED.json','PAIRED_ORDER.json']:shutil.copy2(W/n,S/n)
for n in ['PROTOCOL.json','SEARCH_SEALED.json','FINAL.json']:shutil.copy2(C/n,S/n)
(S/'scripts').mkdir(exist_ok=True)
for p in W.iterdir():
 if p.suffix in ['.py','.mjs']:shutil.copy2(p,S/'scripts'/p.name)
assets=[]
def asset(p):
 q=dict(name=p.name,bytes=p.stat().st_size,sha256=sha(p),download_url=URL+p.name);assert q['bytes']<2_000_000_000;assets.append(q);return q
asset(W/'Alibaba_L_Only_Paired_Training_Inputs_20261212.tar.gz')
drawzip=W/'L_Ablation_Draw_Provenance_20261212.zip'
with zipfile.ZipFile(drawzip,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as t:
 for p in sorted((W/'draws').glob('*.npz')):t.write(p,'draws/'+p.name)
 for n in ['DRAW_MANIFEST.json','INSTANCE_INFO.json','BASE_FROZEN.json','ANALYSIS_PLAN.json','INPUTS_FROZEN.json','INPUT_VALIDATION.json','RUN_REGISTRY.json']:t.write(W/n,n)
asset(drawzip)
for base in range(1,7):
 p=W/f'B1_L_Ablation_Base{base:02d}_120_Native_Records_20261212.tar';assert not p.exists()
 with tarfile.open(p,'w',dereference=True) as t:
  for folder,suffix in [('archives','.tar.gz'),('clocks','.json'),('logs','.log'),('outcomes','.json')]:
   pp=sorted((C/folder).glob(f'b{base:02d}_L*_r*'+suffix));assert len(pp)==120,(folder,len(pp))
   for x in pp:t.add(x,arcname='campaign/'+x.relative_to(C).as_posix(),recursive=False)
 asset(p)
shared=W/'B1_L_Ablation_Protocol_And_Runtime_20261212.tar.gz'
with tarfile.open(shared,'w:gz',compresslevel=6,dereference=True) as t:
 for n in ['PROTOCOL.json','SEARCH_SEALED.json','FINAL.json','RESOURCE_TELEMETRY.jsonl','controller.log']:t.add(C/n,arcname='campaign/'+n,recursive=False)
 for p in sorted((W/'implementation').rglob('*')):
  if p.is_file():t.add(p,arcname=p.relative_to(W).as_posix(),recursive=False)
asset(shared);(S/'DATA_ASSETS.json').write_text(json.dumps(dict(assets=assets),indent=2)+'\n')
small=W/'B1_Controlled_L_Ablation_Results_20261212.zip'
with zipfile.ZipFile(small,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as t:
 for p in sorted(S.rglob('*')):
  if p.is_file():t.write(p,p.relative_to(S).as_posix())
with zipfile.ZipFile(small) as t:assert t.testzip() is None
assets.insert(0,dict(name=small.name,bytes=small.stat().st_size,sha256=sha(small),download_url=URL+small.name));(W/'PACKAGE_VERIFIED.json').write_text(json.dumps(dict(status='PASS_PACKAGE_INTEGRITY',assets=assets),indent=2)+'\n');print(json.dumps(dict(status='PACKAGED_ALL_720_WITH_REAL_DATA',assets=assets)),flush=True)
