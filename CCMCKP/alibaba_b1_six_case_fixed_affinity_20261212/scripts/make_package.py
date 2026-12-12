from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,tarfile,zipfile
W=Path(__file__).resolve().parent;S=W/'stage';C=W/'campaign';O=W.parent/'alibaba_b1_lattice_fix_20261212_work'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
z=json.loads((S/'COMPARISON.json').read_text(encoding='utf-8'));v=json.loads((S/'VALIDATION.json').read_text(encoding='utf-8'));assert v['status'].startswith('PASS_');assert json.loads((S/'SPREADSHEET_QA.json').read_text(encoding='utf-8'))['status'].startswith('PASS_')
def fmt(x,d=6):return '—' if x is None else f'{x:.{d}f}'
def pct(x):return '—' if x is None else f'{x*100:.6f}%'
def group(ci,arm):return next(g for g in z['groups'] if g['case_index']==ci and g['arm']==arm)
lines=['# B1修复版：六个算例、每版每例30次固定绑核对照','',
'已完成其余五例修复版150次，并补跑原版150次同资源对照；复用此前已完成的60类松约束两版各30次。主比较合计360次，历史原版180次仅作单独参考。','',
'成功指600秒内返回经独立审计、训练精确概率≥0.99的方案，既不等于已证明全局最优，也不等于未来窗一定达标。成功次数保留全部30次作为分母；成本和概率只对有效方案取均值，失败不填零。','',
'## 主结果：同资源原版 / 修复版','',
'表内每个“原版 / 修复版”均为固定绑核配对；概率按所有有效返回方案计算。成本是原数据处理方案冻结的相对代理，单位不是USD。','',
'| 算例 | T(ms) | 成功/30（原/修） | 成本均值（原/修） | 训练概率（原/修） | 未来概率（原/修） | 未来达标/30（原/修） |',
'|---|---:|---|---|---|---|---|']
for ci in range(1,7):
 a,b=group(ci,'original'),group(ci,'repaired');label=f"{a['m']}类×20物品×{a['L']}样本，{'紧' if a['intensity']=='tight' else '松'}"
 lines.append(f"| {label} | {a['T_ms']} | {a['valid']} / {b['valid']} | {fmt(a['cost_mean'],4)} / {fmt(b['cost_mean'],4)} | {pct(a['training_probability_mean'])} / {pct(b['training_probability_mean'])} | {pct(a['future_probability_mean'])} / {pct(b['future_probability_mean'])} | {a['future_pass_count']} / {b['future_pass_count']} |")
assert z['unique_controlled_selections']==6
assert all(p['cost_change'] in [None,0.0] for p in z['paired_rows'])
assert all(group(ci,'original')['future_probability_mean']==group(ci,'repaired')['future_probability_mean'] for ci in range(1,7))
lines+=['','修复版六例合计180/180次成功，同资源原版153/180次成功。新增五例两版均为30/30；60类松约束沿用上轮结果，为3/30→30/30。六例每例的成功返回选择向量完全一致，两版成本和训练/未来概率也一致。修复主要消除了CDF认证中的停滞，保持方案不变。修复版180次返回方案均在既有未来窗达到0.99。','',
'30次重复检验的是算法运行稳定性。同一方案使用同一份未来样本，其重复出现不等于获得了30套独立的未来验证数据。','',
'## 耗时与认证','', '| 算例 | 平均总耗时s（原/修） | 平均CDF耗时s（原/修） | CDF超时调用数（原/修） |','|---|---|---|---|']
for ci in range(1,7):
 a,b=group(ci,'original'),group(ci,'repaired');lines.append(f"| {a['m']}类，{'紧' if a['intensity']=='tight' else '松'} | {fmt(a['mean_seconds'],3)} / {fmt(b['mean_seconds'],3)} | {fmt(a['mean_CDF_seconds'],3)} / {fmt(b['mean_CDF_seconds'],3)} | {a['CDF_timeout_calls']} / {b['CDF_timeout_calls']} |")
