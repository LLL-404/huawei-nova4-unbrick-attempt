# 华为 nova 4（VCE-AL00 / Venice，Kirin 970）免费备选救砖路线与固件来源调研

- 调研日期：2026-12-19（UTC+8）
- 设备：华为 nova 4，VCE-AL00（Venice），Kirin 970，黑砖；USB 枚举 `12D1:3609`（HUAWEI USB COM 1.0），未拆机。
- 调研范围：只读调研，未连接手机、未下载 >500MB 固件、未执行任何写底层操作。
- 主路（已立项）：开源 HiSilicon IDT 路线（k970unlock 同协议）→ RAM 传 xloader/uce/fastboot → 工厂 fastboot（`18D1:D00D`）→ 刷回。本文只做主路之外的备选与后续固件/命令核查。
- 本地参照：`00-当前状态总览.md`、`B_IDT核验记录.md`、`plan/k970unlock/README.md`、`k970unlock.py`。

---

## 0. 结论速览（TL;DR）

1. **没有任何免费工具能在纯软件、不拆机的情况下把这台 970 黑砖拉起来**。k970unlock 作者明确结论："There is no software-only path on this SoC"；970 进 BootROM（`12D1:3609`）仍需短接硬件 testpoint。Sigma/DC-Phoenix 的"软件 testpoint"前提是设备还能进 Upgrade 模式（音量键组合插线），纯黑砖未必可达。
2. **五个被点名的开源仓库里，只有 Kirin-Tool 自带一套 970 工厂 loader（加密 `.ktl`）和 970 的 VCOM 上传实现**；huawei_kirin_toolkit 有 970 配置但不带 loader 镜像；KirinTool.ImageFlasher 是纯协议库；PotatoNV-crossplatform 与 96boards hisi-idt 是协议/上传器祖先，均不含手机 970 镜像。
3. **970 免费解锁目前只有 k970unlock 一条公开路径**（XDA 2026-12-15 发布，MIT，仅在一台 CLT-L29 9.1.0.311 上端到端验证过）。它和主路是同一套思路，不是另一条独立路线。
4. **付费工具全部要 license/credits**：DC-Phoenix/HCU 计时授权、Octoplus $89 加密狗或 $129/年、Sigma Plus 授权、ChimeraTool 授权；Octoplus 默认免费账号只覆盖 FRP/读写 Cert 等，且支持清单以 710/810/820/980/985/990 为主，970 不在其免费操作列表。
5. **固件可镜像站有多个 VCE-AL00 国行包**（EMUI 10 / HarmonyOS 2.0.0，4.7–5.35GB）；EMUI 9.0.1/9.1.0 早期包只在 AFH/第三方站点零星留存。官方 Firmware Finder 数据库 2026 年已停用，HiSuite 修复/eRecovery 都要求设备能进 fastboot 或 recovery，黑砖用不上。
6. **本地缺口（主路落地前必须先补）**：本地 `PotatoNV-next-v2.2.1-x86.zip` 和 `pnv/bootloaders/` 都**没有 `hisi970/` 目录**；k970unlock 需要的三张 970 loader 镜像（xloader/uce/fastboot，带 SHA-1 哈希闸门）当前不在本机，需先从对应发布资产或 loader 子模块核验补齐。

---

## 1. 开源仓库逐个核查

### 1.1 kethily-daniel/Kirin-Tool

- 仓库：https://github.com/kethily-daniel/Kirin-Tool
- 元数据：.NET 8 WPF 桌面工具，83 stars，最后推送 2026-09-11；README 自述 "We support Kirin 620-990 5g SoCs"，**970 在支持范围内**。
- 970 镜像/地址（`loaders/hisi970/`，文件为加密 `.ktl`）：

| 文件 | 大小（树内） | RAM 地址（`Services/FirmwareUnlocker.cs` CpuAddresses） | 说明 |
|---|---|---|---|
| `null.ktl` | 290 B | `0x22000` | null 占位镜像 |
| `xloader.ktl` | 见仓库 | `0x22000` | PwnFlag=true，走 head-resend / BootROM exploit |
| `uce.ktl` | 41,250 B | `0x60049000` | UCE 镜像 |
| `fastboot.ktl` | 5,986,594 B | `0x16800000` | 工厂 fastboot 镜像 |

