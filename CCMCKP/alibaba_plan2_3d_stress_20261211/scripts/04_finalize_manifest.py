from common_3d import *
import shutil
source_guard()
env=read(ROOT/'metadata/STEP0_ENVIRONMENT.json');s1=read(ROOT/'metadata/STEP1_SCAN_TRAIN_7SHARDS.json')
s2=read(ROOT/'metadata/STEP2_POOLS_AND_HOLDOUT.json') if (ROOT/'metadata/STEP2_POOLS_AND_HOLDOUT.json').exists() else None
s3=read(ROOT/'metadata/STEP3_BUILD_AND_SLA.json') if (ROOT/'metadata/STEP3_BUILD_AND_SLA.json').exists() else None
complete=bool(s3 and s3['status']=='PASS');selected=read(ROOT/'metadata/SELECTION_FROZEN_3D.json') if (ROOT/'metadata/SELECTION_FROZEN_3D.json').exists() else None
ladder=s1['DP_ladder']
if (ROOT/'metadata/TRAINING_LADDER_INDEPENDENT_AUDIT.json').exists():
 ladder=[{k:q[k] for k in ['L_min','passing_services']} for q in read(ROOT/'metadata/TRAINING_LADDER_INDEPENDENT_AUDIT.json')['ladder']]
deviations=[
 dict(item='Historical baseline parent missing',decision='Original verifier CLI failure disclosed; unmodified verify() self-check passed; parent comparison not fabricated'),
 dict(item='GCC4.9.2 compiler',decision='Scanner compiled C++11 because no C++17 feature is needed; solver source unchanged'),
 dict(item='Output location',decision='Temporary workspace E:/codex; formal delivery GitHub quanliangwen/1 CCMCKP per user AGENTS'),
 dict(item='Coarse Top120',decision='No arbitrary top120 cap; retain all services meeting necessary rough thresholds so no exact-eligible service is lost'),
 dict(item='Chronological order versus literal prefix',decision='Freeze one RNG permutation; verify prefix selections and nested source-row sets; sorted sample text is not claimed to be a literal prefix'),
 dict(item='Step0 hashing and old baseline verification',decision='These are integrity audits, not training selection; Step1 guards block future archives; Step3 blocks raw and holdout inputs')]