lines+=['','预算为每次600秒，允许提前完成。平均总耗时包含失败运行；认证及清理均位于进程预算内。独立审计在全部新搜索完成后运行，其耗时不计入算法求解耗时。','',
'## 原版历史参考（资源条件不同）','', '| 算例 | 历史成功/30 | 成本均值 | 训练概率 | 未来概率 |','|---|---:|---:|---:|---:|']
for ci in range(1,7):
 a=group(ci,'historical_original');lines.append(f"| {a['m']}类，{'紧' if a['intensity']=='tight' else '松'} | {a['valid']} | {fmt(a['cost_mean'],4)} | {pct(a['training_probability_mean'])} | {pct(a['future_probability_mean'])} |")
lines+=['','历史60类松约束为1/30；上一轮固定绑核原版对照为3/30。两者是不同批次，不可混用。其余五例本次另跑原版同资源对照，因此主表不以历史数据代替原版对照。','',
'## 冻结协议与资源','',
'- 版本及二进制保持冻结：原版B1_v2_4_Eval_FFT_CDF_NoSubCap；修复版B1_v2_4_Eval_FFT_CDF_NoSubCap_IntLattice_FeasFirst。修复版采用整数格点精确CDF，并先认证本次自身候选中的可行方案，再改进成本。',
'- 门槛99/100，严格事件sum<T；每次600秒，搜索截止598秒，原生监督器硬保护599秒。未提高概率门槛，未更改数据、成本或约束。',
'- 每例固定种子20261211—20261240；每个种子两版使用同一CPU。奇数重复原版先跑，偶数重复修复版先跑，配对内部顺序执行。五例分批顺序运行，批间不重叠。',
'- 最多30个优化器，并固定30个不同物理核、每核一个逻辑CPU；Gurobi及OMP/BLAS单线程。CPU与上轮相同：[4,10,11,12,16,20,22,24,30,31,35,38,40,41,42,44,46,50,54,57,59,64,65,67,68,69,71,72,74,75]。',
'- 非独占服务器：固定亲和性并监测选定核、SMT兄弟核、内存和外部负载；不具备独占CPU/cgroup保证，耗时结论受同机负载影响。每进程地址空间上限12GiB，进程树RSS保护6GiB。',
'- 不从历史结果或未来窗导入方案，不跨运行共享认证缓存；失败保留，不按留出结果重选种子或重跑。原生输出、过程日志、监督器时钟与审计证据均保留。',
'- 所有新返回方案先封存并核验输入/源代码/二进制哈希，再进行未来评价。代表方案按训练精确有理成本最小选择，同成本按重复编号、选择向量排序，规则在运行前冻结；主表为所有有效方案均值。','',
'## 概率与数据含义','',
'训练窗为[0,1260000)ms，未来窗为[1260000,1800000)ms。训练输入为冻结的每物品L个样本；未来评价使用所选物品对应的全部未来样本池。每个返回方案只更换评价样本，选择向量不变。概率通过整数计数精确计算，JSON同时保存完整分子/分母与0.99达标标记；C++整数DP证书由独立打包多项式计数器复算，代表方案训练/未来计数再用普通整数DP交叉检查。','',
'未来概率是各类别所选物品的独立经验边际组合概率，不是同步完整业务请求的端到端观测频率。档位来自既有半合成构造，成本为相对代理。此任务验证算法修复，不能据此将数据描述为原生端到端P99生产SLA数据集。','',
'该未来窗在之前实验中已被评价过，本次是“同一留出窗上的修复验证”，不是新的未见数据盲测。未来数据未被本次优化器读取，未按未来结果调整门槛、预算、种子、输入或认证调度。','',
'## 文件与复现','',
'- B1_Six_Case_Fixed_Affinity_Comparison.xlsx：18行版本/资源汇总、540次明细、180个同种子配对；历史参考另列。',
'- ARM_SUMMARY.csv、CONTROLLED_360_RUNS.csv、HISTORICAL_180_RUNS.csv、ALL_540_RUNS.csv、PAIRED_180.csv：机器可读统计。完整精确概率与方案见COMPARISON.json。',
'- FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json、PROTOCOL.json、VALIDATION.json、RESOURCE_SUMMARY.json、SPREADSHEET_QA.json：方案封存、协议及验证。',
'- 本次原始记录压缩包只包含新增五例300次；case6此前60次原始记录及源代码/二进制从下列已发布资产复用，完整SHA见REUSED_EVIDENCE.json。',
'- scripts/：本次控制器、部署、收集、冻结、评价、验证、制表、打包和发布脚本。使用实际SSH/Gurobi环境，运行会检查重复启动，禁止覆盖冻结实验。','',
'[此前修复源码、测试与60类松约束对照](https://github.com/quanliangwen/1/tree/010c0a081789708752bbee590a27f481a4bfec78/CCMCKP/alibaba_b1_integer_cdf_fixed_affinity_20261212)；[数据构造与下载](https://github.com/quanliangwen/1/tree/fee633a7a2a5658251458a596a3741c7a8fec974/CCMCKP/alibaba_plan2_3d_stress_20261211)。','',
'远端核验：仓库文件核对Git对象；小资产公开完整下载核对SHA256。大原始记录资产核对GitHub存储摘要SHA256、字节数及公开首/中/尾字节范围，不声称已完整公开下载大资产。']
(S/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
for n in ['PROTOCOL.json','SEARCH_SEALED.json','FINAL.json']:shutil.copy2(C/n,S/n)
for n in ['PREPARE_LOG.txt','LAUNCH_LOG.txt','LAUNCH.json']:shutil.copy2(W/n,S/n)
reused=dict(case6_commit='010c0a081789708752bbee590a27f481a4bfec78',case6_comparison_sha256=sha(O/'stage/COMPARISON.json'),case6_validation_sha256=sha(O/'stage/VALIDATION.json'),case6_protocol_sha256=sha(O/'campaign/PROTOCOL.json'),case6_original_records_url='https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-b1-integer-cdf-fixed-affinity-20261212/B1_Integer_CDF_All_Controlled_Records_20261212.tar',case6_original_records_sha256='165ef53fc91ecab2af3a56fcc6ed8eb96cd1b28de4a908218565c1dde03d87dd',runtime_url='https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-b1-integer-cdf-fixed-affinity-20261212/B1_IntLattice_FeasFirst_Linux_x86_64_20261212.tar.gz',runtime_sha256='bee55e1b54157c017908f38e7c9c8d8c6f9374bb8fdc5748c9129239eadb8862',binary_sha256=v['binary_sha256'])
(S/'REUSED_EVIDENCE.json').write_text(json.dumps(reused,indent=2)+'\n');(S/'scripts').mkdir(exist_ok=True)
for p in W.iterdir():
 if p.suffix in ['.py','.mjs']:shutil.copy2(p,S/'scripts'/p.name)
assets=[]
raw=W/'B1_Five_Remaining_Cases_All_300_Records_20261212.tar'
assert not raw.exists()
with tarfile.open(raw,'w',dereference=True) as t:
 for folder in ['campaign','implementation','input_snapshots','validation']:
  for p in sorted((W/folder).rglob('*')):
   if p.is_file():t.add(p,arcname=p.relative_to(W).as_posix(),recursive=False)
 with (S/'README.md').open('rb'):t.add(S/'README.md',arcname='README.md',recursive=False)
small=W/'B1_Six_Case_Fixed_Affinity_Results_20261212.zip'
with zipfile.ZipFile(small,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as t:
 for p in sorted(S.rglob('*')):
  if p.is_file():t.write(p,p.relative_to(S).as_posix())
with zipfile.ZipFile(small) as t:assert t.testzip() is None
for p in [small,raw]:assets.append(dict(name=p.name,bytes=p.stat().st_size,sha256=sha(p)))
q=dict(status='PASS_PACKAGE_INTEGRITY',created_utc=datetime.now(timezone.utc).isoformat(),assets=assets,stage_files={p.relative_to(S).as_posix():dict(bytes=p.stat().st_size,sha256=sha(p)) for p in S.rglob('*') if p.is_file()})
(W/'PACKAGE_VERIFIED.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status=q['status'],assets=assets)))
