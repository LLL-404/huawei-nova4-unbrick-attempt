# Kirin 970 factory loader 三件套 — 检索与校验报告

任务：找 k970unlock 认可的 hisi970 签名 factory loader（xloader.img / uce.img / fastboot.img + manifest.xml），
按 SHA1 核对目标集合与 hisi970_V2 干扰集合。全程只读 / 下载 / 校验，未连接手机，未改系统设置。

## 1. 结论：已找到目标集合（三件套 SHA1 全部命中）

来源仓库：**https://github.com/werasik2aa/UnlockedHuaweiBootloader**（默认分支 `main`）
配套工具仓库：https://github.com/werasik2aa/Huawei-Unlock-Tool
仓库内分发包：内层压缩包 `hisi970.zip`（6,113,811 字节）；同目录另有 `hisi970_V2.zip`（5,159,271 字节，干扰集合）。

本地交付目录：`D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\loader_search\bootloaders\hisi970\`

| 文件 | 大小(字节) | SHA1 | 目标哈希 | 结果 |
|---|---:|---|---|---|
| xloader.img  | 139,264 | `9b02bbc87743b18b4ed8f151959f11b9bea9dc0f` | `9b02bbc87743b18b4ed8f151959f11b9bea9dc0f` | ✅ 命中 |
| uce.img      |  40,960 | `3654556fbb158a55fd1a221bd161939757311362` | `3654556fbb158a55fd1a221bd161939757311362` | ✅ 命中 |
| fastboot.img | 5,992,448 | `c2968fc1e4f002978d9fd91ff9bff6844049da75` | `c2968fc1e4f002978d9fd91ff9bff6844049da75` | ✅ 命中 |
| nvme.img     | 131,072 | `0d7fc1c705d624ca6ef23c18fca34120863eab4f` | （k970unlock 忽略，不在 manifest） | 附带 |

manifest.xml（`bootloaders/hisi970/manifest.xml`）地址与 k970unlock `GOOD_ORDER` 一致：

```
xloader.img  @ 0x00022000  (xloader)
uce.img      @ 0x60049000  (uce)
fastboot.img @ 0x16800000  (fastboot)
```

离线复核：`python k970unlock.py --check --loader <bootloaders\hisi970>` 输出三件套全部 `ok`，
`Loader folder OK`（libusb64.dll 缺失提示与 loader 校验无关，属于后续 fastboot 阶段）。

## 2. 干扰集合 hisi970_V2：已核对，三个哈希全部对应

本地目录：`loader_search\bootloaders\hisi970_V2\`（来源内层包 `hisi970_V2.zip`）

| 文件 | 大小(字节) | SHA1 | 干扰哈希 | 结果 |
|---|---:|---|---|---|
| xloader.img  | 139,264 | `867f3cc2cdafb5321003d8e43eccfadd4f20556c` | `867f3cc2cdafb5321003d8e43eccfadd4f20556c` | ✅ 干扰项 |
| uce.img      |  40,960 | `65809664948aa6d9e6b86479f43ceb1775f3a6eb` | `65809664948aa6d9e6b86479f43ceb1775f3a6eb` | ✅ 干扰项 |
| fastboot.img | 5,038,080 | `4f00d546b3263a0b12b0faaec1d77059062183e2` | `4f00d546b3263a0b12b0faaec1d77059062183e2` | ✅ 干扰项 |

`k970unlock.py --check --loader <hisi970_V2>` 按预期拒绝并退出码 1：
`xloader.img is from the hisi970_V2 loader set. … V2 is a different build`。

## 3. Kirin-Tool 的 .ktl 加密包已复现解密，但属第三变体，未命中

仓库：https://github.com/kethily-daniel/Kirin-Tool（`main`，117 个文件，82.7MB）
本地归档：`loader_search\downloads\Kirin-Tool-master.zip`（71,322,535 字节）；源码解包于 `loader_search\extracted\Kirin-Tool\`。

该仓库 `loaders/<cpu>/` 下放加密 `.ktl`。解密逻辑（`Security/CryptoUtil.cs` 的 `DTL`）已在 Python 复现
（脚本 `loader_search\decrypt_ktl.py`）：

1. `Constants.FBK` 经 **4 层嵌套 Base64** 解码得到 RSA **私钥** PEM（BC `PemReader`）。
2. `.ktl` 布局：大端 u16 `eklen` → `eaek[eklen]` → 16 字节 IV → AES-CBC/PKCS7 密文。
3. 用嵌入私钥做 **RSA-OAEP（SHA256，MGF1-SHA256，无 label）** 解开 `eaek` 得 AES 密钥；再 AES/CBC/PKCS7 解出镜像。
4. 算法名常量经 2 层 Base64：`AES/CBC/PKCS7Padding`。

**流水线有效性对照**：取官方明文 hisi960 三件套做对照组，解密后与本地 `pnv\bootloaders\hisi960\`
逐字节一致（xloader / uce / fastboot 三个 SHA1 全部相等），证明解密方法正确。

Kirin-Tool 自带 hisi970 解出的是**第三个构建**，既不等于 GOOD 也不等于 V2：

| 文件 | 大小(字节) | 解密后 SHA1 | 比对 |
|---|---:|---|---|
| xloader.ktl  | 139,264 | `5c792544959b03ef50076ff71e7711a436f1d94d` | 非 GOOD / 非 V2 |
| uce.ktl      |  40,960 | `c5005f9bc2a3c233fe45e8f838c549c4f5dd5905` | 非 GOOD / 非 V2 |
| fastboot.ktl | 5,986,304 | `ea620f2ff2f9671f5589011373ea4d2858feb01f` | 非 GOOD / 非 V2 |
| null.ktl     | 1 字节 | `5ba93c9db0cff93f52b521d7420e43f6eda2784f` | 占位空镜像 |

## 4. 已排查的来源与结果

| # | 来源 | 结果 |
|---|---|---|
| 1 | 本地 `pnv\bootloaders\`（v2.2.1 x86 zip，5,422,111 B） | 仅 620 / 620c / 65x_a / 65x_b / 950 / 960，**无 hisi970** |
| 2 | GitHub `mashed-potatoes/HiSiBootloaders`（master，API 递归树） | 仅到 hisi960（另有 925/935），**无 hisi970**；`kitsuned/HiSiBootloaders` 为同镜像 |
| 3 | GitHub `kitsuned/PotatoNV` releases：v2.2.1 zip（5,422,111 B）= 本地副本，无 970；`2022.03` zip（6,506,263 B，经 ghproxy 下载） | 仅 620/620c/65x_a/65x_b/925/935/950/960，**无 hisi970**；其余 v2.1.0 / v2.0.1 / v2.0.1-2 / v2.0.0 为更早版本，README 明确 970 不兼容 |
| 4 | AndroidFileHost flid=338052（`[MazGadget.com]PotatoNV-next-v2.2.1_2022.03-x86_2.zip`） | **404 文件已删除**，无法获取 |
| 5 | GitHub `werasik2aa/UnlockedHuaweiBootloader`（main，外层 248,710,352 B） | ✅ **命中**：内层 `hisi970.zip` = 目标三件套；`hisi970_V2.zip` = 干扰集合 |
| 6 | GitHub `kethily-daniel/Kirin-Tool`（main） | 加密 .ktl 包，解密后为第三变体，未命中（见第 3 节） |
| 7 | GitHub `nyvexis1/k970unlock`（k970unlock 本体） | 仅源码 / 文档 / libusb，**不随包附带镜像**，与 README 一致 |
| 8 | `kasnria001/KirinTool.ImageFlasher`、`werasik2aa/Huawei-Unlock-Tool`、`Redminote11tech/huawei-unlock-tool-linux`、`FrgfA4ftfzTdfyyyr5f6tESD3/huawei_kirin_toolkit` | 代码 / 工具仓库；镜像目录里只有 FRP 分区镜像、oeminfo 模板与 hesi-nve 二进制，**无 xloader/uce/fastboot 970 集合** |
| 9 | 论坛线索：16rd 镜像帖（bbs.16rd.com/thread-621837） | 转载的即第 3 项 6.2MB `2022.03` 包，已核实无 970 |

## 5. 卡点与备注

- **官方 PotatoNV 从未公开 hisi970 目录**：v2.2.1 与 2022.03 两个 release 均未打包 970；README 中
  “bootloaders/hisi970 来自 PotatoNV-next v2.2.1” 的说法与实际 release 内容不符。目标三件套实际流通于
  `werasik2aa/UnlockedHuaweiBootloader` 这套第三方解锁包中。
- **GitHub API 未认证限流**：60 次/小时，检索中途耗尽（重置于 00:21:55Z）；仓库树/文件改用 jsdelivr CDN
  与 ghproxy codeload 归档完成核查。
- **AFH 镜像已失效**：flid=338052 返回 404；未在其余网盘/论坛找到第二个独立副本。
- **镜像在磁盘上是加密形态**：k970unlock README 注明 loader 仅由 BootROM 加载时解密；本报告的 SHA1 均为
  分发包内明文 blob 的离线校验结果，与工具内置 `GOOD_SHA1` 逐一相等。
- **许可注意**：`UnlockedHuaweiBootloader` 仓库未附带 LICENSE；`Kirin-Tool` 为 Read-Only Reference
  License（禁搬运/再分发）。本次仅本地分析与留存，**请勿公开转发这些镜像**。

## 6. 本地文件清单（`loader_search\`）

```
bootloaders\hisi970\        目标集合（xloader.img / uce.img / fastboot.img / manifest.xml / nvme.img）
bootloaders\hisi970_V2\     干扰集合（同上四件）
downloads\                  各来源原始归档（Kirin-Tool-master.zip、UnlockedHuaweiBootloader-master.zip 等）
extracted\UHB\...           内层 hisi970.zip / hisi970_V2.zip 解包结果
extracted\Kirin-Tool\...    Kirin-Tool 源码与 .ktl 原始包
decrypt_ktl.py              .ktl 解密复现脚本（含 hisi960 对照校验）
check_sha1.py               UHB 两套镜像 SHA1 核对脚本
analyze_ktl.py / layers.py  FBK 多层 Base64 解码辅助脚本
REPORT.md                   本报告
```
