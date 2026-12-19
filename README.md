# 华为 nova 4（VCE-AL00 / Kirin 970）黑砖自救实录

一次针对 **华为 nova 4（VCE-AL00，Kirin 970 / hi3660，C00）黑砖** 的自救尝试：黑屏、插电红灯常亮、无 fastboot / eRecovery，插线只枚举 `12D1:3609`（`HUAWEI USB COM 1.0`）。目标是在**不写手机任何字节**的前提下，把华为签名的 factory loader（xloader → uce → fastboot）传进 RAM，进入工厂 fastboot（`18D1:D00D`），再刷官方固件。

**最终结果：没有救活，也没有写过手机。** 设备在 IDT 上传阶段对标准 HEAD 帧一律回 `0x55`（NACK）；换宿主机 WinUSB 直连、按驱动逆向补发 vendor 探针后仍 STALL；回到客户机后写帧变成超时。已止损收手。整个过程留下的脚本、核验记录、逆向/调研报告在这里，供同样卡在这一步的人对照。

> 仓库只放**文本和自写脚本**。华为签名 loader 镜像、第三方工程整包、驱动、ISO、安装包等一律不进仓库（详见「参考与致谢」）。

## 设备与现场

| 项 | 值 |
|---|---|
| 机型 | HUAWEI nova 4，入网型号 VCE-AL00（Venice），Kirin 970（hi3660），C00 |
| 症状 | 黑屏、插电红灯常亮；无 fastboot / eRecovery；未拆机、无摔落进水刷机史 |
| USB 枚举 | `12D1:3609` — `HUAWEI USB COM 1.0`（HISILICON，FullSpeed） |
| 设备实例 | 宿主机 `USB\VID_12D1&PID_3609\5&26DB06CC&0&13`；客户机 `USB\VID_12D1&PID_3609\5&18F54CB7&0&1` |
| 目标设备接口 | bootloader 解锁 / 工厂 loader 上传 / 官方 UPDATE.APP 刷回 |

## 实测结果（按时间）

### 1) 猎人华为单机破解版 2022（A 路线）— 失败

- 4 个 loader 变体（64\7、64\10、32\7、32\8）在 Win11 上全部 `Process terminated!`，主界面从未出现。
- 按提示改在 Win7 x64 虚拟机里跑：主界面 `MRT HW Flash Tool` 正常打开，`USB COM 1.0` 页可选 `hisi_970` + `COM3`。
- 点 START 共 5 次（含软件拔插、用户物理拔插、Port=COM3/Auto）：每次都是 `Write Boot1` → **`Send Flash order fail!!!`**，进度 0%。
- 全程没有点过任何写底层按钮。`hw_flasher.exe` VirusTotal 24/72 报毒、Defender 对包内 5 个文件报毒（详见 `docs/hw_flasher_VT核验记录.md`）。

### 2) IDT v2.0.0.9 原版（B 路线）— 缺 Board Software

- 官方海思 IDT 工具能识别 `HUAWEI USB COM 1.0`，但必须先加载 Board Software 的 XML；免费渠道没找到 VCE-AL00 的板包，付费源（iotrom，10 鱼鳞）未充值、未运行。

### 3) Win7 x64 虚拟机 + USB 直通 — 能进 COM3，但帧全 0x55

- VirtualBox 7.2.24 + Win7 x64 VM（`Win7-Huawei`，OHCI+EHCI、xHCI off、2 CPU / 2048MB），USB 过滤器 `12d1:3609`；客户机装 `hw_usbvcom` 驱动后出现 `HUAWEI USB COM 1.0 (COM3)`。
- COM3 115200 8N1 发标准 IDT HEAD 帧 `FE 00 FF 01 00022000 00022000 85CD`（应回 `0xAA`）：**全部回 `0x55`**。
- 已穷举：CRC 错→静默；type 0..255 全扫；addr 改 0x1000；len 改 0x400；start 帧；不拉 DTR/RTS；物理拔插后仍 0x55（约 8 ms）。
- 协议精读结论：帧布局与 CRC 算术都对，`0x55` 不能归因于算错；见 `docs/protocol_review.md`。

### 4) 宿主机 Win11 直连 — hw_usbvcom 超时、WinUSB STALL

