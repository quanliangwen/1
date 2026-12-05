# Alibaba 微服务 CCMCKP 数据集 SLA 阈值修正与冻结操作文档（v1 $\to$ v2）

**文档日期**：2026-12-05  
**原始只读基线目录（严禁原地修改）**：  
`E:\CCMCKP\10.28\统一\B1\数据处理\Alibaba_微服务数据_原始与处理后_20261205`  
**目标新建交付目录**：  
`E:\CCMCKP\10.28\统一\B1\数据处理\Alibaba_微服务数据_SLA修正冻结版_v2_20261205`

---

## 1. 当前数据唯一存在的问题与修改边界

### 1.1 问题根因（已通过精确整数卷积核验）
原交付目录（v1）的数据清洗、90 秒时间防泄漏隔离、50 微服务 × 10 Pod 档位划分、500 条训练抽样、列主序 `node_to_factor.pkl`、代理成本 `cost.txt` 以及 2,558 万条未来留出集 **全部合格，无需重做**。

**唯一导致 `STEP3_VALIDATION.json` 报 `BLOCKED` 的问题**在于原 SLA 阈值 $T_{\max}$ 标定公式被单个极端重尾项拉偏：
- 50 个微服务中，49 个微服务的单档 P99 时延仅在 `1 ~ 314 ms`；唯独 `class 3`（`MS_41385`）的 `tier 9`（`cost = 0.54`，最便宜项）在训练集中有约 `1.5%` 的 15 秒超时尖峰（`P99 = 15,292 ms`，`max = 15,980 ms`）；
- 原 `Q99_safe + 0.25/0.55 * (Q99_cheap - Q99_safe)` 公式将 4 个规模的 `T_tight` 全拉到了 `~4,000 ms`、`T_loose` 全拉到了 `~8,500 ms`；
- 在 `4,000 / 8,500 ms` 下，其余 49 个微服务全选最便宜档也远不超标，**整个多维背包会退化为“仅需替换 class 3 单一项”的 1 维平凡问题**（且最便宜参考解通过率达 `98.0% ~ 98.5%`，未过非平凡门禁）。

### 1.2 严格单一变量修改红线
本次从 v1 升级到 v2，**只改 SLA 阈值 $T_{\max}$ 及其对应的元数据与校验清单，其余一切 100% 逐字节冻结不变**：
- **严禁原地改动 v1 目录**（v1 受 `SHA256SUMS.json` + `验证本地数据.py` 锁定，任何原地改动或新增文件都会破坏 v1 校验）；
- **100% 逐字节不变**：13 个 `raw/` 原始压缩包、全部 `processed/benchmarks/ALI_*` 下的 `node_to_factor.pkl`、`cost.txt`、`*_sample.txt`、`*_dist.txt`、全部 `processed/holdout/`、`processed/holdout_by_service/`、`processed/cleaned_training_pools/`、`processed/future_pools/`；
- **严禁读取任何未来留出数据（`holdout` / `future_pools`）来参与新 $T_{\max}$ 计算**；
- **严禁运行任何优化求解器来反推 $T_{\max}$**。

---

## 2. 修正后的正式 SLA 标定口径（全局统一、零特判、精确整数卷积）

### 2.1 统一数学公式（适用于全部 4 个规模，零算例特判）
由于全部训练样本 `rt` 均为精确正整数（ms），对每个规模 $m \in \{10, 20, 30, 50\}$，**仅使用训练集 500 条样本的精确离散整数卷积**（严格事件 $\sum_{i=0}^{m-1} w_i < T$，消除蒙特卡洛抽样噪声）：

1. **两个零求解器参考解**（沿用 v1 定义，完全不变）：
   - **安全参考解 $x^{\mathrm{safe}}$**：每类选训练集 $\mu_{ij} + 2.33\,\sigma_{ij}$ 最小项；
   - **低价参考解 $x^{\mathrm{cheap}}$**：每类选 `cost.txt` 中成本 $c_{ij}$ 最小项。
