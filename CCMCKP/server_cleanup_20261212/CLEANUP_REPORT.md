# parallel_test_solver 清理完成报告

仅处理 `/home/junhao/quan/parallel_test_solver/`。清理的是磁盘上的历史实验结果、归档、日志和运行缓存，没有执行系统内存清缓存或终止服务。

清理期间检测到另一个任务新建并更新Paper DRO实验目录。已跳过 `CCMKCP/work/paper_dro_ji_globalub_v2_20261212` 及关联的 `CCMKCP/work/paper_dro_eval_fft_cdf_20261210`，避免影响并行工作。新增目录不在最初代码备份快照与原文件不可变性断言的范围内，全部保留在服务器。其余清理仍按明确的历史文件清单执行。

| 项目 | 实测结果 |
|---|---:|
| 目录清理前 | 50.505 GiB |
| 目录清理后 | 4.544 GiB |
| 目录占用减少 | **45.962 GiB** |
| 删除运行输出文件 | 237,100 |
| 移除空目录 | 26,441 |
| 保留原文件 | 340,784 |
| GitHub代码备份文件 | 24,676 |
| 所在磁盘清理前可用 | 27.081 GiB |
| 所在磁盘清理后可用 | 73.028 GiB |
| 所在磁盘清理后使用率 | 83.16% |

目录减少量使用 `du -sx -B1` 实测，磁盘可用量使用statvfs；共享服务器其他任务也会改变整个文件系统的可用量。GiB=1024³字节。

代码、算法程序、构建支持、配置、复现元数据、输入数据、测试夹具和已有运行环境保留原位置。对盘点时确定保留的全部340,784个原文件进行了清理前后内容哈希核对，结果一致；对全部24,676个代码备份文件，还与GitHub备份清单逐项核对。修复版B1二进制SHA256仍为 `2eafaec77d9aa2374e10efbd9e20097693d970f0ce3df23a961ee0eea5f87f1f`。

未能可靠分类的文件保留。删除前检查原始文件的路径、大小、权限、mtime及inode，验证全部目标不包含源码扩展名、ELF/PE程序或shebang脚本；逐文件按冻结清单删除，再移除相应空目录。清理前检查非豁免目录中没有活动进程、没有进程打开待删除文件。首次检查因新增任务目录而在删除前中止，核实后明确排除上述Paper DRO目录，再完成清理。没有使用针对整个项目的递归删除命令。

代码备份压缩包294,009,146字节，SHA256为 `0e7c9fad6c7ee3e7181d6cd3eb64a7a612513dd808b5dfddec81e0ac9a969af8`，上传后已完整公开下载核对。服务器原代码未迁移或删除。

[下载全部代码与算法备份](https://github.com/quanliangwen/1/releases/download/parallel-test-solver-code-backup-20261212/parallel_test_solver_Code_Algorithms_20261212.tar.gz)

[备份Release](https://github.com/quanliangwen/1/releases/tag/parallel-test-solver-code-backup-20261212)

运行前备份提交：`e956aa0fbbf425b01a241d36d29db822e4d1de76`。原服务器保留 `.cleanup_20261212/` 中的清理清单及保留文件哈希凭据。详细删除清单见本目录DELETE_PLAN.json.gz，只有文件路径及校验元数据，没有实验结果内容。既有GitHub实验数据和结果资产未删除。