- 原厂 `hw_usbvcom` 2.0.5.0（oem304.inf）：COM3 `WriteFile` 全部超时（实为驱动 `CM_PROB_DRIVER_FAILED_LOAD`，HVCI 拦截，关 HVCI 重启后才可用）。
- Zadig 2.9 改绑 WinUSB（oem328.inf，libwdi，GUID `{5C580B2C-A469-4BD1-9691-8C8B644F17F4}`）：`CreateFile` / `WinUsb_Initialize` / `ResetPipe` OK，但 CDC 控制请求 STALL、`WinUsb_WritePipe(0x01,14B)` pending 超时 written=0、`ReadPipe(0x81)` 超时；pyusb `set_configuration/claim_interface` 返回 NOT_SUPPORTED。
- 按 `hw_usbvcom.sys` 逆向结论补发 vendor IN 探针（`0xC0/0xFE wValue=0 wIndex=0 wLength=4` 期望 `42 54 53 54`；`0xC0/0x81 wValue=1 wIndex=接口号 wLength=1` 期望 `01`）：**两条都 STALL (err31)**。宿主机 WinUSB 路走完。

### 5) 回 VM 后 — 写超时，止损

- `VBoxManage usbattach` 交还 VM 后，客户机写 HEAD 帧变成 **Write 超时（约 3–5 s）**，不再回 0x55；GC 释放串口句柄、物理拔插（重新枚举、VBox 重新 Captured、COM3 仍在）后仍超时。
- 判读：设备疑似被半截传输楔住；USB 拔插不给 SoC 断电，需拆机断电/重短接或送修。**选择收手**，不再碰手机。

完整细节见 `docs/`（时间线：`docs/00-当前状态总览.md` → `docs/run_log.md` → `docs/05-后续实测-0x55与WinUSB.md`）。

## 目录结构

```
huawei-usb-com1/
├─ README.md                     ← 本文件
├─ LICENSE                       ← 本仓库自撰文档与脚本的许可（MIT）
├─ .gitignore
├─ docs/
│  ├─ 00-当前状态总览.md          ← 阶段 1 状态总览（A 路线 / B 路线）
│  ├─ B_IDT核验记录.md            ← IDT 原版工具核验
│  ├─ hw_flasher_VT核验记录.md    ← 猎人包 hw_flasher.exe 的哈希/杀毒核验
│  ├─ vm_plan_README.md          ← Win7 虚拟机方案脚本说明
│  ├─ WIN7_VM_PLAN.md            ← 虚拟机方案（安装参数、USB 直通、风险与回退）
│  ├─ run_log.md                 ← Win7 VM 实跑记录（含点 START 5 次失败实况）
│  ├─ protocol_review.md         ← IDT 协议源码精读与 0x55 排错方案
│  ├─ alt_route_research.md      ← 免费备选路线与固件来源调研
│  ├─ 05-后续实测-0x55与WinUSB.md ← 本文补记：0x55 → WinUSB → vendor 探针 → 写超时
│  ├─ loader_search_REPORT.md    ← Kirin 970 factory loader 三件套检索与校验
│  ├─ unzip_970_REPORT.md        ← 猎人包 HISI_970.zip 解包尝试与镜像核对
│  └─ mma/                       ← 5 份只读分析报告（多智能体并行）
│     ├─ A_hw_usbvcom_analysis.md   ← hw_usbvcom.sys 静态逆向
│     ├─ B_protocol_analysis.md     ← IDT 协议层根因分析
│     ├─ C_open_impl_research.md    ← 公开实现调研
│     ├─ D_next_steps_eval.md       ← 路线评估
│     └─ E_engineer_vm_diff.md      ← VM 工程差异
└─ scripts/
   ├─ host/                      ← 宿主机侧：WinUSB 探测、HCI 关闭、驱动安装
   │  ├─ usb_probe.py            ← pyusb 探测 12D1:3609
   │  ├─ usb_winusb.py           ← ctypes WinUSB 基础读写
   │  ├─ usb_winusb_init.py      ← WinUSB 初始化/接口查询
   │  ├─ usb_winusb_probes.py    ← vendor IN 探针 + HEAD 帧（0xC0/0xFE、0xC0/0x81）
   │  ├─ mkframe.py / mkframe2.py ← 构造 IDT 帧（HEAD/start）
   │  ├─ pwbrute.py / pwbrute2.py ← 猎人 zip 密码字典尝试
   │  ├─ hvci_off.ps1 / hvci_off_reboot.ps1 ← 关闭 HVCI（内存完整性）并重启
   │  └─ install_hw_usbvcom.ps1   ← 安装 hw_usbvcom 驱动
   ├─ vm/                        ← VirtualBox / Win7 VM 搭建脚本
   │  ├─ install_vbox_elevated.ps1 ← 静默装 VirtualBox + 扩展包（提权）
   │  ├─ finish_vbox_install.ps1   ← 安装收尾
   │  ├─ create_win7_vm.ps1        ← 创建 Win7-Huawei VM
   │  ├─ attach_usb_passthrough.ps1 ← 加 USB 直通过滤器（12d1:3609 / 18d1:d00d）
   │  └─ make_driver_iso.ps1       ← 打包驱动 ISO / 工具 ISO
   ├─ guest/                     ← 客机通道（宿主机监听 4599/4600 + 客机 agent）
   │  ├─ guest_channel.ps1       ← 宿主机 TCP 4599 收客机回传文本
   │  ├─ guest_http.ps1          ← 宿主机 HTTP 4600 托管 act.txt（指令队列）
   │  ├─ agent.ps1 / admin.ps1 / p.ps1 / disp.ps1 / dump.ps1 / max.ps1 / size.ps1
   │  └─ elev_loop.ps1 / step.ps1 ← 客机提权/步骤辅助
   ├─ loader_search/             ← loader 检索子任务脚本（哈希核对、层分析、ktl 结构分析）
   └─ unzip_970/                 ← HISI_970.zip 解包分析脚本（结构检查、字典、PE 扫描）
```

