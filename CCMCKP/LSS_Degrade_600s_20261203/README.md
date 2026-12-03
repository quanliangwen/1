# LSS + Degrade：600 秒版

目前状态：**服务器部署及实际 600 秒运行验证已完成并通过**。服务器为 quanliangwen@10.112.162.60（xzg-Super-Server）。STATUS.json 和 server_validation/results/server_validation_600s/AUDIT.json 记录最终状态和核验结果。

## 算法与计时

复用用户压缩包中的 Construct_Procedure、Local_Swap_Search 和 Degrade_。这是 CP + LSS + Degrade 版本，没有调用完整 DDALS 末尾的 FSS 和 SFE。

原先 MaxIter=30 改为默认每次运行 600 秒墙钟时间，无迭代上限。时间从数据加载前开始，包含加载、快速筛选准备、CP 与搜索；不包含 Python 导入和终止后 JSON 序列化。Linux 使用 SIGALRM 中断并保留截止前已完成评估的最低成本可行解；系统调度和不可中断的底层操作可能造成少量超时。Windows 使用评估边界检查，不能当成 Linux 定时器已通过验证。

输出含状态、最好解、估计可行概率、迭代数、评估数、随机种子、历史改进记录及输入 SHA256。没有找到初始可行解会明确返回 no_feasible_initial_solution；运行错误返回非零退出码并记录 error。

默认 CL=0.99、lambda=5、seed=832273、MC 样本量=1000000；小实例使用原作者 advanced_exact_evaluation，其余使用 advanced_monte_carlo。这里的概率基于训练样本，未做真实分布概率验证。参考评估器的边界和采样逻辑保持原样，不能把估计概率视为严格独立可行性证明。

## Linux 运行

压缩包已包含所需代码及原包 benchmark/benchmark 下的 20 个基准数据集。

```bash
mkdir -p ~/work/lss_degrade_600s_20261203
cd ~/work/lss_degrade_600s_20261203
python3 -m zipfile -e /path/to/lss_degrade_600s.zip .
# 服务器已存在 NumPy 1.24.4，可直接使用 python3。
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 run_lss_degrade.py \
  --instance benchmark/benchmark/LAB_3_5_30_ --tmax 14 \
  --seconds 600 --seed 832273 \
  --output results/lab_3_5_30_t14_seed832273_600s.json
```

后台运行可使用 nohup，日志及输出路径需分别保留。更换 --instance 和 --tmax 可运行其他实例。本次未启动全基准批量实验或 30 次重复实验。

## 修改与验证

SOURCE_DIFF.patch 给出对原包的完整补丁：统一混用的导入路径；删除未被调用且依赖原包缺失模块的 real_P_test 导入；删除未使用的 scipy.fsolve 导入；将快速筛选列表去重改为 Python 列表成员判断，解决 NumPy 2.x 标量 nonzero 错误。LSS 和 Degrade 算子正文未改动。

本地 Windows 验证：LAB_3_5_30_，Tmax=14，2 秒预算，实测约 2.004 秒，137 次迭代、799 次完成评估，最好成本 10.778718192832196，解 [9,10,5]。独立枚举全部 125 个解及每个解的 27000 个样本组合，确认该解达到样本问题全局最优、经验可行概率为 0.9995555555555555。验证记录见 validation/，复核脚本为 verify_small_instance.py。2 秒结果不能替代服务器 600 秒验收。

CHECKSUMS_SHA256.json 用于核验交付文件。原作者 MIT 许可保留在压缩包 LICENSE 中。


## 服务器 600 秒验证结果（2026-12-03）

LAB_3_5_30_，Tmax=14，CL=0.99，lambda=5，seed=832273；Linux SIGALRM 定时器。搜索实测 600.000379557 秒，完整子进程墙钟耗时 600.132667 秒，正常退出码 0，状态 time_limit。完成 21755 次迭代和 121644 次解评估。

最好成本 10.778718192832196，解 [9, 10, 5]。独立穷举确认其达到该样本问题的全局最优；经验可行概率 0.9995555555555555。这项结果仅验证当前小实例及时间控制，未启动全基准批量实验，也未验证真实分布下的可行概率。

服务器目录：`/home/quanliangwen/work/lss_degrade_600s_20261203`。证据包括原始结果、运行日志、进程外计时、输入/源码校验和、独立核验脚本和报告，位于 `server_validation/`，完整打包在 `server_validation_600s_20261203.tar.gz`。重新执行服务器独立核验：`python3 audit_server_validation.py`。

本次 SSH 连接通过绑定当前 WLAN 地址解决 Meta Tunnel 默认路由导致的握手超时，未改系统路由：`ssh -b 10.129.19.101 quanliangwen@10.112.162.60`。该本机地址可能随网络变化，后续应以实际 WLAN IPv4 为准。
