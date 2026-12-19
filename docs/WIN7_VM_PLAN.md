# Win7 x64 虚拟机 + USB 直通 跑猎人 hw_flasher —— 执行方案

整理时间：2026-12-18
目标：在 Windows 11 主机上用 VirtualBox 7 建一台 Windows 7 x64 虚拟机，把黑砖华为 nova 4（VCE-AL00，USB\VID_12D1&PID_3609，主机上显示 `HUAWEI USB COM 1.0 (COM3)`）USB 直通进客户机，在客户机里运行猎人 2022 破解版（hw_flasher / 华为线刷）。

本目录只放方案与脚本，**不下载大文件、不安装软件、不弹 UAC、不碰手机/USB**；所有实际安装与直通操作都在后续按本方案手动触发脚本时才发生。

---

## 0. 背景与现状（来自 `..\..\00-当前状态总览.md`）

- 手机：HUAWEI nova 4 / VCE-AL00（Kirin 970，Venice），黑砖：黑屏、插电红灯、无 Fastboot、无 eRecovery；至今未被写入过任何东西。
- 主机现状（本轮只读核验）：
  - 系统：Windows 11 家庭中文版 10.0.26300；
  - `HypervisorPresent = True`（Hyper-V/VBS 态势存在）；
  - HVCI（内存完整性）注册表 `Enabled = 0`，已关闭；
  - D 盘剩余约 224.75 GB；
  - VirtualBox 未安装（`C:\Program Files\Oracle\VirtualBox\VBoxManage.exe` 不存在）。
- 主机 Win11 上猎人 2022 的 4 个 crack 变体（64\7、64\8、64\10、32\7/8/10）全部失败：loader 拉起 `hw_flasher.exe` → `mrt dongle not found…` 报错 → 点掉后 loader 弹 `Process terminated!` → 两进程退出，**主界面从未出现**。破解补丁在 Win11 26300 未生效，因此改走 Win7 虚拟机重试。
- 主机已装入 `hw_usbvcom` 驱动（oem304.inf / `C:\Windows\System32\DRIVERS\hw_usbvcom.sys`，服务 `HSPL_usbvcom`）；Defender 已对 `program\hw_flasher.exe`、`program\华为线刷.exe` 两条精确路径加了排除。

### 路径约定（脚本内统一引用）