## 脚本用途速查

| 位置 | 脚本 | 说明 |
|---|---|---|
| host | `usb_winusb_probes.py` | 已实跑。WinUSB 下先发 vendor IN 探针 `0xC0/0xFE` 与 `0xC0/0x81`，任一应答则继续发 HEAD 帧。实测两探针均 STALL。 |
| host | `usb_winusb.py` / `usb_winusb_init.py` | WinUSB 打开、管道策略、控制请求的 ctypes 封装（探索用）。 |
| host | `usb_probe.py` | pyusb 侧探测（`set_configuration/claim_interface` → NOT_SUPPORTED）。 |
| host | `mkframe.py` / `mkframe2.py` | 构造 IDT 帧字节（14 字节 HEAD 及变体）。 |
| host | `hvci_off.ps1` / `hvci_off_reboot.ps1` | 把 HVCI `Enabled` 置 0 并重启（当时为让 hw_usbvcom 加载）。 |
| host | `install_hw_usbvcom.ps1` | pnputil 安装 `hw_usbvcom.inf`。 |
| vm | `install_vbox_elevated.ps1` … `make_driver_iso.ps1` | 建 VirtualBox Win7 VM、USB 直通、打驱动/工具 ISO 的一整套。 |
| guest | `guest_channel.ps1` / `guest_http.ps1` / `agent.ps1` … | 宿主机 TCP 4599 + HTTP 4600 与客机内 agent 的"指令-回传"通道（原样保留，仅用于当时自动化）。 |
| loader_search | `check_sha1.py` / `layers.py` / `analyze_ktl.py` | loader 三件套 SHA-1 核对、包层分析、ktl 结构分析。 |
| unzip_970 | `inspect_zips.py` / `pe_scan.py` / `strings_dump.py` / `make_dict.py` 等 | 对加密的 `HISI_970.zip` 只读结构分析与字典尝试。 |

> 未收录：`decrypt_ktl.py`（含第三方工程内嵌的密钥常量，且派生自"只读参考许可"的源码）—— 见下节。

## 复现步骤（如果你也卡在同样一步）

> ⚠️ 以下步骤包含关闭安全特性、装第三方驱动、在 VM 里跑报毒破解工具等高风险操作，**只为完整记录，不建议照做**；至少要在你明确知道后果的机器上做。

1. 准备：Win7 x64 ISO（自备）、VirtualBox 7.x 主程序 + 扩展包、`hw_usbvcom` 驱动包（华为官方 asc_driver_handset 提取）。
2. 关 HVCI（`scripts/host/hvci_off.ps1`，重启），否则 `hw_usbvcom.sys` 报 `CM_PROB_DRIVER_FAILED_LOAD`。
3. `scripts/vm/make_driver_iso.ps1` → `install_vbox_elevated.ps1` → `create_win7_vm.ps1`（OHCI+EHCI、xHCI off、**内存 2048MB**——≥2068MB 时 Win7 USB 会 Code 43）→ `attach_usb_passthrough.ps1`。
4. 客户机内装 `hw_usbvcom` → 出现 `HUAWEI USB COM 1.0 (COM3)`。
5. 用 `mkframe.py` 构造 HEAD 帧发到 COM3（115200 8N1）：得到 `0x55` 则与本次结果相同。
6. 若宿主用 Zadig 改绑 WinUSB：跑 `usb_winusb_probes.py`；两条 vendor 探针均 STALL 说明此路不通。
7. 止损：拆机断电 / 重新短接，或送修。
8. 事后必须复原（本次已做）：开回 HVCI、删 Defender 排除、卸 VirtualBox + VM + ISO、还原驱动、删临时文件。

## 失败记录一览（血泪清单）