- **VCOM / USB 下载实现**：
  - `Services/VcomFlasher.cs`：BootROM VCOM 通道，`12D1:3609`，115200，IDT head/data/tail/inquiry 帧；970 的 exploit 常量：xloader 起始 `0x2316D`（head resend），返回地址 `0x4DBC8`（ExploitBootrom）。帧格式与 PotatoNV `imageflasher.py` 同源。
  - `Services/USBUpdate/UsbDownloadService.cs`：另一路 **DBAdapter Reserved Interface** 串口（9600 波特）协议，读 `list.txt` + `.img` + `.img.header` 直接按分区刷写；这是设备已能暴露 USB Update 口之后的工厂下载协议，不是 BootROM 上传。
  - `Services/USBUpdate/SoftwareTestpointService.cs`：软件 testpoint 流程（见 §2.1）。
  - `Services/USBUpdate/XloaderPatcher.cs`：对本机 UPDATE.APP 解出的 XLOADER 做 patch。
  - `Services/FastbootClient.cs`：包一层 `fastboot/fastboot.exe`，命令含 `flash <part> <file>`、`erase frp/config`、`oem ...`、`getvar`、`oem unlock <code>`、`reboot-bootloader`、`reboot`。
- **镜像加密**：`.ktl` 由 `Security/CryptoUtil.cs` 的 `DTL()` 离线解密——RSA-OAEP/SHA256 包 AES 密钥（AES/CBC），RSA 私钥内嵌在 `Security/Constants.cs`（`FBK`，多层 base64 包裹的 PEM）。即工具自身可在本机解出明文 loader。
- **许可判断**：仓库是 **Read-Only Reference License**（禁止下载/克隆/再分发/衍生/商用/AI 训练）。它只能作为**协议与地址参照**，不能把其 `.ktl` 或解出的镜像直接搬进主路工具使用；且其 970 loader 构建版本是否与 k970unlock 哈希闸门要求的 `hisi970` 一致，未核验（k970unlock 对镜像有 SHA-1 硬闸门，构建不同会被拒）。
- 可用组件：VCOM 帧时序/ACK 重试/流控写法、970 RAM 地址表、软件 testpoint 的协议流程，均可作为主路实现的对照参考。

### 1.2 FrgfA4ftfzTdfyyyr5f6tESD3/huawei_kirin_toolkit

- 仓库：https://github.com/FrgfA4ftfzTdfyyyr5f6tESD3/huawei_kirin_toolkit
- 元数据：Python 工具包，16 stars，最后推送 2026-11-20。
- 970 配置：`hktool/kirin/chipsets.py` 含 `hisi970` profile，地址与 Kirin-Tool/k970unlock 一致：null `0x22000`、xloader `0x22000`（send_tail）、uce `0x60049000`、fastboot `0x16800000`；描述列出 Mate10/P20/Honor10/V10/Play/Nova3（nova 4 未列，但同为 970）。
- **不带 loader 镜像**：文件树无 `loaders/` 或镜像目录；`hktool/flashers/board_flasher.py` 解析 IDT Board Software XML，调用系统 `fastboot.exe` 按 XML 刷写（即 B 路线的板级软件方式）；`hktool/usb/serial_comm.py` 只做串口枚举 + HDLC 传输，`detector.py` 只识别端口。
- **判断**：970 的真正服务动作依赖配套工具（Kirin-Tool）或工厂 XML 板级包；本仓库自身不提供 970 loader，也不独立完成 BootROM 上传。可参照其 970 地址表与 XML 板级刷写流程。

### 1.3 kasnria001/KirinTool.ImageFlasher

- 仓库：https://github.com/kasnria001/KirinTool.ImageFlasher
- 元数据：C# 类库，5 stars，22KB；README 自述为 mashed-potatoes/Potato.ImageFlasher 的 fork。
- 内容：`ImageFlasher.cs` 实现 IDT 协议头/数据/尾帧与 inquiry 交互；**无任何镜像、无芯片地址表**。
- **判断**：纯协议组件，可复用其帧组织/CRC 思路；对 970 救砖无直接镜像或地址贡献。Kirin-Tool README 注明 kasnria001 提供过解密 xloader 素材。

### 1.4 mashed-potatoes/PotatoNV-crossplatform

- 仓库：https://github.com/mashed-potatoes/PotatoNV-crossplatform
- 元数据：Python，69 stars，最后推送 2023-12-29；AGPL-3.0 CLI。
- 内容：`usrlock/imageflasher.py` 按 `bootloaders/<chip>/manifest.xml` 驱动 IDT 上传；`main.py` 上传后经 fastboot 写 NVME USRKEY/WVLOCK。**仓库内不打包镜像**（bootloaders 为子模块）。
- **判断**：k970unlock Stage-1 上传器直接派生自它（per-file MIT 授权）；其官方 README 把 970 列为不兼容，指向付费工具。是协议祖先，不是 970 镜像来源。

### 1.5 96boards-hikey/tools-images-hikey970（hisi-idt）

- 仓库：https://github.com/96boards-hikey/tools-images-hikey970
- 本地脚本：`plan/k970unlock/hisi-idt.py`（Hikey970 开发板下载器，`--img1/--img2` 传 fastboot1/2）。
- **判断**：IDT 协议的最早祖先之一；仓库镜像为开发板 `sec_usb_xloader`/`fastboot` 系列，**不含手机 970 镜像或手机 RAM 地址**。仅协议参照。

