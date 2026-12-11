# US BTS 处理数据与来源说明

[下载处理好的数据压缩包](https://github.com/quanliangwen/1/releases/download/ccmckp-us-bts-processed-data-20261211/CCMCKP_US_BTS_processed_data_20261211.zip) · [下载中文 Word 说明](https://github.com/quanliangwen/1/releases/download/ccmckp-us-bts-processed-data-20261211/CCMCKP_US_BTS_Data_Description_20261211.docx) · [在线阅读完整说明](数据来源与处理说明.md)

这份交付整理既有冻结的真实数据基准，不重新抽样，不改动成本、分组或阈值。数据包内也包含 Word 和 Markdown 说明，无需下载大型求解日志。

- 原始来源：美国交通部 BTS 的36个月 ONTIME.TD 航班产品（2022–2024）和8季度 DB1B.PUBLIC 客票产品（2022–2023），共44个官方归档。
- 清洗结果：50个有向城市市场、533个机场与营销航司选项；完整训练池1,756,822条，2024留出池846,773条。
- 标准输入：m=10/20/30/50四档嵌套实例，每选项500条训练记录，紧松阈值共8个案例。
- 附带：处理脚本、原始文件URL和SHA256、筛选冻结结果、抽样种子、精确SLA证明、读取示例及全包校验清单。

解压后运行 `python scripts/verify_package.py`；安装 numpy 后可运行 `python scripts/verify_package.py --arrays` 和 `python examples/read_dataset.py`。原始ZIP不在本包内，可从[已核验原始归档](https://github.com/quanliangwen/1/releases/tag/ccmckp-us-bts-official-products-20261210)下载；对应官方入口和文件版本见说明及 metadata。

概率针对正常完成航班，并采用独立经验分布假设；SLA是实验标定值，不能据此声称对真实未来联合运营的P99保证。17个留出样本少于200条的选项完整保留。详细定义与限制请阅读说明。