| 用途 | 路径 |
|---|---|
| 方案目录（本目录） | `D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\` |
| Win7 安装 ISO（尚未下完） | `D:\G\github\实用工具\huawei-usb-com1\win7_vm\iso\cn_windows_7_ultimate_with_sp1_x64_dvd_u_677408.iso` |
| VBox 安装包 / 扩展包（尚未下完，通配匹配） | `D:\G\github\实用工具\huawei-usb-com1\win7_vm\vbox\`（`Oracle_VirtualBox-*-Win.exe`、`Oracle_VM_VirtualBox_Extension_Pack-*.vbox-extpack`） |
| 虚拟机数据目录 | `D:\G\github\实用工具\huawei-usb-com1\win7_vm\vms\` |
| 华为 VCom 驱动（客户机内同一驱动） | `D:\G\github\实用工具\huawei-usb-com1\hw_usbvcom_driver\`（`hw_usbvcom.inf` / `hw_usbvcom.sys` / `hw_usbvcom.cat`） |
| 猎人 2022 解包目录 | `D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\`（`program\hw_flasher.exe`、`program\华为线刷.exe`、根目录一键启动 bat） |
| 虚拟机名 | `Win7-Huawei` |

---

## 1. 总体路线

1. 把 Win7 ISO、VBox 安装包与扩展包放到上表目录（下载由人工完成，脚本不下载）。
2. 先在当前主机状态下尝试建 VM、直通；若 Hyper-V 态势导致起不来 / 抓不到 USB / 卡死，再按第 2 节关闭相关 Hyper-V 功能并重启。
3. 静默安装 VirtualBox 7 + 扩展包（提权一次，UAC 由用户点「是」）。
4. 用脚本把驱动目录、猎人目录各打成一个 ISO（IMAPI2FS，免装额外软件、免 Guest Additions）。
5. 用 VBoxManage 建好 `Win7-Huawei`（Win7_64、4GB 内存、2 CPU、40GB 动态 VDI、USB 2.0）。
6. 启动 VM，装 Win7 Ultimate SP1 x64 简体（可跳过密钥，30 天试用）。
7. 客户机内挂驱动 ISO 装 `hw_usbvcom.inf`，设备管理器确认出现 `HUAWEI USB COM 1.0 (COMx)`。
8. USB 直通：命令行加过滤器 + GUI 菜单手动勾选兜底；客户机内确认设备已接管。
9. 客户机内把猎人目录拷到磁盘运行，走 loader → dongle 报错 → 点掉 → 主界面 的既有流程。
10. 用完按第 12 节回退清理。

---

## 2. Hyper-V / VBS 兼容性注意点（先读再动手）

### 2.1 现状判断

- `HypervisorPresent=True` 只表示主机上已有虚拟机监控程序在跑；在 Win11 家庭版上，它可能来自「虚拟机平台(VMP)」「Windows 虚拟机监控程序平台(WHPX)」或 Hyper-V 平台功能，也可能与 VBS 相关。HVCI 内存完整性已经关闭。
- VirtualBox 7 在 Windows 主机上**可以叠在 Hyper-V 之上运行**（走 WHPX 后端），但 Oracle 官方把「VirtualBox 与 Hyper-V 同机使用」列为已知受限场景：性能下降、客户机偶发卡顿/心跳延迟，**USB 直通的稳定性也比裸跑 VT-x 时差**。社区反馈在 Hyper-V/WHP/VMP 开启时，7.x 客户机出现冻结、键盘鼠标无响应的概率偏高。

### 2.2 何时先不动 Hyper-V，何时必须关

**第一阶段：保持现状先试。** 不重启、不删功能，直接装 VBox 建 VM。出现下面任一情况，说明 WHPX 后端撑不住，进入第二阶段关闭相关功能：

- VM 启动报错：提示 VT-x/AMD-V 不可用、或反复要求进入 BIOS 开虚拟化；
- 手机 USB 设备在 GUI 里勾选后抓不住、反复掉线，或 `VBoxManage list usbhost` 能看到但过滤器始终不接管；
- 客户机启动后卡死、心跳超时、键鼠无响应，且重启 VM 无效。

**第二阶段：关闭 Hyper-V 相关功能（管理员 PowerShell，做完需重启）：**

```powershell
# 查看已开启的虚拟化相关功能
Get-WindowsOptionalFeature -Online |
  Where-Object { $_.State -eq 'Enabled' -and $_.FeatureName -match 'Hyper|VirtualMachine|Subsystem' }