### 1.6 关联仓库（主路直接相关，补充核查）

| 仓库 | 链接 | 核查结果 |
|---|---|---|
| nyvexis1/k970unlock | https://github.com/nyvexis1/k970unlock | MIT，源码 `k970unlock.py`（27.9KB）+ `libusb64.dll` + README/NOTICE/测试；**仓库不打包 loader 镜像**。发布：`v0.9.0` win64 包 `k970unlock-0.9.0-win64.zip`，sha256 `1cb26a8c9a7d05fa86a26a5ae46fce935263cfd51f893f5b742ca00c647d5527`。仅在 CLT-L29（P20 Pro）9.1.0.311 端到端验证；EMUI 10/12 记录被接受未验证；relock 路径从未实发。 |
| mashed-potatoes/HiSiBootloaders | https://github.com/mashed-potatoes/HiSiBootloaders | jsDelivr master 仅见 hisi620/620c/65x_a/65x_b/925/935/950/960，**未见 hisi970**。GitHub API 本次限流（remaining 0），子模块 pinned commit 与其他分支未核验。 |
| mashed-potatoes/PotatoNV（GUI，含 PotatoNV-next 子目录） | https://github.com/mashed-potatoes/PotatoNV | bootloaders 经 `.gitmodules` 挂 HiSiBootloaders 子模块；本地 `PotatoNV-next-v2.2.1-x86.zip` 全量条目仅 620/620c/65x_a/65x_b/950/960，**无 hisi970**。 |

- 本地包校验：现存 `k970unlock-0.9.0-win64.zip`（228,783 B）SHA256 = `5feb7c8ecb0ac561202cbee94ec261e3f17087e3137e07e37be937798deab1b8`，与 XDA 快照给出的发布值 `1cb26a8c9a7d05fa86a26a5ae46fce935263cfd51f893f5b742ca00c647d5527` **不一致**；落地前需从仓库 release 重新下载并复核哈希。
- k970unlock 要求的 970 镜像与哈希（GitHub README，与本地 `k970unlock.py` 一致）：

| 镜像 | SHA-1 | 地址 |
|---|---|---|
| `xloader.img` | `9b02bbc87743b18b4ed8f151959f11b9bea9dc0f` | `0x22000` |
| `uce.img` | `3654556fbb158a55fd1a221bd161939757311362` | `0x60049000` |
| `fastboot.img` | `c2968fc1e4f002978d9fd91ff9bff6844049da75` | `0x16800000` |

- 注意：必须用 `hisi970` 目录，**不是 `hisi970_V2`**（同地址不同构建，仅哈希能区分，工具按名拒绝 V2）；`nvme.img` 在目录里但 manifest 不列、工具忽略。
- 本地 `pnv/bootloaders/` 与上述 x86 压缩包均缺 `hisi970/`，这是主路落地前的待补项（见 §5）。

---

## 2. 其他免费工具 / 教程与论坛案例

### 2.1 "软件 testpoint" 原理（三处对照）

软件 testpoint 的目标：**不拆机短接，让设备进入 Factory mode（HUAWEI USB COM 1.0，`12D1:3609`）**。三方实现原理一致，但前提不同：

- **Sigma Plus（付费）**：https://sigmakey.com/en/supportedfeatures/help?phone_id=4842
  - 支持 710/65x/95x/810/820/960/**970**/980/985/990/990E/990 5G。
  - 步骤：① 准备与本机版本**完全一致或更高**的原机 UPDATE.APP（Android 10.0.1/10.1+ 用 SD_update 包）；② 设备进 Upgrade mode——Android 10 长按 VOL+ 电源键选 "Upgrade mode -> USB upgrade"，Android 9 及以下 VOL+VOL- 插 USB，**先拔 SD 卡**；③ 点 Software Testpoint ON，选 UPDATE.APP；④ 设备进入 Factory mode `12D1:3609`，再做 FRP/华为 ID/读写等；⑤ 服务完成后 Software Testpoint OFF 正常开机。若用了更高版本固件，之后需先 Enable Downgrade。
- **DC-Phoenix（付费）**：https://www.dc-unlocker.com/dcphoenix-load-and-temporarily-unlock-bootloader
  - Update by TP → "Load and temporarily unlock bootloader"，选匹配 CPU 的 bootloader，设备经 testpoint（硬件或软件）进 factory 口后上传 loader，进入临时解锁 fastboot（重启后解锁态消失）。