write(ROOT/'metadata/IMPLEMENTATION_NOTES.json',dict(status='DISCLOSED',notes=deviations))
if complete:
 with (ROOT/'数据索引.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
 future={(q['dm'],q['tier']):q for q in s2['tiers']}
 for q in rows:
  canonical=ROOT/q['canonical_holdout_file'];alias=ROOT/q['holdout_file'];alias.parent.mkdir(parents=True,exist_ok=True)
  if not alias.exists():os.link(canonical,alias)
  assert alias.samefile(canonical)
  fq=future[q['dm'],int(q['tier_j'])];q['holdout_n']=fq['holdout_n'];q['holdout_sha256']=fq['holdout_sha256']
 with (ROOT/'数据索引.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
status='PASS_CONSTRUCTION' if complete else ('STOPPED_TRAINING_QUALIFICATION_GATE' if s1['status']!='PASS' else 'STOPPED_FUTURE_QUALIFICATION_GATE')
info=dict(schema='Alibaba_CCMCKP_Plan2_3DStress_v1',status=status,algorithm_runs_started=0,training_window_ms=[0,1260000],future_window_ms=[1260000,1800000],
          training_shards=list(range(7)),future_shards=[7,8,9],raw_files=env['raw_files'],original_source_modified=False,
          used_raw_files=[f'CallGraph_{k}.tar.gz' for k in range(10)],metrics_used_for_cost=False,
          source_row_encoding='(uint64(shard_id)<<32) | one_based_CSV_data_record_index_excluding_header',
          source_manifest_sha256=env['source_manifest_sha256'],training_cross_shard_duplicates_removed=s1['train_cross_shard_duplicates_removed'],
          future_cross_shard_duplicates_removed=s2['future_cross_shard_duplicates_removed'] if s2 else None,
          selected_services=60 if selected else 0,options_per_service=20,L_large=selected['L_large'] if selected else None,
          training_DP_ladder=ladder,formal_instances=3 if complete else 0,formal_cases=6 if complete else 0,
          minimum_future_count=s2['future_count_summary']['min'] if s2 else None,
          insufficient_future_tiers=len(s2['insufficient_future_tiers']) if s2 else None,
          SLA_status='PASS_EXACT_INDEPENDENT_EMPIRICAL_PRODUCT' if complete else 'NOT_CONSTRUCTED_DUE_TO_PRESCRIBED_GATE',
          academic_scope='Trace-driven semi-synthetic observed-leaf serial combination; not an observed end-to-end production chain',
          item_scope='Training-only ordered whole-Pod tiers; not actual selectable resource settings',
          cost_scope='Synthetic inverse(mean+populationSD) relative proxy with seeded noise; not USD tariff',
          probability_scope='Independent empirical product with strict sum<T; no genuine joint or population confidence guarantee',
          baseline_historical_parent='Unavailable; current frozen dataset self-check passed',
          independent_validation_report='交付校验结果.json',
          sources_in_archive='Raw archives referenced by official URL and frozen SHA256; omitted from processed-data downloads to avoid duplication')
write(ROOT/'DATASET_METADATA.json',info)
text=['# 阿里云方案2三维压力测试数据处理结果','',f'处理状态：**{status}**。优化算法运行次数：0。','',
      '原始文件只读；未修改用户提供的冻结目录。正式交付使用 GitHub CCMCKP 任务目录，E:/codex 为临时工作区。','',
      '## 构造定义','',
      '训练窗口为前21分钟的分片0至6，未来窗口为后9分钟的分片7至9。先冻结训练微服务和20个整Pod档位，再开放未来数据分析。时长单位为毫秒。','',
      '10个CallGraph文件用于叶节点时延；MSMetricsUpdate_0仅保留原始来源，不参与本方案的代理成本计算。','',
      '这是基于真实叶节点时延的半合成压力测试。类别是微服务，物品是训练统计排序后的Pod组；物品不是可部署云资源配置。成本是相对代理值，容量是训练数据冻结值，均不冒充生产费用或原生端到端SLA。','',
      '## 训练资格结果','',f'精确去重后满足五条硬条件的候选服务数：{s1["candidate_count"]}。',
      f'跨训练分片重复记录移除：{s1["train_cross_shard_duplicates_removed"]}。','',
      '| 每档最低训练样本 | 可分成20档的服务数 |','| --- | ---: |']
text += [f'| {q["L_min"]} | {q["passing_services"]} |' for q in ladder]
if selected:text += ['',f'按预登记优先级冻结 L_large={selected["L_large"]}，60个服务、1,200档。']
if s2:text += ['', '## 留出资格结果','',f'1,200档未来样本量：{s2["future_count_summary"]}。',f'低于300条的冻结档数：{len(s2["insufficient_future_tiers"])}。未因留出结果修改训练冻结。']
if complete:
 text += ['', '## 六个冻结案例','', '| 实例 | 紧时限 ms | 松时限 ms |','| --- | ---: | ---: |']
 text += [f'| {q["instance"]} | {q["SLA"]["T_tight"]} | {q["SLA"]["T_loose"]} |' for q in s3['instances']]
 text += ['', '仅 processed/benchmarks 可交给优化程序；留出数据独立保存在 processed/holdout 和 future_pools 中。',
          'B1_v2_4_Eval_FFT_CDF_NoSubCap已完成最小及最大规模的原生读取与ExactOracle评价冒烟；原二进制与既有冻结协议一致，没有运行BE_RO优化或Polish搜索。详见 metadata/NATIVE_SMOKE.json。',
          '列主序 factor_id=j*m+i。样本来自同一确定性无放回抽样排列的前缀；按时间排序后的文本满足来源集合嵌套，不是字面文本前缀。',
          '', '独立验收：python -B 验证本地数据.py --report 交付校验结果.json。需要13个原始文件位于 raw/，以及原冻结目录仍可用于零污染复核。']
else:
 text += ['', '**未通过方案门槛，因此未发布合格的三个规模六个案例。未降低硬条件、未拆分Pod、未扩充观测，也未启动优化器。**',
          '', '本包是构造与资格审计结果，不能当作已经验收通过的CCMCKP输入。详细条件与未通过项见 metadata/STEP1_SCAN_TRAIN_7SHARDS.json 和 STEP2_POOLS_AND_HOLDOUT.json（如已到该步骤）。']
text += ['', '## 原验收器限制及工程说明','',
         '原验收器主入口引用的历史父版本目录已不存在。已直接调用原文件中未修改的verify函数，对当前冻结版4913个登记文件、叶节点及去重、时间隔离、样本、成本和8个原SLA案例完成自检；历史父版本差异复核未假称完成。',
         'GCC4.9.2使用C++11编译扫描器，核心24字节Observation保持不变；候选统计模式额外附加4字节Pod索引。未修改求解器源码。',
         '原始哈希核验和旧数据完整性审计属于Step0例外；训练选择脚本禁止读取未来原包，SLA脚本禁止打开raw及留出目录。',
         '', '## 下载与原始文件重新关联','',
         '完整下载资产见 https://github.com/quanliangwen/1/releases/tag/ccmckp-alibaba-plan2-3d-20261211 。',
         '解压到独立目录后，可运行 python -B scripts/rehydrate_raw.py --source 原冻结版目录，核验并关联13个原文件；同盘使用硬链接，不修改源文件。',
         '', '完整原始文件未重复装入压缩包。来源、大小和SHA256见 DATASET_METADATA.json；用户本机原数据仍保留。',
         '数值验证状态见交付校验结果.json。脚本不会把半合成基准的独立经验乘积概率称为真实业务P99。','']
(ROOT/'README_数据说明.md').write_text('\n'.join(text),encoding='utf-8')
(ROOT/'README.md').write_bytes((ROOT/'README_数据说明.md').read_bytes())
manifest={};cache={}
for p in sorted(ROOT.rglob('*')):
 if not p.is_file() or p.name in ['SHA256SUMS.json','交付校验结果.json']:continue
 s=p.stat();key=s.st_dev,s.st_ino,s.st_size
 if key not in cache:cache[key]=sha(p)
 manifest[p.relative_to(ROOT).as_posix()]=dict(bytes=s.st_size,sha256=cache[key])
write(ROOT/'SHA256SUMS.json',manifest)
print('FINALIZED',status,'registered_files',len(manifest),flush=True)