2. **精确整数上下锚点**（彻底避开单点 15 秒尖峰对 `Q99_cheap` 的污染，同时避免 `Q90_cheap` 在 `ALI_10` 上低于 `Q995_safe` 的倒挂）：
   - 下锚点：$L_{\mathrm{safe}} = \min\{T \in \mathbb{Z}_+ : \mathbb{P}_{\mathrm{train}}^{\mathrm{exact}}(\text{sum}(x^{\mathrm{safe}}) < T) \ge 0.995\}$
   - 上锚点：$U_{\mathrm{cheap}} = \min\{T \in \mathbb{Z}_+ : \mathbb{P}_{\mathrm{train}}^{\mathrm{exact}}(\text{sum}(x^{\mathrm{cheap}}) < T) \ge 0.950\}$
3. **统一 `25% / 55%` 插值并向上取整为整数 ms**（与原论文 `LAB / APP` 全整数 $T_{\max}$ 口径一致）：
   $$T_{\mathrm{tight}} = \lceil L_{\mathrm{safe}} + 0.25\,(U_{\mathrm{cheap}} - L_{\mathrm{safe}}) \rceil, \qquad T_{\mathrm{loose}} = \lceil L_{\mathrm{safe}} + 0.55\,(U_{\mathrm{cheap}} - L_{\mathrm{safe}}) \rceil$$
4. **双非平凡准入门禁（全部 8 例均须严格通过）**：
   - 可行性下界：$\mathbb{P}_{\mathrm{train}}^{\mathrm{exact}}(\text{sum}(x^{\mathrm{safe}}) < T) \ge 0.995$；
   - 非平凡上界：$\mathbb{P}_{\mathrm{train}}^{\mathrm{exact}}(\text{sum}(x^{\mathrm{cheap}}) < T) < 0.950$（显著低于机会约束 `0.990`，确保存在真实多环节博弈空间）。

### 2.2 精确核验后的 8 个正式冻结 $T_{\max}$ 数值表

下表已通过精确整数离散卷积复核（**零蒙特卡洛误差**），全部 8 个算例一次性通过双门禁：

| 算例 | 成本区间 (`cheap` ~ `safe`) | 下锚点 $L_{\mathrm{safe}}$ | 上锚点 $U_{\mathrm{cheap}}$ | 冻结 `T_tight` (ms) | `T_tight` 精确通过率 (`safe` / `cheap`) | 冻结 `T_loose` (ms) | `T_loose` 精确通过率 (`safe` / `cheap`) |
|---|---|---:|---:|---:|---|---:|---|
| **`ALI_10_10_500_`** | `31.24 ~ 183.08` | `185` | `287` | **`211`** | `99.7739%` / `92.2467%` | **`242`** | `99.7995%` / `93.5657%` |
| **`ALI_20_10_500_`** | `75.85 ~ 358.48` | `213` | `341` | **`245`** | `99.7779%` / `91.0051%` | **`284`** | `99.8830%` / `92.9206%` |
| **`ALI_30_10_500_`** | `120.41 ~ 505.46` | `225` | `368` | **`261`** | `99.7846%` / `90.4102%` | **`304`** | `99.9321%` / `92.6798%` |
| **`ALI_50_10_500_`** | `191.52 ~ 923.47` | `269` | `555` | **`341`** | `99.9278%` / `81.0753%` | **`427`** | `99.9983%` / `88.6736%` |

> **备选说明**：若你坚持要求 `ALI_20 / 30 / 50` 满足更严苛的 `cheap < 90%`，也可直接沿用 v1 中 `metadata/SLA_CORRECTION_PROPOSAL.json` 的 6 个数值（`[215.3, 221.5]`、`[231.8, 241.0]`、`[312.6, 365.9]`）再为 `ALI_10` 单独设 `[195, 210]`；但**强烈推荐采用上表的全局统一整数口径**——零算例特判、松紧档间隔合理（`31 ~ 86 ms`，不挤在一起）、且更便于在论文中用一句公式交代清楚。

