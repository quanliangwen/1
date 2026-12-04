# CCMCKP `B1_v2_4_A3` 评价方式消融（对照 1）：仅用 FFT + 精确整数 CDF（去 LSS 终审）代码修改文档

**文档日期**：2026-12-04  
**修改基线**：冻结 `B1_v2_4_A3`（`DM-BERO`）源码（复制到全新独立目录 `B1_v2_4_Eval_FFT_CDF` 修改，**严禁覆盖**历史源码与归档）  
**版本代号**：`B1_v2_4_Eval_FFT_CDF`（`DM-BERO` 纯确定性评价版：保留私有 8192-bin FFT 快筛与原精确整数 CDF 认证，彻底移除末尾百万样本 LSS 蒙特卡洛终审）

---

## 1. 消融定位与单一变量控制边界

本对照与 [CCMCKP_B1_v2_4_消融_纯LSS蒙特卡洛评价_代码修改文档.md](file:///d:/Gemini/CCMCKP_B1_v2_4_消融_纯LSS蒙特卡洛评价_代码修改文档.md) 成对组成**“概率评价方式消融实验（FFT + 精确 CDF vs 纯 LSS 蒙特卡洛）”**：

- **100% 逐字节保持不变**：
  - Step 0–3 双度量盒-椭球 RO 全部搜索逻辑（对称 $\sigma_j$ + 和尺度前向偏差 $\bar{\sigma}_j^{\mathrm{sum}}$、自适应 $N_\lambda$ 网格、零 MIP $\Omega_{\max}$、8 点粗扫 `#1` 选 $r^*$、6 轮 `#1` 精确二分、4 点紧带 `Pool=10` + 盒角、208-bit 闭式 KKT 见证）；
  - 私有 8192-bin FFT 频谱模块（严禁写公共缓存）与原精确整数 CDF（`native_check`）函数体；
  - 统一 `600s` 全局时间上限与动态剩余时间分配框架。
- **唯一改动（约 40 行代码）**：
  1. **彻底移除 Step 6 末尾 LSS 终审**（不再调用原 `shortlist` 的 LSS 抽样与 `final_check` 的百万样本 LSS）；
  2. **简化 Step 4 认证早停**：因为不再需要防 LSS 抽样波动，无需提前认证 `SAFE_ANCHOR_P_FFT = 0.9910` 锚点、也无需攒满 `K = 5` 个备胎——在 Tier 1（$P_{\mathrm{fft}} \ge 0.9900$ 按成本升序）中**找到第 1 个通过精确整数 CDF（$P_{\mathrm{lo}} \ge 0.99$）的解 `x_best` 即立刻终止 Tier 1**，随后在 Tier 2（$[0.99 - \epsilon_{\mathrm{fft}}, 0.99)$ 按成本升序）中**仅检严格比 `c(x_best)` 更便宜的候选**，一旦命中更便宜过审解即刻刷新并终止；
  3. **尾窗释放**：无需留 `30s` 给 LSS，将 `LSS_TAIL_RESERVE_SEC` 改为仅留落盘与 `fsync` 所需的 `2.0s`（`search_deadline_sec = 598.0s`）。

---

## 2. 精确增量代码修改（共 3 处）

### 改动 1：更新版本标记与时间尾窗常量

```diff
- const std::string algorithm_version = "B1_v2_4_A3";
+ const std::string algorithm_version = "B1_v2_4_Eval_FFT_CDF";
+ const std::string eval_mode         = "fft_plus_exact_cdf_only";

  constexpr double GLOBAL_TIME_LIMIT_SEC = 600.0;
- constexpr double LSS_TAIL_RESERVE_SEC  = 30.0;
+ constexpr double IO_TAIL_RESERVE_SEC   = 2.0;   // 无末尾 LSS，仅留 JSON 落盘与 fsync 尾窗
  constexpr double SINGLE_CDF_CAP_SEC    = 90.0;
  constexpr double MIN_MIP_REM_SEC       = 0.05;
  constexpr double MIN_CDF_REM_SEC       = 0.50;

  auto remaining_search_sec = [&]() -> double {
-     return std::max(0.0, (GLOBAL_TIME_LIMIT_SEC - LSS_TAIL_RESERVE_SEC) - elapsed_sec());
+     return std::max(0.0, (GLOBAL_TIME_LIMIT_SEC - IO_TAIL_RESERVE_SEC) - elapsed_sec());
  };
```

---

### 改动 2：替换 Step 4 认证循环（保留 Tier 1 / Tier 2 分层，首个精确过审解即刻收紧截断）

将原 Step 4（原 4a 安全锚点 + 4b Tier 1 攒 Top-5 + 4c Tier 2）替换为以下极简精确单优认证逻辑（不损失任何最优性，且减少 3×–5× 无效备胎 CDF 调用）：

```cpp
// Step 4（纯 FFT + 精确 CDF 评价）：Tier 1 优先 + Tier 2 严格更便宜补检
double eps_fft = INIT_EPS_FFT; // 0.0003（下限 MIN_EPS_FFT = 0.0002）
bool   has_best = false;
CandRecord best_cert_sol;
NativeCert best_cert_proof;

// 拆分 CandArchive 为 Tier 1 (P_fft >= 0.9900) 与 Tier 2 (P_fft < 0.9900)
std::vector<CandRecord> tier1, tier2;
for (const auto& rec : CandArchive.all_records()) {
    if (rec.p_fft >= 0.9900) tier1.push_back(rec);
    else tier2.push_back(rec);
}
auto cmp_cost_asc = [](const CandRecord& a, const CandRecord& b) {
    return (a.cost != b.cost) ? (a.cost < b.cost) : (a.p_fft > b.p_fft);
};
std::sort(tier1.begin(), tier1.end(), cmp_cost_asc);
std::sort(tier2.begin(), tier2.end(), cmp_cost_asc);

// 4a) Tier 1：按成本严格升序送原精确整数 CDF，命中第 1 个即刻 break（后面全更贵）
for (const auto& cand : tier1) {
    double rem = remaining_search_sec();
    if (rem <= MIN_CDF_REM_SEC) break;
    if (NativeCheckedSet.count(cand.x)) continue;

    NativeCheckedSet.insert(cand.x);
    double launch_t = elapsed_sec();
    double cdf_cap  = std::min(SINGLE_CDF_CAP_SEC, rem);
    auto t0 = now();
    auto cert = call_native_check_with_cap(cand.x, cdf_cap);
    stage_native_cdf_sec += elapsed_since(t0);
    record_cdf_event("tier1", cand, launch_t, cdf_cap, cert);

    if (cert.passed_099) {
        has_best        = true;
        best_cert_sol   = cand;
        best_cert_proof = cert;
        eps_fft = std::max({MIN_EPS_FFT, eps_fft, 0.99 - cand.p_fft});
        break; // Tier 1 已按成本升序，后续不可能更便宜
    }
}

// 4b) Tier 2：仅检 P_fft >= 0.99 - eps_fft 且严格比当前 best_cert_sol 更便宜的边缘候选
for (const auto& cand : tier2) {
    double rem = remaining_search_sec();
    if (rem <= MIN_CDF_REM_SEC) break;
    if (has_best && !exact_cost_le_ref_minus_eps(cand.x, best_cert_sol.cost, COST_EPS)) {
        break; // 已按成本升序，后续全不更便宜
    }
    if (cand.p_fft < 0.99 - eps_fft) continue;
    if (NativeCheckedSet.count(cand.x)) continue;

    NativeCheckedSet.insert(cand.x);
    double launch_t = elapsed_sec();
    double cdf_cap  = std::min(SINGLE_CDF_CAP_SEC, rem);
    auto t0 = now();
    auto cert = call_native_check_with_cap(cand.x, cdf_cap);
    stage_native_cdf_sec += elapsed_since(t0);
    record_cdf_event("tier2", cand, launch_t, cdf_cap, cert);

    if (cert.passed_099) {
        has_best        = true;
        best_cert_sol   = cand;
        best_cert_proof = cert;
        eps_fft = std::max({MIN_EPS_FFT, eps_fft, 0.99 - cand.p_fft});
        break; // Tier 2 亦按成本升序，首中即为全局最便宜过审解
    }
}

// Step 5：仅当 !has_best（空解）且 remaining_search_sec() > MIN_CDF_REM_SEC 时，
// 沿原对称分支向上最多 3 轮扩展并按同款 Tier 1/2 认证直到 has_best == true
```

---

### 改动 3：删除 Step 6 受保护 Top-$K$ 视图与 LSS 终审，直接输出精确 CDF 认证最优解

```diff
- auto protected_view = build_protected_topk_view(CertifiedPool, K_TOPK);
- auto final_res = run_original_shortlist_and_lss_099(protected_view, ...);
+ // 直接输出经原精确整数 CDF（P_lo >= 0.99）严格认证的最低成本解，零蒙特卡洛调用
+ FinalOutput final_res;
+ final_res.valid              = has_best;
+ final_res.eval_mode          = "fft_plus_exact_cdf_only";
+ final_res.lss_called         = false;
+ if (has_best) {
+     final_res.selection      = best_cert_sol.x;
+     final_res.cost           = best_cert_sol.cost;
+     final_res.p_fft          = best_cert_sol.p_fft;
+     final_res.exact_cdf_lo   = best_cert_proof.p_lo;
+     final_res.exact_cdf_hi   = best_cert_proof.p_hi;
+     final_res.witness_omega  = best_cert_sol.witness_omega;
+     final_res.witness_metric = best_cert_sol.witness_metric;
+ }
+ write_output_json_and_fsync(final_res);
```

---

## 3. 审计核验与预期对照现象

1. **独立只读审计器核验**：
   - 核验 `eval_mode == "fft_plus_exact_cdf_only"` 且 `lss_called == false`（零 LSS 调用）；
   - 核验输出解 100% 通过原精确整数 CDF 严格证书复算（$P_{\mathrm{lo}} \ge 0.99$）及 208-bit 盒-椭球 KKT 见证；
   - 核验 `total_wall_sec <= 600.0`、私人 FFT 零写公共缓存、`global_errors == []`。
2. **预期实验现象（与 `Eval_LSS_Only` 及完整版 `B1_v2_4_A3` 对比）**：
   - 全 40 个算例 **40/40 确定性零方差（`Std = 0`）**，**0% 假阳性违约率**；
   - 原先受 LSS 抽样波动影响的 9 个刀锋算例（如 `LAB_10_T12` `48.195 -> 47.870`、`APP_50_T91` `322.265 -> 322.100`、`APP_40_T85` `215.262 -> 215.171`）均值将进一步压低至全局最优；
   - 因省去了 Top-5 备胎的额外 CDF 认证与末尾 LSS 耗时，整体运行时间也将显著缩短。
