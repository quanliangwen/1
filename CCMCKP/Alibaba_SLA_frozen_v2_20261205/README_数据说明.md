# Alibaba 微服务 CCMCKP 数据：SLA 修正冻结版 v2

本版本只修正 SLA 阈值、当前测试清单及相关元数据。原始数据、训练样本、成本、列主序映射、分布描述、训练池和未来留出池逐字节保持 v1 内容。未运行优化求解器。

## 正式阈值

| 实例 | L_safe | U_cheap | T_tight (ms) | T_loose (ms) |
|---|---:|---:|---:|---:|
| ALI_10_10_500_ | 185 | 287 | 211 | 242 |
| ALI_20_10_500_ | 213 | 341 | 245 | 284 |
| ALI_30_10_500_ | 225 | 368 | 261 | 304 |
| ALI_50_10_500_ | 269 | 555 | 341 | 427 |

严格事件为 sum < T。每类从 10 个档位中选择一项；每项保留原 500 条整数毫秒训练样本。安全参考解按 mean+2.33*populationSD 最小选取，低价参考解按冻结成本最小选取，均以 factor_id 作为平局规则。

L_safe 是安全参考解达到 0.995 的最小正整数阈值，U_cheap 是低价参考解达到 0.950 的最小正整数阈值。T_tight=ceil((3*L_safe+U_cheap)/4)，T_loose=ceil((9*L_safe+11*U_cheap)/20)。使用 Python 任意精度整数计数卷积，以 500**m 为分母；门槛比较采用整数交叉相乘，概率小数仅用于展示。高于截断点的正整数尾部不进入累计计数，但完整保留在分母和原始训练文件中。

全部 8 例均通过安全参考解概率 >=0.995、低价参考解概率 <0.950 的门禁。该门禁证明参考解之间存在可行性差异，不能单独证明必须改变多个环节或证明实例求解难度。所有概率均针对独立经验边际乘积分布，不是实际相关调用图联合概率或总体分布保证。

## 文件组织

- raw/：13 个原始文件，保持只读，禁止解压覆盖。
- processed/benchmarks/ALI_*/：训练输入与新版 instance_meta.json。正式求解只读 cost.txt、node_to_factor.pkl、*_sample.txt；不读取参考解作为热启动。
- processed/benchmarks/CASES.json：8 个正式阈值及精确通过率。BENCHMARK_MANIFEST.json 覆盖训练目录的全部文件。
- processed/holdout_by_service/：500 个规范未来留出文本；processed/holdout/ 下 1100 个别名与其内容相同，仅用于求解后评估。
- processed/cleaned_training_pools/、processed/future_pools/：冻结的训练/未来池，含时间及原始记录来源。
- 数据索引.csv：1100 个训练选项及其规范未来留出文件映射，保持 v1 原件。
- metadata/STEP2_SLA_FROZEN_V2.json、STEP3_VALIDATION_V2.json：当前 SLA 审计，状态 PASS。
- metadata/PARENT_V1_SHA256SUMS.json：原 v1 完整性清单原件。旧 STEP2_BUILD.json、STEP3_VALIDATION.json 等是历史证据，旧 BLOCKED 状态不代表当前 v2 状态。
- metadata/USER_SLA_FREEZE_PLAN.md：用户提供的修正方案原件。
- scripts/05_freeze_sla_v2.py：只读训练样本进行 SLA 计算，禁止打开未来/留出文件。冻结目录内不可直接运行写入脚本；重算应使用独立工作副本。
- scripts/ 中其他脚本保留 v1 原件，是历史处理记录，部分引用旧工作区布局，勿直接在冻结目录执行。

## 基线异常与处理

v1 的 4857 个清单文件全部通过 SHA256 与大小核验。原元数据宣称 1100 个留出别名为硬链接，但本次操作前实际全部是内容相同的独立副本。原验证脚本因此在 samefile 断言失败，不能声称原脚本 PASS。

本次没有修改 v1 文件、脚本、元数据或链接结构。metadata/V1_BASELINE_CONTENT_AUDIT.json 如实保留差异。在 v2 临时工作区内将 1100 个别名链接到规范留出文件，文件字节保持不变。跨卷复制或部分解压工具可能将链接转为独立副本；新版验证器以内容哈希为准，并单独报告物理链接数量。

## 数据范围与验证

训练窗 [0,90000) ms，未来窗 [90000,1800000) ms。未来池共有 25,582,945 条观测，500 档每档至少 1248 条。分档、成本、样本与阈值计算不使用未来表现。

这些是生产追踪时延驱动的半合成串联求和基准，未确认各微服务来自同一真实串联关键路径。成本是训练统计量生成的相对代理成本，并非实际云账单。数据清洗及研究边界沿用 v1，本次不重做清洗或分档。

在解压后的目录运行：

```powershell
python "验证本地数据.py"
```

验证器只读，检查完整清单、所有未变文件与父清单一致、8 例独立精确整数卷积、未来 TXT 与 NPZ 的逐值对应、列主序和样本数量。可用 --source 指定 v1 路径额外校验原目录未变；可用 --report 指定交付校验结果.json 输出报告。SHA256SUMS.json 和可再生成的交付校验结果.json 不纳入清单自身，防止循环哈希。

正式标定全程未读取未来数据；完整性验证为检查数据可读取未来文件，两者用途分离。源数据出处：https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022