| 尝试 | 结果 |
|---|---|
| 猎人破解版 Win11 4 变体 | 全部 `Process terminated!` |
| 猎人破解版 Win7 VM 点 START ×5 | 全部 `Write Boot1` → `Send flash order fail!!!` |
| IDT 原版 v2.0.0.9 | 缺 VCE-AL00 Board Software XML，未运行 |
| Win7 VM COM3 发 HEAD 帧 | 全 `0x55`（NACK）；CRC 错→静默；type 0–255/改地址/改长度/start/不拉 DTR/RTS 全试过 |
| 宿主机 hw_usbvcom COM3 WriteFile | 超时（驱动 `CM_PROB_DRIVER_FAILED_LOAD`，关 HVCI 才可用） |
| 宿主机 WinUSB 控制请求 | STALL；WritePipe 超时；ReadPipe 超时；pyusb claim NOT_SUPPORTED |
| WinUSB vendor IN 探针 `0xC0/0xFE`、`0xC0/0x81` | 均 STALL (err31) |
| 回 VM 再发 HEAD | 写超时 3–5 s；物理拔插后仍超时 |
| 找 970 factory loader 三件套 | 只在第三方解锁包里有；官方 PotatoNV/HiSiBootloaders 不含 970；Kirin-Tool 的 ktl 解密出第三变体 |
| HISI_970.zip 密码 | 离线字典 + 短数字爆破均未命中 |

## 风险与免责声明

- 本项目仅为**个人记录**，不构成任何刷机/维修建议。照做可能导致设备彻底不可恢复、数据丢失、电脑被杀毒软件误报或安全设置被削弱。
- 全程**未向手机写入任何字节**；所有尝试止于只读探测或 RAM 上传前的一帧探针。
- 文中提到的破解工具（猎人包等）**不在本仓库内**，请勿向他人索取或分发；其报毒与版权风险自负。
- 本仓库文本与自写脚本按 MIT 许可（见 `LICENSE`）；其中引用的第三方名称、链接与项目归各自作者所有。

## 参考与致谢（仅引用，未收录代码/二进制）

| 项目 | 链接 | 许可 / 说明 | 本仓库如何使用 |
|---|---|---|---|
| k970unlock | https://github.com/nyvexis1/k970unlock | MIT（整体）/ 其中 `libusb64.dll` 为 LGPL | 本次最主要的协议参照（0.9.0）：Stage 1 帧格式、CRC、重试与流控结论；**未收录其源码或 dll** |
| 96boards-hikey/tools-images-hikey970 | https://github.com/96boards-hikey/tools-images-hikey970 | 未声明许可（仅链接引用） | `hisi-idt.py` 是 IDT 帧格式的祖先，hi3660 开发板下载脚本；**未收录代码** |
| PotatoNV-crossplatform | https://github.com/kitsuned/PotatoNV-crossplatform（原 mashed-potatoes） | 仓库 AGPL-3.0；`usrlock/imageflasher.py` 逐文件 MIT | 协议核对来源；**未收录其代码**（MIT 的 `imageflasher.py` 单文件带版权头可另行合法获取） |
| PotatoNV / HiSiBootloaders | https://github.com/kitsuned/PotatoNV ；https://github.com/mashed-potatoes/HiSiBootloaders | GPL-3.0；bootloader 镜像归华为所有 | 对照用：README 明写 970 不兼容、且不含 hisi970 镜像 |
| werasik2aa/UnlockedHuaweiBootloader | https://github.com/werasik2aa/UnlockedHuaweiBootloader | 无 LICENSE；镜像版权归华为 | 本次 hisi970 factory loader 三件套实际来源（SHA-1 命中）；**未收录镜像** |
| werasik2aa/Huawei-Unlock-Tool | https://github.com/werasik2aa/Huawei-Unlock-Tool | GPL-3.0 名义（含 AGPL/QCOM 混编） | 仅调研参照 |
| kethily-daniel/Kirin-Tool | https://github.com/kethily-daniel/Kirin-Tool | "Read-Only Reference License"，**非开源、禁再分发** | 仅作调研（其 ktl 解密结果为第三变体）；**未收录其源码/镜像/解密脚本** |
| penn5/hisi-idt | https://github.com/penn5/hisi-idt | 未声明许可 | 仅调研参照 |
| HUAWEI UpdateAPP 解包工具 | worstenbrood/HuaweiUpdateLibrary 等 | 未声明许可 | 仅调研参照 |

**本仓库明确不包含（也请勿提交）**：华为签名 loader 镜像（xloader/uce/fastboot/nvme）、Kirin-Tool 源码与 ktl 解密件、UnlockedHuaweiBootloader 等第三方整包、`hw_usbvcom` 驱动包、HiSuite、Win7 ISO、VirtualBox 安装包、猎人破解包与 `hw_flasher` 等报毒文件。

## 许可

本仓库自撰文档与脚本：**MIT**，见 [`LICENSE`](LICENSE)。