# US BTS 重新执行记录

日期：2026-12-10。

**最终状态：本机与 GitHub 托管运行器均未取得有效 ZIP，仍阻塞于 Step 0。修正后的验收目标为 52 份，实际有效归档为 0。未生成训练集、留出集、SLA、算例或算法结果。**

云端运行：https://github.com/quanliangwen/1/actions/runs/48498588264

该运行于 2026-12-10 15:47:02—15:47:33（Asia/Shanghai）执行下载，首份 On-Time 2022-01 官方 ZIP 连续三次返回 curl 56 / Connection reset by peer，进程退出码 2。后续完整验收和 Release 上传按门禁跳过；已成功上传失败证据 artifact，并将其中 JSON 长期保存到本目录 metadata/CLOUD_DOWNLOAD_STATUS.json。没有创建原始数据 Release。原始 artifact 的 ZIP SHA256 为 3c792ad59a530c7b5fb3f8038a4b0647c4c74e3097dd363129ff8d771fb3d6a2。

本目录 STEP0_DOWNLOAD_STATUS.json 是本机按原 44 文件清单的实际重试；CLOUD_DOWNLOAD_STATUS.json 是云端按修正后 52 文件清单的实际重试；最新 STEP0_VERIFY_REPORT.json 已按修正后 52 文件清单核验，缺失 52 份。仅首份文件进行三次下载，不能把其余未尝试文件描述成均已请求失败。

本机重新执行下载器，首份 On-Time 2022-01 官方 ZIP 连续三次失败（curl 56，连接断开）。重新运行验收器：0/44，FAIL，未冻结原始哈希清单。

另外检查已有 HTTP/SOCKS 代理、Chrome/Firefox TLS 指纹、www 官方入口、DB1BMarket 首份季度归档及使用官方真实 IP 的请求，仍未取得有效 ZIP。Google 连接和公共 DNS HTTPS 查询可用，不能据此认定 BTS 连接可用。

独立浏览器打开官方 PREZIP 返回 ERR_EMPTY_RESPONSE；Playwright 浏览器启动失败。未修改系统代理、VPN、DNS、证书或安全设置。

为排查本地网络出口问题，本次增加一次性 GitHub 托管运行器任务。它只可手动触发，不含定时或 push 触发器。运行器单线程下载 52 个归档（原有 44 个归档，加 8 个训练期 DB1BTicket 季度归档），每次间隔 3—6 秒；先通过完整 ZIP、列名、SHA256 验收，再将原始归档与冻结哈希上传 GitHub Release。失败时保留执行证据，且不宣称原始数据或建模完成。

后续市场筛选、池物化、SLA 标定和五算法评测必须等待真实归档下载验收成功。

本目录 metadata 内为本机本次实际执行证据；云端结果以 GitHub Actions 运行日志及随后的 CLOUD_RESULT.json 为准。

## 已核实的 SOP 字段错误与必要修正

官方完整 Market 字段表不含 DollarCred；Ticket 表含该列。因此不降低票价可信度筛选要求，改为补充 2022—2023 年 8 个 DB1BTicket 季度 ZIP，按 (Year, Quarter, ItinID) 将 DollarCred 关联到 Market。Market 验收增加 ItinID，Ticket 验收要求 Year、Quarter、ItinID、DollarCred。原 44 文件的实现保留在上级目录作历史记录；本次云端使用 retry/scripts 下的 52 文件修正版。修正版已通过六项隔离测试，测试不代表真实数据验收。

来源：
- https://transtats.bts.gov/Fields.asp?gnoyr_VQ=FHK
- https://www.transtats.bts.gov/Fields.asp?gnoyr_VQ=FKF

第一次托管任务因 job 级 env 不支持 runner.temp 表达式而被 GitHub 拒绝，尚未运行任何下载；已将临时路径修正为 Ubuntu 运行器 /tmp/ccmckp-bts，再手动触发。

## 恢复执行

可在 GitHub Actions 的 CCMCKP BTS one-time download 工作流中手动运行，或在可访问官方的数据环境执行本目录 scripts/00_download_bts.py 和 scripts/00_verify_raw.py。本次没有留下后台轮询或定时任务，云端作业已结束。

若已有原始 ZIP，请提供其所在目录；通过 52 份归档的 CRC、表头和冻结 SHA256 后，才继续市场扫描、Ticket—Market 关联、训练池构造、SLA 与优化实验。不会把脚本隔离测试的 PASS 当作真实数据验收。