- **Kirin-Tool（免费源码，只读许可）**：`SoftwareTestpointService.cs`
  - 取本机（或更新）Base UPDATE.APP，USBUpdateApp 解出 XLOADER.img + header；`XloaderPatcher` patch xloader 与 header；改写 `list.txt` 只写到 XLOADER；经 DBAdapter 口（9600）刷入 patch 后的 xloader，把设备踢进类 testpoint 状态；退出时经 fastboot 刷回原 xloader。
  - 代码自带报错："Make sure you are using the Base UPDATE from the exact or newer firmware that your device is running."

**对本机的判断**：软件 testpoint 成立的前提是设备还能进 **Upgrade mode**（音量组合插线）。当前纯黑砖、只枚举 `12D1:3609`，是否还能触发 Upgrade mode 未验证；即使软件 testpoint 可用，Sigma/DC 这两路本身是付费工具，Kirin-Tool 实现又受只读许可约束。它不能替代主路的 BootROM 短接上传。

### 2.2 商业工具的"免费版"可行性核查

| 工具 | 链接 | 收费模式 | 970 免费可行性 |
|---|---|---|---|
| DC-Unlocker / DC-Phoenix | https://www.dc-unlocker.com/dc-phoenix ; https://www.dc-unlocker.com/buy/tutorials | Android 8+ 服务转 HCU 计时授权；DC-Phoenix 激活 +€29 起，HCU+DC Phoenix 激活 +€79；credit 包另购 | **无免费可用模式**。DC-Phoenix 可在锁定 bootloader/锁定 FRP 下 fastboot 写固件、按 testpoint 刷工厂镜像（DGTKS），但需登录授权账号。 |
| HCU Client | 经 DC-unlocker 商店/经销商 | 计时 license 账号 | 付费，无免费档。 |
| Octoplus Huawei | https://octoplusbox.com/pt/products/octoplus-huawei-tool-dongle/ ; https://octoplusbox.com/en/products/full-1-year-digital-license/ | 加密狗 $89；Full 年授权 $129；默认账号 `Default_user` 仅免 FRP/读写 Cert/改型号区/网络重置，且**仍需服务器 credit 账号** | 免费操作清单为 710/810/820/980/985/990/990 5G；970 不在免费列表；2018-03 后新安全机型除 testpoint 机型外不支持。 |
| Sigma Plus | https://sigmakey.com/en/supportedfeatures/help?phone_id=4842 | Sigma Plus 授权（付费） | 970 支持软件 testpoint/Load Fastboot/读写固件/证书修复，但功能绑定授权。 |
| ChimeraTool | https://chimeratool.com/en/models/40/Update+Firmware | 付费授权 | VCE-AL00 在列：Get Info / Load Factory Fastboot / 改型号区 / 改 OEMINFO；Read Cert 标 VCE-L22。付费。 |
| 华为 Multi-Download Tool（QPBLFBML01.exe） | getdroidtips 教程页引用 | 随固件/维修包分发的官方旧工具 | 输入工厂 XML 固件、空密码，Scan&Download 刷写；本身不带授权绕过，需先有工厂 XML 包，且设备需在 Fastboot/Download mode。 |

**结论**：970 没有公开免费的商业替代；免费档只覆盖更老/更新的部分芯片，970 不在内。

### 2.3 论坛成功案例与步骤梳理

- **XDA：[TOOL] k970unlock — free bootloader unlock for Kirin 970, no unlock code (testpoint required)**
  - 链接：XDA 华为 P20 Pro 版块，作者 nyvexis1，2026-12-15（搜索快照：`http://www.shturl.cc/528c92735bc17da1fb7e2cb112c07707`；仓库 https://github.com/nyvexis1/k970unlock ）
  - 要点：一台抽屉里的 P20 Pro；华为 2018 后停发解锁码，PotatoNV 不覆盖 970，其余都要钱。工具不伪造签名——解锁记录由片内硬件密钥签发；借华为工厂 loader 自带的合法写记录函数，把 loader 上传 RAM 让手机自己签自己的解锁；不写 flash，重启后 loader 消失。
  - 验证：CLT-L29 官方 9.1.0.311，解锁成功（开机警告 + `ro.boot.verifiedbootstate=orange`）。作者提示 EMUI 版本理论上不影响（写记录不启动本机固件），但 EMUI10/12 实机未测。
  - 帖子里有反例日志：`fastboot oem get-bootinfo` 仍报 locked、`ro.boot.flash.locked=1`（未成功案例）。
- **XDA：[BOOTLOADER UNLOCK] PERMANENT unlock for Kirin 710/710F/970/980 (updated guide)**，作者 iqinix
  - 快照：`http://www.shturl.cc/fa64d00f2307312a6ec8508f8104b084`
  - 自述 "absolutely NO PAID TOOLS"，支持 EMUI 9.1.0.XXX 及以下；需拆机短接主板 testpoint。已知问题：非 OEM 屏下降级可能触屏失效/不开机；部分 HMTP 线对 Kirin-Tool 兼容性差；ART/ARTH、EVR-L/AL 机型解锁前先刷板级软件。
  - 注：XDA 页面直连被墙，web_fetch 取不到正文，步骤细节以快照为准。
