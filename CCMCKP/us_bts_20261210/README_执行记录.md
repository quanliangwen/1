# US BTS CCMCKP 执行记录

执行日期：2026-12-10（Asia/Shanghai）。

**当前结果：Step 0 被官方数据下载连接故障阻塞，数据集未构造完成。**

本目录为指定 SOP 的实际执行证据和 Step 0 可重试脚本，不是已通过验收的真实航空基准数据集。

## 已执行

- 读取用户指定的 `CCMCKP_US_BTS_航空真实数据集_下载处理与建模操作文档.md`。
- 根据 SOP 登记 36 个月 On-Time Marketing Carrier 与 8 个季度 DB1BMarket 的精确 URL。
- 本机 urllib 直连：RemoteDisconnected。
- 本机 curl_cffi Chrome 指纹访问 On-Time 2022-01：连续三次 ConnectionError，curl 56，连接被断开；详见 `metadata/STEP0_DOWNLOAD_STATUS.json`。
- 本机 curl_cffi 访问 DB1BMarket 2022 Q1：同样 curl 56。
- 带 www 的官方域名、HTTP 入口以及 IPv4/HTTP 协议配置探测均未成功。
- 现有计算服务器只读网络探测：ConnectionResetError。
- Playwright Chrome 启动失败；之后启动本机真实 Chrome 访问官方 PREZIP，页面明确显示“未发送任何数据 / ERR_EMPTY_RESPONSE”。
- 官方目录的网页检索索引包含所需文件名；索引可见不代表本机已能下载。
- 编写并运行原始文件验收器：**FAIL，0/44，有 44 个缺失文件，没有创建 RAW_SHA256SUMS.json**。
- 六项脚本隔离测试 PASS；测试使用临时合成 ZIP，仅证明验收脚本行为，不能当作真实数据验收。

## 未执行

Step 1—5 均未执行：没有市场扫描、没有冻结 Top-50、没有真实美元成本、没有训练池或 2024 留出池、没有 SLA 标定、没有 8 案例、没有求解器冒烟测试、没有五算法对比和 OOS 评测。

按 SOP 的顺序门禁，须先取得并核验全部 44 份真实归档，才可开始训练窗扫描。不得以空文件、合成数据、抽样子集或者脚本测试结果冒称完成。

## 继续执行

在可正常访问 BTS 的环境中，把本目录作为临时计算工作区，安装 requirements.txt 后执行：

```text
python scripts/00_download_bts.py
python scripts/00_verify_raw.py
```

或者用 `--root` 指定临时数据工作区；若已有全部归档，直接放在 `raw/ontime/`、`raw/db1b/` 后运行验收器。文件名必须与 `metadata/DOWNLOAD_TASKS.json` 一致。现有原始 ZIP 从不被覆盖，完整验收通过后才创建冻结清单；清单存在时只比较、不改写。每次成功下载后间隔 3—6 秒，单线程；一个文件三次失败即停止，避免连续请求全部 44 个不可访问地址。

`00_verify_raw.py` 校验 ZIP 魔数、完整 CRC、CSV 表头必需列和 SHA256。Step 0 的 2024 检查仅读取表头、压缩归档字节和 CRC，不分析观测行。完整原始归档的验收不代替 Step 1 的记录级年度和字段合法性校验。

后续执行应继续遵守：只用 2022—2023 年进行筛选与标定；冻结后才分析 2024 观测；留出文件与 benchmarks 物理隔离；严格事件 `sum < T`；真实整数卷积验收未通过前不运行算法对比。

交付位置为 GitHub `quanliangwen/1` 仓库 `CCMCKP/us_bts_20261210/`。本次没有取得原始数据，因此没有上传任何原始 ZIP 或基准数据。计算所用本地目录仅为临时工作区。

## 文档执行中需保留的口径

原文“全真实”与“100% 兼容”属于待数据和源码实测确认的预期，当前没有实验依据证明。本机已检查现有 `main.cpp`，确认 `--evaluate`、`--manifest`、`--cases` 参数确实存在，但这不等于已完成数据加载冒烟测试。取消/备降删失与选项之间的独立性假设，应在最终数据说明中明确披露。

原文 Step 3 将标定和留出导出写在同一步；真正实现时应先在不读取留出观测的构造模块完成训练样本和 SLA，再单独导出已冻结映射的留出文本。

## 来源

- 用户指定 SOP（本次执行的操作规范）。
- BTS 官方原始下载目录：https://transtats.bts.gov/PREZIP/
- 机器执行证据：本目录 metadata 下的 JSON。
