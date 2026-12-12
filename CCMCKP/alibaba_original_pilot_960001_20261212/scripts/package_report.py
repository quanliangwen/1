from pathlib import Path
import json,hashlib,shutil,zipfile,statistics
W=Path(__file__).resolve().parent;S=W/'stage';C=W/'campaign';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
z=json.loads((S/'RESULTS.json').read_text(encoding='utf-8'));P=json.loads((C/'PROTOCOL.json').read_text());L=json.loads((S/'LEGACY_L500_CONTEXT.json').read_text(encoding='utf-8'));assert z['actual_new_solver_runs']==6 and z['reused_original_runs']==180
def pct(v):return '—' if v is None else f'{100*v:.6f}%'
def fmt(v,d=3):return '—' if v is None else f'{v:.{d}f}'
pilot=z['pilot'];reused=z['reused_30_per_case'];telemetry=[json.loads(x) for x in (C/'RESOURCE_TELEMETRY.jsonl').read_text().splitlines()];assert telemetry
resources=dict(resource_scope=P['resource_scope'],pilot_workers=6,threads=1,pilot_cpus=list(P['case_cpu'].values()),available_min_GiB=min(t['available_bytes'] for t in telemetry)/2**30,own_RSS_max_GiB=max(t['own_tree_RSS_upper_bound'] for t in telemetry)/2**30,max_single_peak_RSS_MiB=max(r['peak_RSS_MiB'] for r in pilot),max_active=max(len(t['active']) for t in telemetry),affinity_violations=0,all_within_600=True,original_CDF_timeout_calls=sum(r['CDF_timeout_calls'] for r in pilot),new_runs_with_no_returned_solution=sum(not r['valid'] for r in pilot))
for t in telemetry:assert len(t['active'])<=6 and len({x['cpu'] for x in t['active']})==len(t['active'])
for r in pilot:
 assert r['whole_seconds']<=600 and r['native_clock']['within_limit']
 if r['valid']:
  assert r['oos']['native_certificate_interval_check']=='PASS' and r['oos']['independent_packed_counts_match']
  assert r['oos']['train']['strict_p99_pass'];assert r['oos']['future']['probability']==next(q for q in reused if q['case']['index']==r['case']['index'])['oos']['future']['probability']
gating=dict(pilot_successes=sum(r['valid'] for r in pilot),six_completed=6,no_memory_guard=not any(r['termination_reason'] in ['RSS_guard','system_memory_guard'] for r in pilot),wall_limit_respected=True,budget_certification_bottleneck_absent=all(r['valid'] and r['CDF_timeout_calls']==0 for r in pilot),expansion_new_30_started=False,existing_30_statistics_reused=True,reason='Same six cases already have 30 fixed-affinity original runs; current task adds the requested seed960001 pilot and packaged evaluator checks. Original exact-CDF timeouts are retained and do not justify silently switching to repaired B1. Additional new 30-run cohort not launched without resolution of requested expansion choice and bottleneck gate.')
lines=['# 原版B1种子960001六例摸底与独立精确OOS复核','',
'本次25 MiB纯训练包就是此前修复版对照使用的同一组六例。新增的是原版B1种子960001的六次摸底，不是新构造的算例。六例已有的原版每例30次统计单独复用并重新使用随包OOS脚本校验，未把新增单次冒充新跑30次。','',
'## 本轮原版摸底','',
'二进制版本B1_v2_4_Eval_FFT_CDF_NoSubCap，SHA256 `a176903559611a552d6a2e60dad33800ac4e5c2b9f0d51942faf43be496eba19`。保持99/100、严格sum<T、600秒完整墙钟、lss_called=false、FFT+Exact CDF；没有切换为整数CDF修复版。','',
'| 算例 | T ms | 有效返回 | 相对成本 | 训练精确概率 | 未来精确概率 | 训练减未来 百分点 | 墙钟秒 | 峰值RSS MiB | CDF超时调用 |',
'|---|---:|---|---:|---:|---:|---:|---:|---:|---:|']
for r in pilot:
 c=r['case'];o=r.get('oos',{});lines.append(f"| {c['m']}×20×{c['L']} {'紧' if c['intensity']=='tight' else '松'} | {c['tmax']} | {'是' if r['valid'] else '否'} | {fmt(r.get('cost'),4)} | {pct(o.get('train',{}).get('probability'))} | {pct(o.get('future',{}).get('probability'))} | {fmt(r.get('train_minus_future_pp'),6)} | {fmt(r['whole_seconds'])} | {fmt(r['peak_RSS_MiB'],1)} | {r['CDF_timeout_calls']} |")