- **williamyang98 硬件 testpoint 页（Honor Play，970）**：https://williamyang98.github.io/honor-play-testpoint.html
  - 2021 年语境："Software methods do not work since it uses a Kirin 970… Unfortunately the Kirin 970 does not work with free tools like PotatoNV. Only paid alternatives like HCU unlocker work with this processor." 与 k970unlock 出现前的旧结论一致；k970unlock 是 2026 年新出现的免费尝试。
- **XDA Hard-Brick Infos（970 砖机流程，page 18）**：拆机短接 testpoint 接地 → 枚举 USBSER → 装 DC handset 驱动 → DC-Phoenix 经 testpoint 刷 bootloader（可多试几个 kirin970 bootloader）拿到临时解锁 fastboot → 用 UPDATE.APP 解出的 xloader/fastboot 等镜像 fastboot 刷回 → 必要时 DC Phoenix 刷板级固件，最后 HCU 修 IMEI/基带。
- **getdroidtips nova 4 testpoint 页**：https://www.getdroidtips.com/huawei-nova-4-vce-al00-vce-tl00-firmware/ （含 VCE-AL00/TL00 testpoint 与 Sigma 软件 testpoint 流程）。
- **coolapk 深刷教程**（950/955/960/970 等）：拆机短接 + 华为线刷工具；属付费/破解工具路线，仅作背景。
- **ChimeraTool 支持清单**：VCE-AL00 已列 Load Factory Fastboot（付费）。
- **Martview / Hydra Main Tool v1.0.1.28**：https://www.martview-forum.com/threads/hydra-main-tool-v1-0-1-28-09-04-2021-huawei-full-service-free.43588/ 。Hisilicon 分区管理器分两路：Fastboot 路（需 BL 已解锁/临时解锁/工厂 fastboot）与 Factory Mode/USB1 路；USB1 路当时标注支持 710/980，**未列 970**；Hydra 服务器付费。
- **UnlockTool（gsmclinic 汇总）**：https://gsmclinic.com/unlocktool-setup/ 。Unbrick Testpoint USB1.0 清单含 970；FRP/移除华为 ID 经 testpoint USB1 也含 970；付费工具，服务经服务器。
- **东海维修论坛 nova 4 短接图**：https://www.donghairom.com/forum.php?mod=forumdisplay&fid=35&filter=heat&orderby=heats&mobile=2&page=2 。VCE-AL00/TL00 进 USB1.0 教程 + 点位图解（麒麟 970），拆机短接点位可作物理参照；论坛帖需站内查看。
- **Passware Kirin test-point gallery**：https://support.passware.com/hc/en-us/articles/360055226694-Huawei-Kirin-test-point-gallery 。各 Kirin 机型 BROM testpoint 照片汇总（页面展示 990 系列，970 机型以站内列表为准）。
- **4pda / gsmforum**：本次检索未取到 970 USB COM 1.0 免费救砖的独立成功帖；可见 970 案例均挂在付费工具（Sigma/DC/Octoplus/UnlockTool/Hydra）生态内。

**论坛侧小结**：970 公开免费成功案例目前只有 k970unlock（CLT-L29 一台实证）；其余 "USB1.0 救砖" 记录全部依赖付费授权工具或服务器。

---

## 3. 固件来源（VCE-AL00 / Venice）

### 3.1 官方渠道现状

- **HiSuite 系统修复**：要求设备能进 fastboot/recovery；纯黑砖无法触发。https://consumer.huawei.com/cn/support/
- **eRecovery**（开机音量+ 选 "下载最新版本并恢复"）：需可进 recovery，黑砖不可用。
- **Firmware Finder（Team MT）**：在线数据库 2026 年已停用，工具无法按设计检索。https://techbii.com/huawei-firmware-finder-find-flash-tool/
- **官方更新服务器路径模式**（历史）：`update.hicloud.com:8180/TDS/data/files/p3/s15/GXXX/gXXX/vXXXX/f1/full/<file>`，需按版本号拼路径；公开直链已基本失效。
- **EOS 公告**：EMUI 9.1.X、EMUI 10.X 已于 2025-05-28 停止技术支持。https://consumer.huawei.com/cn/support/content/zh-cn15990457/

### 3.2 可访问镜像清单（仅列来源/版本/大小，未下载）

> 本机为 VCE-AL00 国行 C00；**VCE-TL00 / VCE-L22 为不同型号，不可互刷**。第三方包务必核对定制区 `C00` 与版本号，下载后校验 MD5/SHA。

