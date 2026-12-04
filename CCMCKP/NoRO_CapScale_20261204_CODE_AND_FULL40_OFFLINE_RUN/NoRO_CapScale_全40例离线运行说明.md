# NoRO_CapScale 全40例离线运行

已于北京时间 **2026-12-04 14:03:33** 实际启动，控制器PID `1652917`。注册40例各30次，共1200次，并行上限60。当前不是全部结束的结果报告。

版本 `NoRO_CapScale`（A3去RO消融）：只用名义均值及统一容量余量Delta生成候选；不执行RO风险项、lambda扫描或KKT。保留原外层校准、原私有FFT/整数CDF及原LSS≥0.99终审，初始候选均由当前run的原始数据生成，无历史解或外部MIP start。紧带/兜底解池50，单次MIP最多2秒；每run完整预算600秒、动态剩余预算和30秒尾窗不变。

必要数学/真实tiny-MIP/记录篡改检查已通过。4个准备集成测试中3个有原LSS输出，另1个是保留的无接受解记录，没有为了让消融追平A3而重跑或调参。详见修改说明及证据包。

前40次计入1200，只做技术及fresh容量核验，随后自动继续其余1160次；无成本/有效率门槛。普通失败保留，缺30有效结果的官方Avg/Std为空。第一次正式技术继续决定快照：`{'utc': '2026-12-04T06:13:38.774143+00:00', 'pass': True, 'terminal': 40, 'independent_valid': 38, 'technical_error_identities': [], 'ordinary_failures_retained': True, 'no_tuning': True}`。

采集时间UTC `2026-12-04T06:13:46.994559+00:00`，已结束 `55`，其中rc0为 `51`，非0为 `4`。进程rc0不代表最终独立有效。采集状态 `running`，运行中即时进度以服务器为准。

已核控制器parent1、独立session、无TTY、stdin=/dev/null和持久日志。关闭Codex或SSH不影响服务器运行。全量终末后会自动进行独立记录审计，不另抽概率，不重跑失败种子。所有原始结束记录无损归档。

服务器：`/home/junhao/quan/parallel_test_solver/CCMKCP/work/noro_capscale_20261204/full40`。

启动时可用内存113.17GiB，磁盘剩余28.44GiB；保留5GiB派发余量，按实际内存动态控制并发。配置60是上限，不保证始终同时有60个worker。

协议SHA256：`1e7cdd6a4b11dd8a48a304dfe246a936c6f8dc2682d2cf277fd1dcbc1ae4fa3f`。
二进制SHA256：`687c4755d22d69539ef61c353c50dad1e6c089f717499cfe1f70e17602ba8e4b`。
冻结源码/支持文件125项，输入7280项。当前完整清单位于根SOURCE_MANIFEST，不使用source内部父版历史清单。

交付包含冻结源码、独立读者、修改说明、正式协议、验证和离线启动证据。仅上传本任务GitHub目录，历史版本未改写。
