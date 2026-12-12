# B1整数格点CDF与认证调度修复：固定绑核对照

日期：2026-12-12。实例为`ALI3D_60_20_1800_`松约束，T=479ms。新版本`B1_v2_4_Eval_FFT_CDF_NoSubCap_IntLattice_FeasFirst`。

本轮修复版30次，加做同资源原版30次对照；原历史30次作为独立参考行保留。每次完整墙钟预算600秒，允许提前结束；接受门槛99/100、严格事件sum<T、训练样本和成本全部保持冻结定义。

|版本及资源条件|取得认证解/30|成本：有效均值|训练概率：有效均值|未来概率：有效均值|未来达标/30|平均总耗时s|平均CDF耗时s|
|---|---:|---:|---:|---:|---:|---:|---:|
|原版历史：混合共享资源|1/30|315.983405|99.02009560%|99.18456394%|1/30|598.744|NA|
|原版本轮：固定绑核，非独占|3/30|315.983405|99.02009560%|99.18456394%|3/30|598.343|529.331|
|修复版本轮：固定绑核，非独占|30/30|315.983405|99.02009560%|99.18456394%|30/30|62.295|4.113|

30组同种子配对：27组从未获解变为获解，3组两版均获解，0组反向退化。

成本与概率均值仅以有效认证方案为分母；未获方案的运行保留为空，不记成0成本或0概率。成功次数及未来达标次数分母始终为登记30次。未来达标/30同时反映能否在预算内返回方案及该方案的未来经验达标情况。历史行与本轮行资源条件不同，不能把历史到本轮的耗时或成功数变化全部归因于代码。

## 两处修复

1. **整数格点精确CDF。** 精确解析原始样本文本，仅当选定样本全部为非负整数且分配范围受支持时走整数动态规划；对整数和S与有理数阈值T，直接计数S<ceil(T)。对本实例就是S<479，不把恰好479计入。保留各项全部1800个观测及完整样本计数分母，直接形成下界=上界的点证书。接受仍为numerator×100≥denominator×99。
2. **认证先取得可行解，再改进成本。** 从本次搜索自己的候选档案中按FFT分数降序、成本升序、物品序号排序，依次用精确CDF认证，直到取得一个可行方案；然后沿用原有成本优先分层，认证更便宜候选，最终返回已认证池中成本最低的方案。FFT只排序，不能验收。没有引入历史方案、安全参考解或外部MIP起点。

一般非整数样本保留原有安全网格上下界路径。整数DP的1048576分配范围保护是资源边界；超出支持范围回退原路径，不把未判定转换成不可行。原版的Gurobi全局剩余时间策略、90秒CDF单调用上限、598秒搜索截止、2秒I/O预留、599秒原生硬保护保持一致。没有LSS。

源码仅改变5个代码文件：evaluation.hpp、evaluation.cpp、search.cpp、be_ro_search.cpp、main.cpp；后者包含版本标签更新。差异见`SOURCE_CHANGES.patch`。根目录`SOURCE_MANIFEST.json`是本修复版本的实际哈希清单；源码目录内历史CHECKSUMS/REVISION文件作为父版本来源证据保留。

## 固定资源与配对协议

- 用户明确授权非独占固定绑核。选择30个不同物理核心，每核仅选一个逻辑CPU；每个优化器及其子进程绑定该CPU，Gurobi Threads=1，OpenMP/BLAS/NumExpr线程均为1。
- 同一种子的原版和修复版使用同一个CPU，顺序执行；15个种子原版先，15个种子修复版先。种子20261211–20261240，不依据效果补跑。最大并行优化器数固定30。
- 每个进程地址空间上限12GiB，进程树RSS监测保护6GiB，约每2秒记录全局负载、可用内存、指定核心及SMT兄弟核忙碌度、活动运行及亲和性。RSS保护是周期监测，不等同于独占内存cgroup配额。
- 账号没有独占CPU/cgroup管理权限；外部任务仍可能竞争核心、缓存与内存带宽。因此本轮称为固定绑核的非独占实验，不称为专用机器或完全隔离实验。
- 全部60次优化退出并封存搜索输出后才启动独立审计；本轮自己的审计任务不与搜索竞争资源。

监测样本数331，亲和偏移0次，监测到的最大活动优化器30个；最小系统可用内存72.215GiB。完整CPU编号、配对顺序见`evidence/PROTOCOL.json`、`RESOURCE_SUMMARY.json`和`PAIRED_30.csv`。

## 校验与样本隔离

- 严格端点、恰好0.99、科学记数法大尾部、零值、有理数容量、非整数回退、分配保护及预算中断等8个单元场景通过。
- 34个冻结真实训练候选的C++点证书分子分母与独立整数计数逐位一致。
- 另有非正式集成检查（种子20261250，不属于正式30个种子）：约50.845秒正常结束，34次CDF调用均给出明确判定，两个方案进入认证池，最终成本315.9834049265929；完整行约束/KKT/私有FFT/调度重放与全部CDF证书的独立审计通过。该检查仅作软件集成验证，不混入正式统计。
- 正式每次均核对全样本输入、算法版本、所有行与见证、候选来源、认证调度、CDF整数证书及最终最低认证成本；两版分别重放对应原策略和修复策略。新策略不再用旧审计器任意0.1秒回收宽限判断完整预算，而核对原生完整进程600秒时钟及实际记录的包围时间；请求的CDF计算截止仍不得超过598秒。旧审计异常按原始记录保留。
- 原始代码、两版二进制、输入、协议在运行前后哈希冻结。本轮实际成功或失败记录全部保留，不按未来结果选择种子、修改门槛或重跑。
- 两版方案在`FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json`中冻结后，再统一计算后9分钟未来池的独立经验组合概率。代表方案各组按训练成本最小选定，平局按重复号和物品编号。所有有效正式方案都评价未来，不仅评价代表方案。
- 代表方案训练及未来概率用普通整数DP再独立复核，正式有效训练概率核对原生证书。两版训练概率均按同一精确计数口径复算，不将原版的CDF下界直接与修复版点概率比较；失败没有被填入未来概率。

