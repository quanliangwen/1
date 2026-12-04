# CCMCKP `B1_v2_4_A3` 评价方式消融（对照 2）：纯 LSS 蒙特卡洛评价（去 FFT 与精确 CDF）代码修改文档

**文档日期**：2026-12-04  
**修改基线**：冻结 `B1_v2_4_A3`（`DM-BERO`）源码（复制到全新独立目录 `B1_v2_4_Eval_LSS_Only` 修改，**严禁覆盖**历史源码与归档）  
**版本代号**：`B1_v2_4_Eval_LSS_Only`（彻底移除私有 8192-bin FFT 与原精确整数 CDF `native_check`，全流程所有概率评估均改由原百万样本 LSS 蒙特卡洛执行）

---

## 1. 消融定位与防“稻草人/作弊”设计原则

本对照与 [CCMCKP_B1_v2_4_消融_纯FFT精确CDF评价_代码修改文档.md](file:///d:/Gemini/CCMCKP_B1_v2_4_消融_纯FFT精确CDF评价_代码修改文档.md) 构成严格单变量对照，专门回答：**“用 FFT + 精确整数 CDF 替代蒙特卡洛 LSS 评价，在耗时、稳定性与真实可行性上究竟带来多大增益？”**

- **100% 逐字节保持不变**：
  - 双度量盒-椭球 RO 全部建模与搜索骨架（对称 $\sigma_j$ + 和尺度前向偏差 $\bar{\sigma}_j^{\mathrm{sum}}$、自适应 $N_\lambda$ 网格、零 MIP $\Omega_{\max}$、8 点粗扫 `#1` 选 $r^*$、6 轮 `#1` 精确二分、4 点紧带 `Pool=10` + 盒角、208-bit 闭式 KKT 见证）；
  - 统一 `600s` 全局时间上限与动态剩余时间预算。
- **彻底移除**：
  - 私有 8192-bin FFT 频谱预计算与全部 `eval_private_fft` 调用；
  - 精确整数 CDF（`native_check`）全部调用与安全锚点 `P_fft` 分层逻辑。
- **两大关键科学设计（既不做稻草人，也绝不刷 LSS 作弊！）**：
  1. **惰性评估（Lazy LSS，不做稻草人）**：在 Pass 1/2/3 中，不傻算每个入池次优解的 LSS——Pass 1/2 **只对每个 $\Omega$ 下的唯一 `#1` 最便宜解 $x_{\min}(\Omega)$ 调 1 次 LSS**（两分支合计最多仅 28 次 LSS！）；Pass 3 紧带解池只写入 `(x, cost)` 到 `CandArchive`，留到 Step 4 按成本严格升序逐个调 LSS，**命中第 1 个通过 $\hat{p}_{\mathrm{lss}} \ge 0.99$ 的解即刻停止输出**；
  2. **单 run 缓存不重抽（No LSS Re-Rolling，防统计作弊）**：维护本 run 私有内存表 `LssEvalCache[x]`，**同一个解 `x` 在本 run 中最多只调用 1 次原 LSS 并永久缓存结果**，严禁对同一解重复抽样直到碰巧 $\ge 0.99$！

---

## 2. 精确增量代码修改（共 4 处）

### 改动 1：更新版本标记、移除 FFT / CDF 依赖，新增单次缓存 LSS 评估包装器

```cpp
const std::string algorithm_version = "B1_v2_4_Eval_LSS_Only";
const std::string eval_mode         = "lss_monte_carlo_only";

constexpr double GLOBAL_TIME_LIMIT_SEC = 600.0;
constexpr double IO_TAIL_RESERVE_SEC   = 2.0;   // 仅留 JSON 落盘与 fsync 尾窗
constexpr double MIN_MIP_REM_SEC       = 0.05;
constexpr double MIN_LSS_REM_SEC       = 0.50;

auto remaining_search_sec = [&]() -> double {
    return std::max(0.0, (GLOBAL_TIME_LIMIT_SEC - IO_TAIL_RESERVE_SEC) - elapsed_sec());
};

// 单 run 内存 LSS 缓存（严禁同一解重复抽样；绝不写公共精确 CDF 缓存）
struct LssResult {
    bool   passed_099 = false;
    double p_lss      = 0.0;
};
std::map<Vec, LssResult> LssEvalCache;
int    total_lss_calls = 0;
double total_lss_sec   = 0.0;

// 统一调用原项目百万样本 LSS 评估函数（使用本 run 注册的独立随机流）
auto eval_lss_cached = [&](const Vec& x) -> LssResult {
    auto it = LssEvalCache.find(x);
    if (it != LssEvalCache.end()) {
        return it->second; // 已评过直接复用，杜绝重抽刷概率
    }
    auto t0 = now();
    // 直接调用原继承源码中的百万样本 LSS 评估接口（严格 < W, 0..L-1 样本）
    double p_hat = call_original_lss_1m_strict_lt_W(x, run_rng_state);
    total_lss_sec += elapsed_since(t0);
    ++total_lss_calls;

    LssResult res{ (p_hat >= 0.99), p_hat };
    LssEvalCache.emplace(x, res);
    return res;
};
```

> **Step 0 同步精简**：删除私有 8192-bin FFT 频谱预计算，仅计算 `mu, sigma, sig_fwd_sum, d95`。

---

### 改动 2：修改 `run_ro_sweep_for_dispersion`（Pass 1/2 改用 LSS 判 `#1`，入池惰性不算 LSS）

```cpp
// 入池辅助：仅做 208-bit 盒-椭球 KKT 见证并按 (x, cost) 写入共享 CandArchive，不立即算 LSS！
auto archive_solution_lazy = [&](const Vec& x, double omega_used) -> double {
    if (CandArchive.contains(x)) {
        return CandArchive.get(x).cost;
    }
    if (!verify_kkt_witness_208bit(x, omega_used, disp)) {
        return INF;
    }
    double c_x = exact_cost(x);
    CandArchive.insert(CandRecord{x, c_x, /*p_fft_unused=*/-1.0, omega_used, metric_tag});
    ++stats.new_cands_added;
    return c_x;
};

// 对单个 Omega 遍历自适应 N_lambda 网格求单解 MIP，仅对跨 lambda 成本最低的唯一 #1 解调 1 次 LSS
auto eval_omega_pass12_lss = [&](double om) -> std::pair<double, bool> {
    if (om <= 1e-6 || remaining_search_sec() <= MIN_MIP_REM_SEC) return {INF, false};
    auto lams = build_adaptive_lambda_grid(om, lam_cfg);
    double best_c = INF;
    Vec    best_x;
    bool   found = false;

    for (double lam : lams) {
        double rem = remaining_search_sec();
        if (rem <= MIN_MIP_REM_SEC) break;
        if (!is_lambda_resource_feasible(om, lam)) continue;

        auto sols = solve_linear_mckp_gurobi(
            build_huber_model(om, lam, disp, d95),
            /*pool_mode=*/0, /*pool_sols=*/1, /*time_limit=*/std::min(0.5, rem), /*threads=*/1
        );
        for (const auto& x : sols) {
            double c_x = archive_solution_lazy(x, om);
            if (c_x < best_c) {
                best_c = c_x;
                best_x = x;
                found  = true;
            }
        }
    }
    if (!found || remaining_search_sec() <= MIN_LSS_REM_SEC) {
        return {INF, false};
    }
    // 仅对 #1 最低成本解调用 1 次 LSS 判定是否 >= 0.99
    auto lss = eval_lss_cached(best_x);
    return {best_c, lss.passed_099};
};

// Pass 1：8 点粗扫 Omega_r = (r/8) * omega_max，严格按 #1 解 lss.passed_099 == true 选最低成本 r*
// Pass 2：在 [Omega_{r*-1}, Omega_{r*}] 内 6 轮 #1 精确二分（若 !found 或 lss.passed_099 -> b_hi = mid，否则 b_lo = mid）
// Pass 3：围绕 omega_star 的 4 点紧带 [0.97, 0.99, 1.00, 1.02] * omega_star 开 PoolSolutions = 10（+ 盒角 1 次），
//         所有 KKT 合法解仅调 archive_solution_lazy(x, om) 写入 CandArchive，留待 Step 4 统一升序验收！
```

---

### 改动 3：替换 Step 4–6（取消 FFT 分层与 `native_check`，直接按成本升序用 LSS 验收并首个即停）

```cpp
// Step 4（纯 LSS 升序验收）：因为无 FFT 预筛，全部归档候选按成本严格升序逐个送原 LSS
std::vector<CandRecord> all_cands = CandArchive.all_records();
std::sort(all_cands.begin(), all_cands.end(), [](const CandRecord& a, const CandRecord& b) {
    return a.cost < b.cost;
});

bool       has_best = false;
CandRecord best_sol;
LssResult  best_lss;

for (const auto& cand : all_cands) {
    if (remaining_search_sec() <= MIN_LSS_REM_SEC) break;
    auto lss = eval_lss_cached(cand.x);
    if (lss.passed_099) {
        has_best = true;
        best_sol = cand;
        best_lss = lss;
        break; // 已按成本严格升序，第 1 个通过 LSS 即为最便宜过审解
    }
}

// Step 5（空解兜底）：若 !has_best 且 remaining_search_sec() > MIN_LSS_REM_SEC，
// 沿原对称分支 omega_star -> omega_max 向上最多 3 轮扩展新解，对新增候选按成本升序调 eval_lss_cached，
// 命中首个 passed_099 == true 即刻停止！

// Step 6：直接落盘输出（无原 shortlist 重复 LSS，也无 native_check）
FinalOutput final_res;
final_res.valid           = has_best;
final_res.eval_mode       = "lss_monte_carlo_only";
final_res.fft_used        = false;
final_res.exact_cdf_used  = false;
final_res.total_lss_calls = total_lss_calls;
final_res.total_lss_sec   = total_lss_sec;
if (has_best) {
    final_res.selection      = best_sol.x;
    final_res.cost           = best_sol.cost;
    final_res.p_lss          = best_lss.p_lss;
    final_res.witness_omega  = best_sol.witness_omega;
    final_res.witness_metric = best_sol.witness_metric;
}
write_output_json_and_fsync(final_res);
```

---

### 改动 4：离线真相审计（Post-Hoc Exact CDF 复核，论文最有力证据！）

在 `B1_v2_4_Eval_LSS_Only` 全量跑完后，**在算法外部用独立只读审计脚本**对全部 1200 次输出解执行 3 项核验：
1. **合规核验**：`eval_mode == "lss_monte_carlo_only"`、`fft_used == false`、`exact_cdf_used == false`、208-bit 盒-椭球 KKT 见证 100% 通过、`total_wall_sec <= 600.0`、零重抽（`LssEvalCache` 唯一键）；
2. **离线真实可行率审计（核心论文卖点！）**：用独立的 `native_check`（精确整数 CDF）离线计算每个输出解的真实精确概率区间 $[P_{\mathrm{lo}}, P_{\mathrm{hi}}]$，统计**假阳性违约率**（即 LSS 放行但实际 $P_{\mathrm{hi}} < 0.99$ 的比例！）；
3. **三方并表对比维度**：将 **`B1_v2_4_Eval_FFT_CDF`（纯 FFT + 精确 CDF）**、**`B1_v2_4_Eval_LSS_Only`（纯 LSS）** 与 **完整版 `B1_v2_4_A3`** 在以下 5 个指标上并表：
   - 30 次 Avg Cost 与 **Std（稳定性）**；
   - **离线精确 CDF 真实达标率（真可行率 vs 假阳性违约率）**；
   - **平均总耗时（秒）**与概率评估耗时占比（`exact_cdf_sec` vs `total_lss_sec`）；
   - Pass 1/2 校准出的 $\Omega^*$ 在 30 次运行中的标准差（直接展示 LSS 噪声如何干扰二分校准）。