# 逐项关闭（按需）
Disable-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V-Hypervisor -NoRestart
Disable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -NoRestart
Disable-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -NoRestart
bcdedit /set hypervisorlaunchtype off
```

重启后用 `msinfo32.exe` 确认：「已检测到虚拟机监控程序，将不显示 Hyper-V 所需的项」这一条变为**未检测到**；`Get-CimInstance Win32_ComputerSystem | Select HypervisorPresent` 应为 `False`。

> 注意：关闭 VMP/WHPX 会影响 WSL2、Docker Desktop 等依赖 Hyper-V 的功能；事后需要时重新启用对应功能并重启即可。这一步可逆，不删数据。

### 2.3 其他主机安全态势

- HVCI 内存完整性当前已关。`hw_usbvcom.sys` 这类未签名/旧驱动在 HVCI 开启时可能报 Code 39；客户机是 Win7，不受主机 HVCI 影响。
- `VulnerableDriverBlocklistEnable` 仍开着；若主机侧再装旧驱动被拦，再评估是否临时关闭，客户机内操作不受此限制。
- 不要为了跑破解工具在主机上长期关 Defender；主机已有的 2 条 Defender 排除仅指向两个具体 exe，用完按第 12 节删除。

---

## 3. 安装 VirtualBox 7（静默 + 扩展包）

对应脚本：`install_vbox_elevated.ps1`。

### 3.1 脚本行为

- 自动在 `vbox\` 目录用通配符找 `Oracle_VirtualBox-*-Win.exe`，按版本号取最高；找不到就报错退出（ISO/安装包尚未下完时先不要跑）。
- 检测当前是否管理员：非管理员时用 `Start-Process -Verb RunAs` 自提权重启脚本，**弹一次 UAC，由用户点「是」**；提权后的进程再做安装。
- 安装包走 NSIS 静默参数 `/S`（不弹安装向导）。
- 安装结束后定位 `C:\Program Files\Oracle\VirtualBox\VBoxManage.exe`，用 `VBoxManage extpack install --replace <扩展包>` 装扩展包；许可证确认以管道输入 `y` 兜底；记录退出码。
- 全程写日志：`plan\install_vbox_log.txt`；末尾打印 `VBoxManage --version` 与 `list extpacks` 结果供核验。

### 3.2 注意事项

- 扩展包（Extension Pack）是 **EHCI/USB 2.0 直通、VRDP、PXE 引导**所必需的；版本必须与主程序严格一致，脚本按同目录通配匹配，下载时注意主程序与扩展包版本对齐。
- 安装过程中 VirtualBox 会装主机侧 USB 支持驱动（VBoxUSB）、网络过滤驱动；静默安装期间短暂断网/USB 重置属正常。
- 若安装后 `VBoxManage` 不在 PATH，脚本默认走 `%ProgramFiles%\Oracle\VirtualBox\` 绝对路径；后续脚本同样按此定位。
- 本次方案不预先运行该脚本；脚本只在安装包就位后手动执行。

---

## 4. 创建 Win7 x64 虚拟机

对应脚本：`create_win7_vm.ps1`。

### 4.1 参数建议（脚本内已固化）

| 项 | 取值 | 理由 |
|---|---|---|
| 虚拟机名 | `Win7-Huawei` | 与方案一致 |
| 客户机系统 | `Windows7_64` | 64 位 Win7 |
| 内存 | 4096 MB | Win7 x64 够用；主机内存允许即可，不建议低于 2048 |
| CPU | 2 核 | 刷写工具不吃多核 |
| 显存 | 16 MB | Win7 基础显示足够；不装 GA 也能操作 |
| 硬盘 | 40 GB，VDI 动态分配（Standard） | D 盘 224GB 余量充足；动态盘按需占用 |
| SATA 控制器 | IntelAhci，挂 VDI | 系统盘走 SATA |
| IDE 控制器 | 挂 Win7 安装 ISO（DVD） | Win7 安装镜像走 IDE 兼容最好 |
| 音频 | 关闭（`--audio none`） | 本场景不需要声音 |
| 网卡 | NAT，E1000（82540EM） | 仅装系统/更新用，NAT 即可，无需桥接 |
| 启动顺序 | DVD → 磁盘 → 无 → 无 | 首次从 ISO 引导装系统 |
| USB | `--usb on --usb-ohci on --usb-ehci on`，**xhci 关** | 见 4.2 |
| ACPI / IOAPIC / HPET | 开 | 64 位客户机标准配置 |

### 4.2 为什么 USB 选 2.0（OHCI+EHCI），不开 3.0（xHCI）

- Win7 原生**没有 USB 3.0 xHCI 驱动**；开 xHCI 后客户机里 USB 控制器可能带感叹号、设备认不出。
- 华为 COM1.0 走的是 USB 2.0 全速/全速串口设备，OHCI+EHCI 组合在 Win7 下即插即用最稳。
- EHCI 控制器需要扩展包支持；所以第 3 节扩展包必须装成功。

### 4.3 脚本行为

- 若 `Win7-Huawei` 已注册：打印现有 `showvminfo` 信息后退出，**不覆盖、不重建**。
- 不存在则：`createvm --register --basefolder <vms>` → `modifyvm` 固化上表参数 → `createmedium disk` 建动态 VDI → SATA 挂盘 → IDE 挂 ISO（ISO 缺失则挂空光驱并提示）。
- 写日志：`plan\create_vm_log.txt`。

### 4.4 手工建机对照（不用脚本时的等价命令）

```powershell
$vbm = "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
& $vbm createvm --name "Win7-Huawei" --ostype Windows7_64 --register --basefolder "D:\G\github\实用工具\huawei-usb-com1\win7_vm\vms"
& $vbm modifyvm "Win7-Huawei" --memory 4096 --cpus 2 --vram 16 --acpi on --ioapic on --hpet on `
  --audio none --nic1 nat --nic-type1 82540EM --boot1 dvd --boot2 disk --boot3 none --boot4 none `
  --usb on --usb-ohci on --usb-ehci on --usb-xhci off