---

## 3. 给其他 AI 执行的完整分步 SOP（Step 1 ~ Step 5）

请执行 AI 严格按顺序操作，**每步均不得触碰或修改 v1 原始目录**：

### Step 1：先校验 v1 原目录完整性（只读）
在 PowerShell 中运行 v1 原目录自带的只读验证脚本，确认复制前基线无损：

```powershell
python "E:\CCMCKP\10.28\统一\B1\数据处理\Alibaba_微服务数据_原始与处理后_20261205\验证本地数据.py"
```
确认输出 `"status": "PASS"` 且 `all_manifest_files_SHA_verified == 4857`。

### Step 2：创建全新 v2 目录并复用未变动的大文件（零污染、省硬盘）
创建目标目录 `E:\CCMCKP\10.28\统一\B1\数据处理\Alibaba_微服务数据_SLA修正冻结版_v2_20261205\`：
- 对**逐字节不变**的所有文件（`raw/`、`processed/holdout_by_service/`、`processed/holdout/`、`processed/cleaned_training_pools/`、`processed/future_pools/`、`processed/TRAIN_POD_STATISTICS.json`、`数据索引.csv`、`scripts/`、`metadata/` 原件，以及 `processed/benchmarks/ALI_*` 中的 `node_to_factor.pkl`、`cost.txt`、`*_sample.txt`、`*_dist.txt`）：
  - 在同一 NTFS 卷（`E:`）上优先通过 `os.link`（硬链接）或按字节复制进 v2，**并立即校验复制/链接后每个不变文件的 SHA256 与 v1 `SHA256SUMS.json` 完全一致**；
  - **注意**：后续要修改的 JSON/MD/脚本文件（`instance_meta.json`、`BENCHMARK_MANIFEST.json`、`DATASET_METADATA.json`、`README_数据说明.md`、`验证本地数据.py`、`SHA256SUMS.json`）**必须是独立新写入的普通文件，绝对不能与 v1 硬链接，否则会反向篡改 v1！**

### Step 3：编写并运行精确整数卷积 SLA 更新脚本（`scripts/05_freeze_sla_v2.py`）
在 v2 目录内执行该脚本，完成以下 4 项精确更新（**仅读取 `processed/benchmarks/ALI_*` 训练集，严禁打开任何 `holdout` 文件**）：

1. 对 4 个算例用精确整数卷积复算 $L_{\mathrm{safe}}$、$U_{\mathrm{cheap}}$、$T_{\mathrm{tight}}$、$T_{\mathrm{loose}}$，断言结果与第 2.2 节表格 **逐位一致**（`[211, 242]`、`[245, 284]`、`[261, 304]`、`[341, 427]`），并断言全部 8 例均满足 `P_safe >= 0.995` 且 `P_cheap < 0.950`；
2. 新写各算例的 `processed/benchmarks/ALI_{10,20,30,50}_10_500_/instance_meta.json`（保留原 v1 字段，保留 `legacy_v1_T_tight` / `legacy_v1_T_loose` 便于审计追溯，将正式字段更新为）：
   - `T_tight`、`T_loose` 更新为冻结整数值；
   - `SLA_policy` 更新为 `"Exact integer-CDF train-only calibration: ceil(L_safe(q995) + {0.25, 0.55} * (U_cheap(q95) - L_safe(q995))); strict event sum < T; zero holdout/solver leakage"`；
   - 新增 `SLA_exact_verification` 记录 `L_safe`、`U_cheap` 及两档精确通过率；
3. 更新 `processed/benchmarks/BENCHMARK_MANIFEST.json` 中 4 个 `instance_meta.json` 的新 SHA256（同时断言所有 `node_to_factor.pkl`、`cost.txt`、`*_sample.txt`、`*_dist.txt` 的 SHA256 与 v1 **100% 相同**）；
4. 新增审计文件 `metadata/STEP2_SLA_FROZEN_V2.json`、`metadata/STEP3_VALIDATION_V2.json`（`status: "PASS"`、`SLA_v2_all8_pass: true`），并更新 v2 根目录下的 `DATASET_METADATA.json`（`schema: "Alibaba_CCMCKP_local_data_delivery_v2_SLA_frozen"`、`SLA_status: "PASS_EXACT_CDF_UNIFIED_INTEGER_V2"`、`parent_v1_manifest_sha256`）与 `README_数据说明.md`。

参考核心精确卷积核验函数（直接放入 `05_freeze_sla_v2.py`）：

```python
import numpy as np

