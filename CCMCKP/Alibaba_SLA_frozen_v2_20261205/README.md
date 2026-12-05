# Alibaba CCMCKP SLA 冻结版 v2

已完成训练数据驱动的 SLA 修正，8 例独立整数计数卷积核验通过。原始、训练与未来留出文件内容保持不变；未运行优化求解器。

| 微服务数 | 紧 SLA / ms | 松 SLA / ms |
|---|---:|---:|
| 10 | 211 | 242 |
| 20 | 245 | 284 |
| 30 | 261 | 304 |
| 50 | 341 | 427 |

**基线差异：** v1 的 4857 个清单文件内容全部核验通过，但原验证脚本因既有硬链接声明不符而失败。v1 未修改；v2 单独记录差异并通过新版校验。

## 完整数据下载

以下分卷组成完整 tar.gz，包含 13 个原始文件、全部处理后数据、脚本及审计材料。必须下载全部分卷，并校验 ARCHIVE_PARTS_SHA256.json。

- [Alibaba_SLA_frozen_v2_20261205.tar.gz.part001](https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-sla-v2-20261205/Alibaba_SLA_frozen_v2_20261205.tar.gz.part001) (1,073,741,824 bytes)
- [Alibaba_SLA_frozen_v2_20261205.tar.gz.part002](https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-sla-v2-20261205/Alibaba_SLA_frozen_v2_20261205.tar.gz.part002) (1,073,741,824 bytes)
- [Alibaba_SLA_frozen_v2_20261205.tar.gz.part003](https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-sla-v2-20261205/Alibaba_SLA_frozen_v2_20261205.tar.gz.part003) (524,400,501 bytes)
- [ARCHIVE_PARTS_SHA256.json](https://github.com/quanliangwen/1/releases/download/ccmckp-alibaba-sla-v2-20261205/ARCHIVE_PARTS_SHA256.json) (851 bytes)

Windows 合并与解压示例（在包含全部分卷的目录中运行）：

```powershell
$parts = Get-ChildItem -File 'Alibaba_SLA_frozen_v2_20261205.tar.gz.part*' | Sort-Object Name
$output = [System.IO.File]::Create((Join-Path (Get-Location) 'Alibaba_SLA_frozen_v2_20261205.tar.gz'))
try { foreach ($part in $parts) { $inputStream = $part.OpenRead(); try { $inputStream.CopyTo($output) } finally { $inputStream.Dispose() } } } finally { $output.Dispose() }
tar -xzf Alibaba_SLA_frozen_v2_20261205.tar.gz
python "Alibaba_SLA_frozen_v2_20261205/验证本地数据.py"
```

完整口径见 README_数据说明.md；远端校验记录见 GITHUB_ASSET_VERIFICATION.json。清单 SHA256：`a613d6854f0b6a9165eb2455dce4f533a9f9b07f5de6eb0cd8cbaae42a93dd87`。
