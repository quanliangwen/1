# KL_DRO 增量源码修改说明（未编译、未运行）

本版从冻结的 **B1_v2_4_A3** 独立复制，按用户提供的《CCMCKP_对比2_KL_DRO分布鲁棒_增量代码修改文档》修改。历史A3、BS_RO、AdvCut源码和运行目录均未覆盖。本轮仅生成源码、独立读者及静态对照证据，**没有编译、执行数学测试、冒烟、概率评价或正式实验，没有连接或修改服务器**。

## 实际修改

原基线共有99个文件，97个逐字节保持不变。修改`source/be_ro_search.cpp`与`source/main.cpp`，新增`source/kl_dro_math.hpp`。保留未被本版主路径调用的历史BE模块原字节，避免无关删除或重新组织代码。

1. 计算各项全部原始样本的总体标准差，取正标准差中位数作为`s_typ`，按文档在`[0.05/s_typ,4/s_typ]`生成15点等比theta网格。MGF权重在当前run内仅预计算一次，供全部gamma粗扫、二分、紧带及兜底查询复用。
2. 线性子问题使用`w_j(theta)=log(mean(exp(theta*a_j)))/theta`的保守上包络，约束为`sum w_j*x_j <= W-1e-8-gamma/theta`。保留原Gurobi单约束MCKP求解器、单线程、原成本目标、精确有理行复核和向外归一化，不加入历史解或外部MIP start。
3. 用`max_k theta_k*(W-1e-8-sum_g min_j w_up[k][j])`、下限0和上限8，闭式获得预计算上包络行的gamma上界。各条向外舍入后的MIP行仍按自身最小组权重和做零MIP剪枝。
4. 只运行一条KL分支，删除主路径的盒椭球/forward双分支、lambda-Huber扫描和额外盒角池调用。保留8点粗扫、6轮二分与最多4点紧带的原逻辑。紧带原有0.05下限、上界裁剪和去重也逐字节保留，实际不必恰为4个不同点。
5. 每个新候选保留`witness_gamma`、`witness_theta_idx`、`witness_theta`、MGF和的上下包络及行右端，核对包络行及向外舍入MIP行后才进入档案。重复候选沿用已有见证，同时保留当前新行来源。
6. 版本及输出臂标识设为`KL_DRO`。兼容字段`omega`明确代表KL半径gamma，`lambda`明确代表MGF倾斜theta。默认`--index/--rep`种子改为与A3全量测试一致的1354101–1354130；本轮没有注册这些身份或启动任务。

另将根对象写入前的嵌套`ordered_json`遍历改为只读快照，避免根插入导致迭代器失效。这是元数据安全修正，没有改变搜索、评价和验收。

## 不变的部分

静态对照逐字节检查Pass1/Pass2/Pass3调度块、Step4安全锚点与Tier1/2整数CDF认证、Step5不足K向上兜底、Step6受保护shortlist。`evaluation`、`report`、`search`、`rng`、私有8192-bin FFT、原LSS终审、`be_ro_final_policy.hpp`、`be_ro_time_budget.hpp`、`be_ro_radius_grid.hpp`、线性求解器与CMake均保持基线字节。

完整600秒动态剩余时间规则与30秒LSS尾部预留保持；加载、MGF预计算、求解、内部评价、原LSS和保存均计入预算。不声称预计算低于文档示例的0.02秒，该值尚无实测。最终仍为原`LSS >= 0.99`，抽样索引覆盖`0…L-1`。没有新增真实概率验收，也不把MGF或私有FFT分数替代原LSS。

## 数学含义及文献边界

记`P0`为所有有限经验边际的乘积分布，`S(x)=sum_j a_j*x_j`。对于非空0/1、每组恰选一项的选择，独立性只用于P0下MGF的因子分解：

`log E_P0[exp(theta*S(x))] / theta = sum_j w_j(theta)*x_j`。

对联合分布模糊集`D_KL(Q || P0) <= gamma`，熵对偶给出：

`sup_Q E_Q[S(x)] <= sum_j w_j(theta)*x_j + gamma/theta`。

因此本版每条通过的theta行是**KL分布鲁棒最坏期望约束**的充分条件，有限15点网格是连续theta对偶的保守限制。扰动分布Q不需要保持各边际独立；模糊集方向明确为`Q||P0`，有限经验支撑之外的分布不在该KL球中。

该公式不自动等价于`sup_Q Q(S>W)<=0.01`。gamma经当前run的私有FFT外层校准后，也不是统计置信半径。`gamma>=log(100)`时可给出P0下Chernoff名义尾界，但不能由此声称KL球内最坏概率也达标；低于该值不拥有这个0.99名义Chernoff证书。最终原LSS验收独立保持不变。源码和结果元数据显式记录`ambiguity_constraint_type=robust_expectation`、`distributionally_robust_099_chance_claim=false`。

依据：

- [Hu & Hong, Kullback–Leibler Divergence Constrained Distributionally Robust Optimization，原始技术报告](https://optimization-online.org/wp-content/uploads/2012/11/3677.pdf)：Theorem1/2的KL熵对偶、Theorem5的最坏期望约束；第4.2节Theorem8另行讨论最坏概率约束，不能混用。按可核原文引用为技术报告，不将未核实的期刊条目写为已发表Operations Research论文。
- [Nemirovski & Shapiro（2006），Convex Approximations of Chance Constrained Programs](https://www2.isye.gatech.edu/~nemirovs/SIOPT_Bern_2006.pdf)：基于独立变量MGF的Bernstein/Chernoff保守构造。这里只使用所需的MGF分解和指数尾界，不借用凸决策集下的求解保证证明本0/1问题全局最优。

## 数值与独立读者

没有把`std::exp/std::log`结果做一次`nextafter`便称作严格包络。新增头文件对原始十进制样本先作有理数到binary64的向外转换，再采用移位log-mean-exp、正项Taylor余项界、atanh对数余项界和逐次基本运算向外包络。记录15组theta与各项权重上下界，候选以精确有理行复核。禁用fast-math，未来运行时检查IEEE舍入与渐进下溢环境，不满足则报错。

独立只读`readers/kl_reader_math.py`从原始样本用110位Decimal的正确舍入exp/ln及相邻Decimal值另算MGF包络，再用Fraction核对行、gamma上界、候选见证和外层调度。它不导入C++写者或求解器。`readers/a3_reader.py`仅为既有独立审计接口保留函数名，实际核验的是KL模型。原私有FFT重建、最终池策略与原整数CDF/LSS审计模块一并留存。

这些数值实现与读者本轮仅接受文本/AST静态检查，**尚未执行数值正确性测试或真实MILP验证**。不能把源级设计证明、SHA相同或Python语法可解析冒称为编译和运行已通过。

## 文件与后续状态

- `SOURCE_MANIFEST_SHA256.json`：本版全部源码SHA；`PARENT_SOURCE_PINS.json`：基线SHA。
- `SOURCE_CHANGES.patch`：两个继承文件的增量差异；新增头文件在源码包内。
- `STATIC_REVIEW.json`：逐字节保护块、97个未改文件及未执行状态。
- `EXECUTION_STATUS.json`：未编译、未运行、未触碰服务器、未注册控制器。
- 独立读者、生成和核验脚本随源码包保留，便于日后获得运行授权后验证。

本版目前没有性能结果、有效次数、正式Best/Avg/Std或加速结论。未来跑测需要先编译与小型数学/集成检查；本轮不启动这些步骤。