**这次是对既有时间留出数据的修复验证。该未来窗在原实验中已评价过，不能将本轮再评价称为全新的未见盲测；修复代码与调度规则仅基于训练数据、数学边界反例和软件验证制定。**

## 解释范围

成本是冻结的相对代理，不是USD或云账单。概率是在各类别所选物品经验边际独立乘积分布下的P(总延迟<T)，不是已观测完整生产调用链的P99 SLA。30个优化种子衡量本轮求解重复性，共用同一未来池，不是30份独立未来数据集或总体概率置信区间。该数据仍是阿里云实测响应时间驱动的半合成压力基准。

本轮同时修复整数CDF与认证调度，因此比较估计的是组合修复效果，不将改善定量拆分为两个改动的独立贡献。新方法仍是原搜索框架的实现变体，不新增全局最优性保证。

## 文件

- `B1_Integer_CDF_Fixed_Affinity_Comparison.xlsx`：三组对照、90次记录及30组同种子配对。
- `ALL_90_RUNS.csv`、`ARM_SUMMARY.csv`、`PAIRED_30.csv`：机器可读汇总。
- `COMPARISON.json`：全部有效方案的精确概率分子分母、历史与本轮来源、CPU使用时间及CDF调用统计。
- `FROZEN_CURRENT_SCHEMES_BEFORE_FUTURE.json`：本轮读取未来池前的方案封存。
- `VALIDATION.json`、`RESOURCE_SUMMARY.json`：独立计数核验与资源监测摘要。
- `SOURCE_CHANGES.patch`、`SOURCE_MANIFEST.json`、`source/`：可审阅修复及源码快照。
- `evidence/`：协议、逐次审计、原生时钟、资源遥测、正式封存与集成测试记录。
- Release中的`B1_IntLattice_FeasFirst_Linux_x86_64_20261212.tar.gz`：本轮实际修复版Linux可执行程序、原生监督器与源码。
- Release中的`B1_Integer_CDF_All_Controlled_Records_20261212.tar`：60次原始输出的无损归档、两版实际二进制与完整原始证据。

原版二进制SHA256：`a176903559611a552d6a2e60dad33800ac4e5c2b9f0d51942faf43be496eba19`。
修复版二进制SHA256：`2eafaec77d9aa2374e10efbd9e20097693d970f0ce3df23a961ee0eea5f87f1f`。

[原历史实验](https://github.com/quanliangwen/1/tree/2a0c6d413321c161d85171882efb71d69dfb8c7f/CCMCKP/alibaba_plan2_b1_oos_20261212) · [29次失败诊断](https://github.com/quanliangwen/1/tree/ef2cf4c7bb61d74e5a040c8021d46d77a5550f66/CCMCKP/alibaba_b1_failure_diagnosis_20261212)

## 正式失败清单

|运行|原因|总耗时s|
|---|---|---:|
|original_r01|no_exact_CDF_accepted_solution; |598.442642|
|original_r02|no_exact_CDF_accepted_solution; |597.826963|
|original_r03|no_exact_CDF_accepted_solution; |598.443960|
|original_r04|no_exact_CDF_accepted_solution; |598.353189|
|original_r05|no_exact_CDF_accepted_solution; |598.444101|
|original_r06|no_exact_CDF_accepted_solution; |598.343520|
|original_r07|no_exact_CDF_accepted_solution; |598.448579|
|original_r08|no_exact_CDF_accepted_solution; |598.354350|
|original_r09|no_exact_CDF_accepted_solution; |598.438779|
|original_r11|no_exact_CDF_accepted_solution; |598.442227|
|original_r13|no_exact_CDF_accepted_solution; |598.460993|
|original_r14|no_exact_CDF_accepted_solution; |597.817654|
|original_r15|no_exact_CDF_accepted_solution; |598.531662|
|original_r16|no_exact_CDF_accepted_solution; |598.641816|
|original_r17|no_exact_CDF_accepted_solution; |598.511032|
|original_r19|no_exact_CDF_accepted_solution; |598.465436|
|original_r20|no_exact_CDF_accepted_solution; |598.113342|
|original_r21|no_exact_CDF_accepted_solution; |598.471238|
|original_r22|no_exact_CDF_accepted_solution; |598.353960|
|original_r23|no_exact_CDF_accepted_solution; |598.529246|
|original_r24|no_exact_CDF_accepted_solution; |598.358827|
|original_r25|no_exact_CDF_accepted_solution; |598.474504|
|original_r26|no_exact_CDF_accepted_solution; |598.356418|
|original_r27|no_exact_CDF_accepted_solution; |598.480991|
|original_r28|no_exact_CDF_accepted_solution; |598.343341|
|original_r29|no_exact_CDF_accepted_solution; |598.453778|
|original_r30|no_exact_CDF_accepted_solution; |598.348423|