| 版本号 | 型号/区域 | 大小 | 来源 | 链接 | 备注 |
|---|---|---|---|---|---|
| 9.0.1.153(C00E151R2P2) | VCE-AL00 国行 | 4.1 GB | AndroidFileHost | https://androidfilehost.com/?fid=4349826312261804057 | MD5 `2a370bdfdc60e0f990f79889f3b4d7b8`，2020-05-10；包加密，密码见 https://wp.me/p7Wwfn-4yH |
| 9.1.0.238 | VCE-AL00 / TL00 | 3 GB | GetDroidTips | https://www.getdroidtips.com/huawei-nova-4-vce-al00-vce-tl00-firmware/ | 下载按钮跳转第三方；页面标 EMUI 9.1 / Kirin 970 |
| 9.0.1.182(C00E180R2P2) | Venice-AL00B 国行 | — | ONFIX | https://onfix.cn/rom?bid=6&mid=4073 | EMUI 9.0.1，9.0.0_r3 |
| 10.0.0.157(C00E31R2P4) | VCE-AL00 国行 | 4.73 GB | 九条鱼 iotrom | https://www.iotrom.com/5788.html | 文件名 `Venice-AL00B 10.0.0.157(C00E31R2P4)_Firmware_EMUI10.0.0_05015LXA.zip` |
| 10.0.0.160(C00E32R2P4) | VCE-AL00 国行 | — | 东海维修论坛 | https://www.donghairom.com/forum.php?fid=5&filter=digest&mobile=2&mod=forumdisplay&page=3 | 论坛帖，需站内下载 |
| 10.0.0.166(C00E34R2P4) | VCE-AL00 国行（标准版 20MP） | 4.76 / 4.77 GB | Firmware Drive | https://firmwaredrive.com/index.php?a=downloads&b=file&id=33896 | EMUI10.0.0，2023-03-27 |
| 10.0.0.166(C00E34R2P4) | 同上 | 4.77 GB | FlashGuideHub | https://flashguidehub.com/device/huawei-nova-4/ | 聚合镜像 |
| 10.0.0.167(C00E35R2P4) | Venice-AL00B 国行（高配 48MP） | 4.76 / 4.77 GB | Firmware Drive | https://firmwaredrive.com/index.php?a=downloads&b=file&id=30638 | 2023-02-03 |
| 10.0.0.167(C00E35R2P4) | 同上 | 4.77 GB | FlashGuideHub / iotrom | https://flashguidehub.com/device/huawei-nova-4/ ; https://www.iotrom.com/all?c=3&c2=492&o=download&v=fee | 聚合镜像 |
| 102.0.0.215(C00E205R2P7) | VCE-AL00 国行 | 5.24 GB | Firmware Drive | https://firmwaredrive.com/index.php?a=downloads&b=file&id=100765 | HarmonyOS 2.0.0，2025-05-14 |
| 102.0.0.268(C00E230R2P7) | VCE-AL00 国行 | 5.35 GB | Firmware Drive | https://firmwaredrive.com/index.php?a=downloads&b=file&id=101168 | HarmonyOS 2.0.0，2025-05-19 |
| 10.0.0.177(C636E3R4P4) | VCE-L22 全球版 | 4.48 GB | FlashGuideHub | https://flashguidehub.com/device/huawei-nova-4/ | **海外版，本机不可刷** |
| 9.0.1.158(C185E1R1P1) | Venice-L22B 中东非 | 3.63 GB | FlashGuideHub | https://flashguidehub.com/device/huawei-nova-4/ | **海外版，本机不可刷** |
| 102.0.0.215(C01E205R2P7) | VCE-TL00 | 5.43 GB | Firmware Drive | https://firmwaredrive.com/index.php?a=downloads&b=file&id=100766 | **TL00 型号，本机不可刷** |

- 版本背景（供选包参考）：nova 4 国行 EMUI10 序列 10.0.0.157/160/165/166/167；HarmonyOS 2.0.0 序列 215/216/230/268（216 为 2021-12 补丁，230 为 2022-03，268 为 2022-07）。
- 本地此前已查：`D:\下载`、`D:\迅雷下载`、`D:\桌面` 均无 `UPDATE.APP`。

### 3.3 UPDATE.APP 拆包与所需分区文件

- **拆包工具**：
  - **Huawei Update Extractor**（worstenbrood，Windows，.NET）v0.9.9.5：XDA 帖 `http://www.shturl.cc/1417d83cbd2c20dbfb3b79074299429d`；Settings 里先取消 "Verify header checksum"，选中 `UPDATE.APP` 后右键 Extract Selected。
  - **SplitUpdate**（perl，Linux/Mac）；教程：`http://www.shturl.cc/824abf34b9b34ad1bca10093cf771122`。
  - **HuaweiFirmwareExtractor**（Python，toolkit README 引用；本次 API 限流未直连核验仓库）。