def exact_pmf_truncated(samples_list, max_K):
    dp = np.zeros(max_K + 1, dtype=np.float64)
    dp[0] = 1.0
    for s in samples_list:
        vals = s.astype(np.int64)
        assert np.all(vals == s) and np.all(vals > 0), "Non-integer or non-positive RT"
        cnt = np.bincount(vals[vals <= max_K], minlength=max_K + 1).astype(np.float64) / len(vals)
        dp = np.convolve(dp, cnt)[:max_K + 1]
    return dp

def exact_prob_strict_lt(samples_list, T):
    K = int(np.ceil(T)) - 1
    if K < 0:
        return 0.0
    return float(exact_pmf_truncated(samples_list, K).sum())

def exact_quantile_strict_lt(samples_list, q, max_K=1000):
    cdf = np.cumsum(exact_pmf_truncated(samples_list, max_K))
    idx = int(np.searchsorted(cdf, q, side="left"))
    assert idx <= max_K, f"Increase max_K beyond {max_K}"
    return idx + 1, float(cdf[idx])  # 最小正整数 T 使得 P(sum < T) >= q
```

### Step 4：重算 v2 清单并运行双目录只读校验
1. 为 v2 目录重新生成完整的 `SHA256SUMS.json`，并在 v2 版 `验证本地数据.py` 中增加以下额外断言：
   - 所有 8 个冻结 SLA 阈值在训练样本上的精确整数卷积满足 `P_safe >= 0.995` 且 `P_cheap < 0.950`；
   - `SLA_status == "PASS_EXACT_CDF_UNIFIED_INTEGER_V2"`；
   - `raw/`、全部 `*_sample.txt`、`cost.txt`、`node_to_factor.pkl` 与 `*_holdout.txt` 的哈希与 v1 完全一致；
2. 分别运行 **v1 的 `验证本地数据.py`**（确认原归档零污染）和 **v2 的 `验证本地数据.py`**（输出 `交付校验结果.json`，确认 `"status": "PASS"`）。

### Step 5：验收清单（全部打勾后即可正式启动 `DM-BERO` / `BS-RO` / `KL-DRO` 求解）
- [ ] v1 原目录 `验证本地数据.py` 仍 100% `PASS`，未发生任何原地修改；
- [ ] v2 新目录 `验证本地数据.py` 100% `PASS`，`SLA_status == "PASS_EXACT_CDF_UNIFIED_INTEGER_V2"`；
- [ ] 全部 1,100 个训练样本文件、4 个 `cost.txt`、4 个 `node_to_factor.pkl` 及 500 个规范未来留出文件 SHA256 与 v1 逐字节一致；
- [ ] 8 个正式测试实例全部就绪，可直接进入求解器跑测（30 组 seed、600s 限时、原 LSS $\ge 0.99$ 终审 + 求解后在 `processed/holdout/` 上独立统计样本外 OOS-RCL 与 OOS-FSR）：
  - `ALI_10_10_500_`：$T_{\max} \in \{211,\; 242\}$
  - `ALI_20_10_500_`：$T_{\max} \in \{245,\; 284\}$
  - `ALI_30_10_500_`：$T_{\max} \in \{261,\; 304\}$
  - `ALI_50_10_500_`：$T_{\max} \in \{341,\; 427\}$
