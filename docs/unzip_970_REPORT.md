# 任务 B 报告：HISI_970.zip 解包尝试与镜像核对

- 日期：2026-12-19（UTC+8）
- 范围：只读分析 + 离线/联网尝试解包；未连接手机、未写底层、未改动原包。
- 交付目录：`D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\unzip_970\`

## 1. 结论（速览）

- **未拿到密码，未解出任何镜像**。目标 `HISI_970.zip` 仍是 ZipCrypto 加密状态，三个成员的明文内容无法读取，**无法计算其三文件 SHA-1，也无法与 k970unlock 的 GOOD_SHA1 做一致性核对**。
- 离线字典 + 短数字爆破已穷尽可行空间（1–7 位纯数字、10k/100k/定制 2 万词字典 + 约 200 弱口令/品牌/型号/拼音词），**均未命中**。
- 备选来源核查：Kirin-Tool 自带的 hisi970 `.ktl` 镜像可被其内嵌私钥离线解密，但解出的三件与 GOOD `hisi970` **全部哈希不一致**，也不等于记录在案的 `hisi970_V2`；**不能作为参考镜像替代**。
- 公开网络上未检索到该 zip 的公布密码，也未在公开 PotatoNV / HiSiBootloaders 树中找到 hisi970 工厂镜像。

## 2. 目标包结构与加密细节

目标文件：`...\program\data\HISI_970.zip`

| 项 | 值 |
|---|---|
| 文件大小 | 6,101,824 字节 |
| 目标包 SHA-1 | `4d80e24858bb10a88b261ce39a6c05a66cebb1b3` |
| 成员数 | 3 |
| 压缩方式 | method=8（deflate），三件均是 |
| 标志位 | flags=0x0009（bit0=加密，bit3=data descriptor） |
| 加密算法 | 传统 **ZipCrypto**（非 AES；AES 应为 method=99） |
| 全局 comment | 无 |
| extra 字段 | 36 字节 NTFS 时间戳（`0a 00 20 00 ...`） |
| 校验成员 | `sec_usb_xloader2.img`，raw_time=`0x7974`，加密头 `26 43 a6 b9 a5 71 38 2e ec c9 94 60` |

| 成员名 | 解压大小(usize) | 压缩大小(csize) | CRC-32 |
|---|---|---|---|
| sec_usb_xloader.img | 139,264 | 89,071 | `0xa56466dc` |
| sec_usb_xloader2.img | 40,960 | 23,474 | `0x37b7b146` |
| sec_fastboot.img | 5,990,400 | 5,988,763 | `0x59cf4a0c` |

成员名与 k970unlock 参考镜像的映射（按上传链路 xloader → uce → fastboot）：

| k970unlock 期望 | 目标 zip 成员 |
|---|---|
| xloader.img | sec_usb_xloader.img |
| uce.img | sec_usb_xloader2.img |
| fastboot.img | sec_fastboot.img |

> 说明：目标成员名带 `sec_usb_`/`sec_` 前缀，且 uce 成员在包内名为 `sec_usb_xloader2.img`；若后续解包，需按尺寸/内容/清单核对映射，不能仅按文件名对应。

## 3. 解包与 GOOD_SHA1 核对结果

### 3.1 目标包（HISI_970.zip）

- 密码：**未获取**；解包：**失败**。
- 三件明文 SHA-1：**无法计算**（密文不可读）。
- 与 k970unlock GOOD_SHA1 一致性：**无法核对**。

参考 GOOD_SHA1（仅核对用，不要求一致）：

| 镜像 | GOOD_SHA1 |
|---|---|
| xloader.img | `9b02bbc87743b18b4ed8f151959f11b9bea9dc0f` |
| uce.img | `3654556fbb158a55fd1a221bd161939757311362` |
| fastboot.img | `c2968fc1e4f002978d9fd91ff9bff6844049da75` |

参考 V2 哈希集合（拒绝 by name）：`867f3cc2cdafb5321003d8e43eccfadd4f20556c`、`65809664948aa6d9e6b86479f43ceb1775f3a6eb`、`4f00d546b3263a0b12b0faaec1d77059062183e2`。

### 3.2 备选镜像：Kirin-Tool `.ktl`（已解密，哈希不一致）

来源：本地 `loader_search\downloads\Kirin-Tool-master.zip` 内 `loaders\hisi970\`。
`.ktl` 容器结构：2 字节 BE 长度(eklen) → 加密 AES 密钥(eaek) → 16 字节 IV → 密文；
解密路径：RSA-OAEP/SHA256 用内嵌 RSA 私钥解出 32 字节 AES 密钥 → AES/CBC/PKCS7 解出明文（复现脚本 `decrypt_ktl.py`）。

| .ktl | 明文大小 | 明文 SHA-1 | GOOD 比对 | GOOD_SHA1 |
|---|---|---|---|---|
| xloader.ktl → xloader.img | 139,264 | `5c792544959b03ef50076ff71e7711a436f1d94d` | **DIFF** | `9b02bbc8…` |
| uce.ktl → uce.img | 40,960 | `c5005f9bc2a3c233fe45e8f838c549c4f5dd5905` | **DIFF** | `3654556f…` |
| fastboot.ktl → fastboot.img | 5,986,304 | `ea620f2ff2f9671f5589011373ea4d2858feb01f` | **DIFF** | `c2968fc1…` |

- 三件哈希**均不命中** GOOD，也**均不在** V2 哈希集合内；属第三种 970 构建。
- 尺寸对照：xloader/uce 与目标包同尺寸（139,264 / 40,960），但 fastboot 明文 5,986,304，比目标包 `sec_fastboot.img` 的 5,990,400 小 4,096 字节。
- 明文头部已校验为真实 loader：uce 内含 `xloader` 字符串，fastboot 在 0x20 处含 `BOOTMAGICNUM`。
- **结论：Kirin-Tool 的 970 镜像不能作为 k970unlock 参考镜像使用；其许可为 Read-Only Reference，亦不得直接搬入主路工具。**

## 4. 已试爆破范围与结果

爆破器：`crack_zip.py`（ZipCrypto 12 字节头校验，data-descriptor 包取 DOS 时间高字节，否则取 CRC 高字节；命中后再用 `zipfile` 完整解包复核）。
自测：7z 自建 ZipCrypto 测试包密码 `test123` 可被正确命中并解包，工具链路有效。

### 4.1 字典（全部未命中）

| 字典 | 规模 |
|---|---|
| 10k-most-common.txt | 10,001 词 |
| 100k-ncsc.txt（NCSC 100k） | 99,839 词 |
| 500-worst.txt | 499 词 |
| custom.txt（厂商/型号/拼音/键盘序/弱口令词根 + 尾巴变异） | 20,070 词 |
| 手工弱口令/品牌/型号/拼音词 | 约 200 个：123456、88888888、hunter、hisi970、kirin970、nova4、vce、mrtkey、52pojie、5201314、admin、password、qwerty、abc123、1qaz2wsx、huawei、huawei123、hunter2022、UPtools、blank、Uptools、UPtool、mrt、MRT 等 |

### 4.2 纯数字（已穷尽 1–7 位）

- 本轮：`--gen-digits 7`，共试 **11,111,136** 个候选，用时 101.8s，速率约 10.9–14.6 万/s，**未命中**。
- 此前会话：已穷尽 4 位（0000–9999）与 6 位（000000–999999）纯数字。
- 未尝试：8 位及以上纯数字（100M 量级，且作为压缩包口令概率低）；更长数字/字母混合需更大字典或运行时取口令，见第 7 节。

## 5. 失败原因 / 阻塞点

1. **口令不在已测的短数字与常见词空间内**：字典与 1–7 位数字均未命中，头校验误报率约 1/256，候选需过完整解密复核。
2. **口令编译在加壳主程序内，离线字符串不可见**：
   - `hw_flasher.exe`（5.1 MB）为 VMProtect 加壳（`.vmp0`/`.vmp1` 节，C++Builder/Borland）；zip 解密经 `zlibwapi.dll` 的 `unzOpenCurrentFilePassword` 调用；壳内常量在导出字符串中不可见。
   - 脚本侧只对 `hw_flasher.7z` / `hw_tool_cn.7z` / `crack/*.7z` 用密码 `123` 解压（见 `unzip.bat`）；`data/*.zip` 由 exe 运行时用内部常量解密，`123` 仅对 7z 破解包有效，对 data zip 无效（已实测拒绝）。
3. **公开渠道无现成答案**：联网检索未发现 HISI_970.zip 的公布密码；公开 PotatoNV 兼容清单仅列 620/650/655/658/659/925/935/950/960，明确 970 列为不兼容；本地两份 PotatoNV-next 压缩包与 HiSiBootloaders master 均无 `hisi970/` 目录。

## 6. 其它提图途径评估（均未成功拿到参考三件套）

| 途径 | 核查结果 |
|---|---|
| 同级 `data\*.zip`（11 个） | 全部 ZipCrypto 加密；空口令/123/常见弱口令/UPtools 均被拒；是否共享同一口令未证实。共享口令若成立，破开任一兄弟包即可解开 HISI_970，但本轮字典在 HISI_970 上未命中。 |
| `xx_970.rar`（RAR4，70,546 B） | 头部未加密、可列目录：`sec_fastboot2.img.dll` 96,256 B、`sec_usb_xloader2.img.dll` 60,928 B（2015-09-16，改后缀镜像）；7z 解压报错（取出 0 字节），且为小型 “2” 变体，非主链 xloader/uce/fastboot。 |
| 本地 `pnv\bootloaders\` | 仅 620/620c/65x_a/65x_b/950/960，无 970。 |
| 本地两份 PotatoNV-next 压缩包 | `PotatoNV-next-v2.2.1-x86.zip`、`PotatoNV-next-v2.2.1_2022.03-x86.zip` 均无 hisi970 目录。 |
| Kirin-Tool `.ktl` | 可解密但 DIFF 构建（见 3.2），非参考镜像。 |
| 公开镜像站 / GitHub 分支 | 未定位到含 GOOD 三件套（`9b02bbc8…` / `3654556f…` / `c2968fc1…`）的镜像。 |
| data 目录裸镜像 | `persist.img`、`FRP_80000.BIN` 哈希与 GOOD 不符；`userdata.img` 为用户数据分区，非引导链。 |

## 7. 未采取的较重路线（超出本次只读范围，供后续）

1. **运行时取口令（最直接）**：在调试器/API 钩子里运行 `hw_flasher.exe`，拦截 `zlibwapi` 解压/口令回调，截获传给 zip 的口令字符串。注意：程序请求管理员权限，界面会报 “mrt dongle not found” / “welcome to run mrt software--huawei system”，无加密狗/授权时可能走不到解密分支。
2. **VMProtect 逆向**：定位壳内编译的 zip 口令常量（投入高，未展开）。
3. **补齐公开 GOOD 镜像**：k970unlock README 称 GOOD 镜像随 PotatoNV-next 发布资产分发；本地缺失的其它发布资产（x64/其它包）需在可访问网络环境核验，到位后用 `k970unlock.py --check` 做 SHA-1 闸门核验，确认是 `hisi970` 而非 `hisi970_V2`。
4. **ZipCrypto 已知明文攻击**：需先持有目标某成员的明文（本地无；Kirin-Tool 明文哈希已证实与目标不同，不能复用）。

## 8. 产物清单（unzip_970\）

脚本与数据：

- `crack_zip.py` — ZipCrypto 爆破器（导出 `check_ok / try_password / load_zip / header_byte11`）。
- `decrypt_ktl.py` — Kirin-Tool `.ktl` 解密 + SHA-1 核对脚本。
- `inspect_zips.py` / `inspect_report.txt` — 同级 zip/rar 结构解析与全量成员 CRC/尺寸/extra。
- `scan_all.py` — 遍历 data 目录 zip 探测弱口令。
- `make_dict.py` — 定制字典生成器。
- `pe_scan.py` / `pe_scan.json` / `pe_summary.json` — PE 类型与加壳扫描。
- `strings_dump.py` 及 `strings_*.txt` — ASCII/UTF-16 字符串导出。
- `debug_crypto.py` — 密钥/CRC 对照调试脚本。
- `dict\` — 四份字典（10k / 100k-ncsc / 500-worst / custom）。
- `digit7_run.log` — 1–7 位数字枚举运行日志（11,111,136 候选，未命中）。
- `crack_report.txt` — 历次字典/数字爆破记录。
- `kirin_tool_hisi970\` — 原始 `.ktl` 四件（含 null.ktl）。
- `ktl_decrypted\` — 解密后的 xloader/uce/fastboot 明文（DIFF 构建，非参考镜像）。
- `rar970_plain\` — `xx_970.rar` 解压尝试目录（0 字节，未取到内容）。
- 测试残留：`test.zip`、`sample.txt`（7z 自建 ZipCrypto 自测包，非交付物）。

## 9. 环境与工具

- 宿主机 Windows，PowerShell 7.6.4，Python 3.13.16；爆破器头校验速率约 10.9–14.6 万候选/s。
- 7z：`D:\G\github\实用工具\huawei-usb-com1\_7zip\full\Files\7-Zip\7z.exe`（23.01）。
- 依赖：本轮为解密 `.ktl` 安装了 `pycryptodome`（仅用于备选镜像核对，不影响目标包分析）。