- **常见分区镜像**（拆包后按机型 manifest 为准）：`xloader`、`uce`、`fastboot`、`kernel`/`ramdisk`、`recovery_ramdisk`、`boot`、`system`、`vendor`、`cust`、`modem`/`firmware`、`nvme`、`oeminfo`、`dts`、`misc` 等。
- **固件包结构**（Sigma 手册口径）：SD Upgrade 通常 3 个压缩包，每个含 `UPDATE.app` + `PTABLE.app`；UFS 机型共 6 个文件；定制区必须与本机一致，版本可低不可高（降级需先 Enable Downgrade）。
- **判断**：主路只需要解出**用户态可刷分区**（boot/kernel/ramdisk/system/vendor/cust 等）做解锁后恢复；`xloader/uce/fastboot/oeminfo` 不在 fastboot 直刷范围内（见 §3.4）。

### 3.4 fastboot 阶段：命令类型与 fastboot.exe 可用性

- **两段 fastboot 要分清**：
  1. **工厂 loader fastboot**（RAM 临时态，`18D1:D00D`）：IDT 上传链路结束后由 loader 暴露，讲 plain fastboot 协议。k970unlock 内置 raw client 用到的命令：`getvar:product`、`getvar:storage:<part>`、`oem write@<ADDR>@<VAL>`（原始 32 位 RAM 写）、`oem read@<A>@<B>`（调函数指针表 handler）。标准 `fastboot.exe` 协议兼容可通信，但分区写/擦除受 loader 与锁状态闸门限制。
  2. **本机 bootloader 的正常 fastboot**（解锁后重启进入）：可用标准 `fastboot.exe` 刷用户态分区，命令形如 `fastboot flash boot boot.img`、`fastboot flash system system.img` 等；解锁未完成前，锁定机型的 `flash/erase/oem unlock` 会被拒。
- **硬砖红线**（k970unlock README 明确）：**永远不要用 `fastboot flash` 刷 `xloader`、`uce`、`fastboot` 分区**，那是硬砖；该工具自身不刷任何 flash。
- **全量正规恢复路径**：解锁后优先走 Upgrade mode（VOL+VOL- 插线）或 SD/OTG dload 强刷完整包；普通 fastboot 只刷用户态分区。板级 XML 全量刷写在付费工具（Sigma/DC-Phoenix/Octoplus/Chimera）里完成。
- **驱动备注**：工厂 fastboot 阶段走 libusb 原生 USB；若 `18D1:D00D` 在设备管理器可见但工具看不到，需用 Zadig 绑 WinUSB（用完在设备管理器回滚）；BootROM 串口阶段关闭硬件流控（RTS/CTS）。

---

## 4. 风险与前提

1. **解锁状态未知且无法离线查询**：黑砖没有 fastboot/ADB，`fastboot oem get-bootinfo`、`ro.boot.flash.locked` 都读不到。主路 loader 写的是 OEMINFO item `0x5d`（HMAC 解锁记录，片内硬件密钥签发，不可离线伪造）；写之前无法确认当前锁态。
2. **锁定机型普通 fastboot 闸门**：未解锁时 `flash/erase/oem unlock` 在 bootloader 侧被拒；工厂 loader fastboot 的 `oem write@/read@` 是 RAM 原语，不等于开放分区刷写。
3. **970 无纯软件进 BootROM 路径**：k970unlock 作者穷举后确认无软件-only 方式；当前设备未拆机，短接 testpoint 是主路前提（与现状冲突，需拆机操作）。Sigma/DC 软件 testpoint 要求先能进 Upgrade mode，纯黑砖不一定可达。
4. **固件匹配风险**：型号（AL00/TL00/L22）、定制区（C00）、版本必须匹配；跨型号/跨区刷写、乱刷 oeminfo 会导致变砖或基带异常。降级需先处理版本校验（Enable Downgrade）。
5. **上传中断风险**：IDT 上传阶段中途中断会楔死芯片，需重新断电、重新短接；上传期工具屏蔽 Ctrl-C。
6. **解锁后果**：解锁后每次开机显示解锁警告屏（永久）；参考机未 wipe，但平台正常解锁流程会恢复出厂，数据不可恢复，需先备份并把备份移出手机。
7. **基带/IMEI**：970 证书与安全数据修复在付费工具范畴；若解锁/刷机后 IMEI 或基带异常，免费手段有限。
8. **工具成熟度**：k970unlock 仅一台 CLT-L29 9.1.0.311 实证，工具自身未端到端跑过真机；EMUI 10/12 记录被接受未验证；relock 路径从未实发（需 `--force-relock`）。
9. **许可边界**：Kirin-Tool 为只读参考许可，其代码/镜像不得直接搬进主路工具或再分发；开源参照仅限 PotatoNV-crossplatform（per-file MIT）、96boards hisi-idt、k970unlock（MIT）等授权清晰的部分。

