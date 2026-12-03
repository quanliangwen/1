# LSS + Degrade：600 秒版

目前状态：代码已完成，本地短时运行与独立穷举核验通过；服务器 SSH 握手持续超时，**服务器部署和实际 600 秒运行尚未完成**。STATUS.json 记录交付时状态。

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