& $vbm createmedium disk --filename "D:\G\github\实用工具\huawei-usb-com1\win7_vm\vms\Win7-Huawei\Win7-Huawei.vdi" --size 40960 --format VDI --variant Standard
& $vbm storagectl "Win7-Huawei" --name "SATA" --add sata --controller IntelAhci
& $vbm storageattach "Win7-Huawei" --storagectl "SATA" --port 0 --device 0 --type hdd --medium "...\Win7-Huawei.vdi"
& $vbm storagectl "Win7-Huawei" --name "IDE" --add ide
& $vbm storageattach "Win7-Huawei" --storagectl "IDE" --port 0 --device 0 --type dvddrive --medium "...\iso\cn_windows_7_ultimate_with_sp1_x64_dvd_u_677408.iso"
```

---

## 5. 驱动 / 工具进客户机：打 ISO（IMAPI2FS）

对应脚本：`make_driver_iso.ps1`。

### 5.1 方案选择

- **选用 ISO 镜像方案**：用 Windows 自带 IMAPI2FS（COM）把两个目录各打成一个 ISO，挂到 VM 的第二/第三光驱。不依赖 Guest Additions，不用在客户机里装共享文件夹组件。
- 备选（ISO 方案失败时）：先在客户机装 Guest Additions，再用共享文件夹传目录；或用 7-Zip 压缩后经光驱/U盘拷入。

### 5.2 脚本产出

| ISO | 内容来源 | 用途 |
|---|---|---|
`iso\huawei_driver.iso` | `hw_usbvcom_driver\`（inf/sys/cat） | 客户机内装华为 VCom 驱动 |
`iso\hunter2022.iso` | 猎人 2022 解包整目录（含 `program\`、根目录 bat、`data\`） | 客户机内拷到磁盘后跑 loader |

- 文件系统同时启用 ISO9660 + Joliet，保证中文目录/文件名（一键启动 bat、中文名 exe）在 Win7 资源管理器里不乱码。
- 脚本基于 IMAPI2FS 的 `MsftFileSystemImage.CreateResultImage()`，用内置不安全 C# 辅助类把 COM 流写成磁盘文件；不引入第三方工具。
- 产出后在 VBox 界面「设置 → 存储 → IDE 控制器」追加两个光驱，或用命令挂接：

```powershell
& $vbm storageattach "Win7-Huawei" --storagectl "IDE" --port 1 --device 0 --type dvddrive --medium "...\iso\huawei_driver.iso"
& $vbm storageattach "Win7-Huawei" --storagectl "IDE" --port 1 --device 1 --type dvddrive --medium "...\iso\hunter2022.iso"
```

> 建议：猎人目录**不要直接在光驱里跑**。loader 解包 crack 7z 时需要写当前目录，应先把 ISO 内全部内容拷到客户机磁盘（如 `C:\hunter2022\`）再执行 bat。

---

## 6. 安装 Win7 客户机系统

1. `VBoxManage startvm "Win7-Huawei" --type gui`，从安装 ISO 引导。
2. 安装类型：Windows 7 Ultimate SP1 x64 简体中文。
3. 密钥：**可以跳过**（安装界面选「下一步/跳过」），进入 30 天试用即可；本场景只做一次性救砖，不需要激活。
4. 分区：在 40GB 动态盘上建一个主分区即可，无需额外分区。
5. 装完进桌面后：
   - （可选）安装 Guest Additions：设备 → 插入 GA 光盘镜像，用于改分辨率/共享剪贴板；不装也不影响 USB 串口与工具运行。
   - 不要在客户机内装来源不明的激活工具；不要连 KMS。

---

## 7. 客户机内安装华为 VCom 驱动

1. 挂好 `huawei_driver.iso`，客户机资源管理器进入光驱。
2. 方式一（图形）：右键 `hw_usbvcom.inf` →「安装」。
3. 方式二（命令，管理员 cmd）：

```cmd
pnputil /add-driver hw_usbvcom.inf /install
```

4. 设备管理器核验：「端口(COM 和 LPT)」下出现 `HUAWEI USB COM 1.0 (COMx)`，状态正常、无黄色感叹号；记住分配到的 COM 口号。
5. 若设备带感叹号/Code 39：确认客户机内未开驱动强制签名拦截；Win7 默认允许旧驱动，必要时重启客户机再识别。

---

## 8. USB 直通（VID_12D1&PID_3609）

对应脚本：`attach_usb_passthrough.ps1`。

### 8.1 命令行过滤器

```powershell
& $vbm usbfilter add 0 --target Win7-Huawei `
  --name "HUAWEI USB COM 1.0" --active yes `
  --vendorid 0x12d1 --productid 0x3609