---

## 5. 待办 / 本地缺口

1. **补齐 970 loader 目录**：本机缺 `bootloaders/hisi970/`（xloader.img/uce.img/fastboot.img/manifest.xml，含 `nvme.img`）。需在 GitHub API 限额恢复后核验：
   - `mashed-potatoes/PotatoNV-next` 其余发布资产（x64 包等）是否含 `hisi970/`；
   - `mashed-potatoes/HiSiBootloaders` 子模块在 PotatoNV 仓库 pinned commit 上是否有 `hisi970/`（master 未见）；
   - 到位后用 `k970unlock.py --check` 对三张镜像 SHA-1 闸门核验（xloader `9b02bbc8…`、uce `3654556f…`、fastboot `c2968fc1…`），确认是 `hisi970` 而非 `hisi970_V2`。
2. **固件预选**：若主路成功解锁恢复，建议先备一个同型号国行 EMUI10（10.0.0.166 或 167）完整 dload 包做 Upgrade/SD 强刷兜底；HarmonyOS 包体积更大、跨版本链路更长，先不优先。
3. **XDA iqinix 永久解锁指南**正文未取到（页面被墙/快照有限），如需其 970 步骤细节，换网络环境再抓一次。
4. 付费工具价格与支持清单以各官网为准（本报告价格为 2026-12-19 快照）。

---

## 附：主要引用链接

- k970unlock 仓库：https://github.com/nyvexis1/k970unlock
- Kirin-Tool：https://github.com/kethily-daniel/Kirin-Tool
- huawei_kirin_toolkit：https://github.com/FrgfA4ftfzTdfyyyr5f6tESD3/huawei_kirin_toolkit
- KirinTool.ImageFlasher：https://github.com/kasnria001/KirinTool.ImageFlasher
- PotatoNV-crossplatform：https://github.com/mashed-potatoes/PotatoNV-crossplatform
- PotatoNV（GUI / PotatoNV-next）：https://github.com/mashed-potatoes/PotatoNV
- HiSiBootloaders：https://github.com/mashed-potatoes/HiSiBootloaders
- 96boards Hikey970：https://github.com/96boards-hikey/tools-images-hikey970
- Sigma Plus 970 手册：https://sigmakey.com/en/supportedfeatures/help?phone_id=4842
- DC-Phoenix 临时解锁：https://www.dc-unlocker.com/dcphoenix-load-and-temporarily-unlock-bootloader
- DC-Phoenix 总览：https://www.dc-unlocker.com/dc-phoenix
- Octoplus Huawei 加密狗：https://octoplusbox.com/pt/products/octoplus-huawei-tool-dongle/
- Octoplus Full 年授权：https://octoplusbox.com/en/products/full-1-year-digital-license/
- ChimeraTool 支持清单：https://chimeratool.com/en/models/40/Update+Firmware
- Firmware Drive VCE-AL00 目录：https://firmwaredrive.com/index.php?a=downloads&b=folder&id=14605
- FlashGuideHub nova 4 固件：https://flashguidehub.com/device/huawei-nova-4/
- AFH VCE-AL00 9.0.1.153：https://androidfilehost.com/?fid=4349826312261804057
- GetDroidTips nova 4 固件：https://www.getdroidtips.com/huawei-nova-4-vce-al00-vce-tl00-firmware/
- ONFIX VCE-AL00：https://onfix.cn/rom?bid=6&mid=4073
- iotrom 10.0.0.157：https://www.iotrom.com/5788.html
- Honor Play 970 testpoint（旧结论）：https://williamyang98.github.io/honor-play-testpoint.html
- Huawei EOS 公告：https://consumer.huawei.com/cn/support/content/zh-cn15990457/
- Firmware Finder 现状（2026）：https://techbii.com/huawei-firmware-finder-find-flash-tool/
- Huawei Update Extractor XDA 帖：http://www.shturl.cc/1417d83cbd2c20dbfb3b79074299429d
- Martview Hydra Main Tool：https://www.martview-forum.com/threads/hydra-main-tool-v1-0-1-28-09-04-2021-huawei-full-service-free.43588/
- UnlockTool 汇总（gsmclinic）：https://gsmclinic.com/unlocktool-setup/
- 东海论坛 nova 4 短接图：https://www.donghairom.com/forum.php?mod=forumdisplay&fid=35&filter=heat&orderby=heats&mobile=2&page=2
- Passware Kirin testpoint gallery：https://support.passware.com/hc/en-us/articles/360055226694-Huawei-Kirin-test-point-gallery