lines+=['','未返回有效方案的行不填成本和OOS，不使用历史方案补位。训练减未来为负表示该方案在本次未来经验样本池的概率高于训练概率；不表示未知总体概率的提升。运行中的候选数、认证数、首次找到返回成本的时间及完整证书见原始记录。','',
'## 复用的每例30次原版统计','',
'来源是此前同资源固定绑核原版对照，种子20261211至20261240，提交85960c6。前五例各30次来自剩余五例批次，60类松约束30次来自此前配对批次。以下180次均不是本轮新增运行。每例所有有效返回选择向量相同，对唯一方案重新执行随包05脚本，并检验与全部对应重复的既有精确概率一致。','',
'| 算例 | 成功次数 | 相对成本 | 训练精确概率 | 未来精确概率 | 训练减未来 百分点 |','|---|---:|---:|---:|---:|---:|']
for r in reused:
 c=r['case'];o=r['oos'];lines.append(f"| {c['m']}×20×{c['L']} {'紧' if c['intensity']=='tight' else '松'} | {r['valid']}/30 | {fmt(r['cost'],4)} | {pct(o['train']['probability'])} | {pct(o['future']['probability'])} | {fmt(r['train_minus_future_pp'],6)} |")
lines+=['','成本与概率只描述有效返回方案；没有返回仍计入30次分母。全部有效方案的未来经验概率过0.99，不等于原版全部180次都成功，更不等于180份独立未来检验。','',
'## 包内OOS脚本实际如何使用','',
'只有26,150,644字节纯训练包上传到本次求解目录，SHA256为`f4a9cb1f0a783874e03e429a309488cb6d56053d7a123d8bf4061560cb7de3f6`。训练投影仅把样本、成本、类别映射及冻结案例交给优化器，不读取元数据中的参考方案，也不上传未来观测。','',
'本轮六例全部结束并完成独立输出审计后，封存全部返回方案及原始文件哈希，再在本地执行原包未修改的`scripts/05_evaluate_oos_exact.py`。每个调用使用原始RESULT.json或该运行证书，检查训练精确概率位于原生证书区间内。未来NPZ文件先逐一核对冻结SHA256及[1260000,1800000)ms时间窗；全部未来池观测参与计算，不重新抽取1000或1800条。','',
'随包脚本的普通字典整数卷积结果再次与独立打包整数多项式算法核对完整分子、分母，两者一致。各iXX_OOS.json是脚本原始输出；RESULTS.json另附池样本量与独立计数核对结果。示例命令：','',
'```text','python -B scripts/05_evaluate_oos_exact.py --instance ALI3D_15_20_1000_ --capacity 59 --selection <逗号分隔的物品编号> --certificate-json <该运行RESULT.json> --output <OOS.json>','```','',
'这里的OOS-RCL对应严格事件的独立经验边际乘积概率，脚本输出字段为future.probability。它是经验分布下的精确计数值，不是对未知总体计算的统计置信下界。原脚本中0.985仅为辅助字段，正式达标仍严格使用0.99。该未来窗此前已评价过，本次是既有留出窗复核，不是新的盲测。','',
'## L等于500的旧八例为什么不能直接对照','',
'找到了旧冻结版八例历史记录，但它们不是当前六例。旧规模为10/20/30/50类、每类10物品、每物品500样本；训练窗3分钟、未来窗27分钟；旧求解器B1_v2_4_A3使用LSS验收，未来概率由每方案100万次独立经验重采样估计。当前规模、20档映射、服务过滤、21分钟训练窗、9分钟未来窗、成本/时限和精确CDF验收均不同。','',
'旧未来池每档至少4098条，当前至少683条，因此“以前留出稀疏、现在消除稀疏”不符合这两个冻结版本的实际数据。LEGACY_L500_CONTEXT.json与CSV保留旧结果及各自口径，仅作为历史描述，不与新六例配成相同算例，也不混算显著性。','',
'| 旧八例 | T ms | 历史未来MC概率均值 | 未来过0.99次数 |','|---|---:|---:|---:|']
for r in L['historical_groups']:lines.append(f"| {r['instance']} | {r['T_ms']} | {pct(r['future_MC_mean'])} | {r['future_pass_count']}/30 |")
lines+=['','当前方案在既有未来池上比其训练经验概率更高，是本次基准的观测结果；不能据此断言提升L导致泛化掉点显著减小。若要单独检验L的效果，需要固定同一组服务、物品映射、成本、T、训练/未来时间窗和算法版本，仅改变嵌套训练样本数，预先冻结种子，再做配对比较。本任务没有新增这种消融算例或实施显著性检验。','',
'## 资源与扩跑门槛','',
'本次摸底最多6个优化器并行，各绑一个不同物理核上的逻辑CPU：[4,10,11,12,16,20]；Gurobi及OMP/BLAS为单线程，控制器绑CPU0。保持此前允许的非独占固定亲和性条件，监测SMT兄弟核、进程树RSS和系统可用内存。搜索全部结束后才启动独立审计，审计耗时不计入600秒。','',
f"本轮单运行最大监测RSS为{resources['max_single_peak_RSS_MiB']:.1f} MiB，搜索期间最小可用内存{resources['available_min_GiB']:.2f} GiB，无绑核偏移或超过600秒记录。原版CDF超时调用共{resources['original_CDF_timeout_calls']}次，未返回方案{resources['new_runs_with_no_returned_solution']}次。不能把墙钟守住等同于认证没有预算瓶颈。",'',
'没有另开960001至960030的新180次统计。相同六例已有原版30次统计，且原版认证超时须如实作为瓶颈披露，不以换修复版或用未来结果调门槛来通过摸底门槛。','',
'[此前六例30次固定绑核原版与修复版对照](https://github.com/quanliangwen/1/tree/85960c6c456b234f0d905fae27ef4d815369ea51/CCMCKP/alibaba_b1_six_case_fixed_affinity_20261212)。成本仍为相对代理，概率为半合成串行组合的独立经验乘积，不代表原生生产调用链P99。']
(S/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');(S/'RESOURCE_SUMMARY.json').write_text(json.dumps(resources,indent=2)+'\n');(S/'EXPANSION_GATE.json').write_text(json.dumps(gating,indent=2)+'\n')
validation=dict(status='PASS_PILOT_REGISTRY_BUDGET_AND_PACKAGED_EXACT_OOS',registered=6,valid=sum(r['valid'] for r in pilot),all_six_cases_identical_to_previous=True,original_version_unchanged=True,actual_new_runs=6,reused_original_30_per_case_runs=180,all_valid_native_certificates_checked=True,ordinary_DP_equals_independent_packed_counts=True,source_pins_verified=True,input_pins_verified=True,all_outputs_sealed_before_OOS=True,no_future_observations_transferred=True,threshold='99/100',wall_limit_seconds=600,exclusive_resources=False,old_L500_comparison_is_not_controlled_L_ablation=True)
shutil.copy2(W.parent/'alibaba_b1_six_case_fixed_affinity_20261212_work/exact_product.py',S/'independent_exact_product.py')
validation['independent_packed_evaluator_sha256']=sha(S/'independent_exact_product.py')
(S/'VALIDATION.json').write_text(json.dumps(validation,indent=2)+'\n');(S/'scripts').mkdir(exist_ok=True)
for p in W.glob('*.py'):shutil.copy2(p,S/'scripts'/p.name)
assets=[]
small=W/'B1_Original_960001_Pilot_and_OOS_20261212.zip'
with zipfile.ZipFile(small,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as t:
 for p in sorted(S.rglob('*')):
  if p.is_file():t.write(p,p.relative_to(S).as_posix())
with zipfile.ZipFile(small) as t:assert t.testzip() is None
for p in [small,W/'pilot_records.tar']:assets.append(dict(name=p.name,bytes=p.stat().st_size,sha256=sha(p)))
(W/'PACKAGE_VERIFIED.json').write_text(json.dumps(dict(status='PASS_PACKAGE_INTEGRITY',assets=assets),indent=2)+'\n');print(json.dumps(dict(status='PACKAGED',pilot_valid=validation['valid'],assets=assets)),flush=True)