```

- `--target` 用虚拟机名（机器级过滤器）；`--action` 仅全局过滤器使用，机器级不加。
- 脚本会先 `VBoxManage list usbhost` 看主机侧是否在线匹配 VID_12D1；已存在同 VID 过滤器则跳过，不重复添加。
- 核验：`VBoxManage showvminfo "Win7-Huawei" --machinereadable` 里能看到对应 `USBFilter`；`VBoxManage list usbfilters` 列出该过滤器。

### 8.2 GUI 兜底（必做了解）

1. 启动 VM，菜单「设备(Devices) → USB(USB)」。
2. 在列表里勾选 `HUAWEI USB COM 1.0 (VID:12D1 PID:3609)`。勾选后设备从主机释放、进入客户机；主机设备管理器里该 COM 口消失属正常。
3. 客户机设备管理器确认 `HUAWEI USB COM 1.0 (COMx)` 出现且状态正常。
4. 若列表里看不到设备：先确认手机已插紧、处于 COM1.0 下载状态（黑砖红灯）；换主机后置 USB 口、去掉集线器；主机侧 `VBoxManage list usbhost` 应能枚举到该 VID/PID。

### 8.3 直通后确认

- 客户机端口号可能与主机 COM3 不同（客户机内可能是 COM1/COM3…），以客户机设备管理器为准。
- 串口参数：115200、8 数据位、无校验、1 停止位（与主机侧监听记录一致）。

---

## 9. 客户机内运行猎人 2022

流程与物理机一致，只是环境换成 Win7 x64 客户机：

1. 把 `hunter2022.iso` 内全部内容拷到客户机磁盘（如 `C:\hunter2022\`），保持目录结构（`program\`、根目录 bat、`data\` 不拆散）。
2. 运行入口：
   - 工具：根目录 `华为工具-一键启动.bat`（对应 `hw_tool_cn`）；
   - 线刷：根目录 `!华为线刷-一键启动.bat`（对应 `hw_flasher`）。
   - bat 内用 mshta `runas` 自动提权；若客户机 UAC 弹窗，点「是」。
3. bat 自动判断架构与系统版本：Win7 x64 对应 `crack\64\7\` 下的 7z 解包，再拉起主 exe。
4. 预期序列：解包 → 弹 `mrt dongle not found…` 之类报错 → 点掉该报错 → **主界面出现**。
   - 主机 Win11 上 4 个变体都走到 `Process terminated!`、主界面从未出现；Win7 客户机是为绕开该兼容问题的重试路线。
   - 若客户机里仍报 `Process terminated!`：对照 bat 菜单可手动改选 32/64 位与 Win7/Win8/Win10 分组再试（`run.bat` 末尾有自定义分组选项）。
5. **写操作纪律**：在没有确认 Board Software/包与操作对象之前，不点任何写底层、擦除、下载、FRP 清除类按钮；本路线至今未向手机写入任何内容。

---

## 10. 风险与注意事项

- **砖机风险**：猎人/IDT 类工具操作失误可能让砖机状态进一步变化；每一步先看清按钮作用，串口只做必要连接。
- **破解包报毒**：`hw_flasher.exe` 为 VMProtect 加壳，VirusTotal 24/72 引擎报毒（Trojan:Win32/Occamy!rfn 等）；客户机内 Defender/杀软可能隔离 exe，必要时在客户机内临时加目录排除或从隔离区恢复，**不要把信任带到主机**。
- **USB 链路**：用质量好的数据线、主机后置直接口，避免 USB 集线器；接触不良会表现为设备枚举不到或反复掉线。
- **Hyper-V 后端不稳**：若在 Hyper-V 开启状态下 VM 卡死/USB 掉线，按第 2.2 节关功能重启，不要反复硬闯。
- **网络**：NAT 足够装系统；不要为传文件把客户机暴露到桥接/公网。
- **激活**：30 天试用足够单次救砖；不装破解激活工具。
- **时间同步**：默认开启 GA 时间同步即可；若 loader 校验对时间敏感，核对客户机时区与时间。

---

## 11. 回退与清理

### 11.1 删虚拟机（保留/不保留磁盘）

```powershell
# 先正常关机；--delete 同时删除注册信息与挂接的虚拟磁盘
& $vbm unregistervm "Win7-Huawei" --delete
```

- 只删注册不删盘：去掉 `--delete`，再手动删 `vms\Win7-Huawei\` 目录。
- 残留 ISO（`huawei_driver.iso`、`hunter2022.iso`）确认不需要后可手动删；Win7 安装 ISO 体积大，可自行保留或删除。

### 11.2 卸载 VirtualBox

- 设置 → 应用 → 已安装的应用 → Oracle VirtualBox → 卸载；扩展包随主程序一并移除。
- 卸载后可检查 `%ProgramFiles%\Oracle\VirtualBox\` 与 `vbox\` 安装包目录，按需清理。

### 11.3 主机安全态势复原（手机救活后）

- 重新打开「内存完整性(HVCI)」并重启主机；
- 删除主机侧已加的 2 条 Defender 排除（`program\hw_flasher.exe`、`program\华为线刷.exe` 两条精确路径）；
- 主机侧 `hw_usbvcom` 驱动保留不影响日常使用；如需彻底清除，用 `pnputil /enum-drivers` 找到 oem 编号后 `pnputil /delete-driver oemXXX.inf /uninstall`。
- 若第 2.2 节关闭了 Hyper-V/VMP/WHPX，事后需要 WSL2/Docker 时重新启用对应功能并重启。

---

## 12. 命令与脚本速查

| 顺序 | 脚本 / 命令 | 作用 |
|---|---|---|
| 1 | 人工放文件：Win7 ISO → `iso\`；VBox 主程序 + 扩展包 → `vbox\` | 备齐安装介质（脚本不下载） |
| 2 | `install_vbox_elevated.ps1` | 提权静默装 VBox 7 + 扩展包，写 `install_vbox_log.txt` |
| 3 | `make_driver_iso.ps1` | 打包 `huawei_driver.iso`、`hunter2022.iso` 到 `iso\` |
| 4 | `create_win7_vm.ps1` | 建 `Win7-Huawei` VM 与 40GB VDI，挂系统 ISO |
| 5 | 启动 VM，装 Win7 | 跳过密钥，30 天试用 |
| 6 | 客户机装 `hw_usbvcom.inf` | 设备管理器确认 COMx |
| 7 | `attach_usb_passthrough.ps1` | 加 USB 过滤器；GUI 菜单勾选兜底 |
| 8 | 客户机拷出猎人目录，跑一键启动 bat | dongle 报错 → 点掉 → 主界面 |
| 9 | 按 11 节回退清理 | 删 VM、卸载 VBox、复原 HVCI/Defender |

脚本清单见同目录 `README.md`。
