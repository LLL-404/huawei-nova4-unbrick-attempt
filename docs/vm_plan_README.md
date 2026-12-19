# Win7 虚拟机方案 —— 脚本与执行顺序

目标：在 Win11 主机用 VirtualBox 7 建 Win7 x64 虚拟机，USB 直通华为 nova 4（VID_12D1 / PID_3609），客户机内跑猎人 2022 破解工具。完整分步说明、风险与回退见同目录 **`WIN7_VM_PLAN.md`**。

## 文件清单

| 文件 | 作用 |
|---|---|
| `WIN7_VM_PLAN.md` | 完整方案：Hyper-V/VBS 判断、安装参数、USB 直通、驱动/工具 ISO、客户机流程、风险与回退清理 |
| `install_vbox_elevated.ps1` | 静默安装 VirtualBox 7 主程序 + 扩展包；非管理员自动提权（弹一次 UAC）；写 `install_vbox_log.txt` |
| `create_win7_vm.ps1` | 创建 `Win7-Huawei` VM（Win7_64 / 4GB / 2 CPU / 40GB 动态 VDI / USB 2.0）；写 `create_vm_log.txt` |
| `attach_usb_passthrough.ps1` | 添加 USB 直通过滤器（12D1:3609），打印 GUI 勾选与客户机核验步骤；写 `attach_usb_log.txt` |
| `make_driver_iso.ps1` | IMAPI2FS 打包 `huawei_driver.iso`、`hunter2022.iso` 到 `..\iso\` |
| `README.md` | 本文件 |

## 前置准备（人工完成，脚本不下载）

1. Win7 安装 ISO 放到 `..\iso\cn_windows_7_ultimate_with_sp1_x64_dvd_u_677408.iso`。
2. VirtualBox 主程序 `Oracle_VirtualBox-*-Win.exe` 与扩展包 `Oracle_VM_VirtualBox_Extension_Pack-*.vbox-extpack` 放到 `..\vbox\`（主程序与扩展包版本必须一致）。
3. 确认驱动目录 `..\..\hw_usbvcom_driver\`（inf/sys/cat）与猎人目录 `..\..\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\` 在位。

## 执行顺序

> 所有脚本在本目录打开 PowerShell 运行；若执行策略拦截，带 `-ExecutionPolicy Bypass`。

1. **打包 ISO**（不需要管理员）：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\make_driver_iso.ps1
   ```
2. **安装 VirtualBox + 扩展包**（会弹一次 UAC，点「是」）：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\install_vbox_elevated.ps1
   ```
3. **创建虚拟机**：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\create_win7_vm.ps1
   ```
4. 启动 VM，安装 Win7 Ultimate SP1 x64（可跳过密钥，30 天试用）。
5. 客户机内挂 `huawei_driver.iso` 装 `hw_usbvcom.inf`，设备管理器确认 `HUAWEI USB COM 1.0 (COMx)`。
6. **加 USB 过滤器**：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\attach_usb_passthrough.ps1
   ```
   VM 运行后在 GUI 菜单「设备 → USB」勾选该设备兜底。
7. 客户机内把 `hunter2022.iso` 内容拷到磁盘，运行 `华为工具-一键启动.bat` 或 `!华为线刷-一键启动.bat`；流程：loader 解包 → dongle 报错 → 点掉 → 主界面。

## 关键注意事项

- **Hyper-V/VBS**：主机 `HypervisorPresent=True`。先保持现状试；VM 起不来、USB 抓不住/掉线、客户机卡死时，再按方案第 2.2 节关闭 Hyper-V/VMP/WHPX 并重启（可逆）。
- **UAC**：仅安装脚本提权一次；其余脚本普通权限即可。脚本不会自动发送任何消息或改动手机。
- **USB 控制器**：客户机选 USB 2.0（OHCI+EHCI），不开 USB 3.0 xHCI——Win7 原生无 xHCI 驱动；EHCI 直通依赖扩展包。
- **驱动 ISO**：客户机与主机使用同一套 `hw_usbvcom` 驱动；先在客户机装好驱动再插手机。
- **安全**：破解 exe 报毒属已知现象（VMProtect 加壳），排除/恢复只在客户机内做；主机侧 2 条 Defender 排除用完后按方案第 11.3 节删除，事后重新打开 HVCI。
- **回退清理**：删 VM、卸载 VBox、复原主机安全态势，步骤见 `WIN7_VM_PLAN.md` 第 11 节。
