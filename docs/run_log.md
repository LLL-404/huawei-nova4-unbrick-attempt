# Win7-Huawei VM 实跑记录（2026-12-18 23:25 ~ 2026-12-19 00:12）

## 按 README 步骤执行结果

1. **make_driver_iso.ps1** ✅ 已生成 `huawei_driver.iso`(319,488B) / `hunter2022.iso`(107,194,368B)（更早已完成）
2. **install_vbox_elevated.ps1** ✅ VirtualBox 7.2.24r175303 + Extension Pack 7.2.24 已装（安装器 `/S` 无效，改 `--silent --ignore-reboot` 成功；日志 `vbox_install_fix_log.txt`）
3. **create_win7_vm.ps1** ✅ VM `Win7-Huawei` 创建（Windows7_64，40GB 动态 VDI，OHCI+EHCI on / xHCI off，NAT）
4. **Win7 安装** ✅ 通过 VBoxManage keyboardputscancode/keyboardputstring 驱动安装流程：中文/中文键盘 → 现在安装 → 接受条款 → 自定义 → 磁盘0 40GB 未分配 → 展开文件→安装功能→安装更新→完成安装 → OOBE：用户名 `Huawei`、计算机名 `Huawei-PC`、密码留空、产品密钥跳过、更新选「以后询问我」、时区默认 (UTC+08:00) 北京、网络选「工作网络」→ 进入桌面（未激活，30天试用）
5. **客户机挂驱动/工具 ISO** ✅ IDE port1 dev0=`huawei_driver.iso`(E:)，IDE port1 dev1=`hunter2022.iso`(F:)
6. **attach_usb_passthrough.ps1** ✅ 过滤器 `HUAWEI USB COM 1.0` 0x12d1/0x3609 active on，VM 开机即自动 Captured
7. **客户机装 hw_usbvcom 驱动** ✅ 管理员 cmd：`pnputil -i -a E:\hw_usbvcom_driver\hw_usbvcom.inf` → 成功，oem2.inf
   - **关键坑：VBox 7.x + Win7 x64 + 内存 ≥2068MB 时 USB 设备报 Code 43 / Unknown Device（VirtualBox ticket #21312）**。把 VM 内存从 4096 降到 **2048** 后重启 → 客户机设备管理器出现 `HUAWEI USB COM 1.0 (COM3)` Status OK，`SERIALCOMM` 有 `\Device\HUAWEIUSBCOM3_1 = COM3`
8. **hunter2022 进客户机并跑 loader** ✅
   - `robocopy F:\ C:\hunter /E`（72 文件 102.05MB 0 失败）
   - **注意**：ISO 里 `program\华为线刷.exe` 是旧的 32\7 变体（SHA256 8F49BB51…）；已删除该 23155B 文件，让 run.bat 重新按 64 位 Win7 解出 `crack\64\7\华为线刷.7z` → 华为线刷.exe（64\7 变体）
   - 以普通权限 `Start-Process "!华为线刷-一键启动.bat"` → 脚本自提权 UAC 点「是」→ run.bat 输出「当前采用的方案是：64位，Windows 7」→ 拉起 hw_flasher.exe
   - 弹窗1：`hw_flasher` / `mrt dongle not found,please make sure you has connect it!!!` → 回车点掉
   - 弹窗2：`Access violation at address 02D91E9B. Read of address 00000083.` → 回车点掉
   - 之后**主界面 `MRT HW Flash Tool` 正常打开**（与教程流程一致；Win11 上 4 个变体全部 Process terminated 的现象未出现）
9. **只读识别（未点 START，未写手机）**
   - 已切到 `USB COM 1.0` 标签页
   - CPU Type 下拉 = 9 项：hisi_650 / 655 / 658 / 659 / 685 / 950 / 955 / 960 / **hisi_970**（当前显示 hisi_970）
   - Port 下拉 = `Auto` / **`COM3`**（已选 COM3）→ 说明工具能看到客户机 COM3
   - 其它标签页：`Write Flash`（Mobile: huawei_hisi，Port: 空/Auto，空文件列表）；`Update HW Sof_Ver`（15 机型含 NOVA4）；`Unlock Account`（Erase FRP / Erase Account，combo 仅 DUB-XXXX 占位）
   - `USB COM 1.0` 页有个 `Activate this function` 按钮但当前 vis=False（隐藏）
   - 底部 **START** 按钮（TBitBtn，文字 START）——**尚未点击**：按 MRT 教程，USB COM 1.0 页选 CPU+Port 点 START 会真正对手机做操作（如写入 loader/解锁等，完成后手机会重启到 FastBoot）；需要用户明确批准后才点

## 辅助设施（重启后失效）
- 宿主机两个后台监听：TCP 4599 收 guest 文本到 `guest_out.txt`；HTTP 4600 托管 `plan\serve\`（`act.txt` 会被 guest 轮询执行）
- 客户机内管理员 agent（pid 2924）跑 `serve\admin.ps1`，轮询 `act.txt` 执行并回传结果（含管理员权限可点 MRT 弹窗/控件）
- 屏幕分辨率：guest 内用 ChangeDisplaySettings 切到 1024x768（`serve\disp.ps1`）
- 主要截图：`vm_shot_01..70.png`（`vm_shot_70.png` 为当前主界面：USB COM 1.0 页 / hisi_970 / COM3）
## 点 START 实况（2026-12-19 00:23 ~ 00:29）

- 00:23:19 点前核验：VM running；usbhost 12D1:3609 = Captured；guest agent 在线，`SP_PORTS=COM3`，`HUAWEI USB COM 1.0 (COM3) | OK`，hw_flasher pid=360。
- 00:23:56 **第 1 次点击 START**（700,554，USB COM 1.0 / hisi_970 / COM3）。日志（TRichEdit 131514）：
  ```
  >>>>设备驱动识别名: HUAWEI USB COM 1.0
  >>> 检测到手机端口是: COM3
  Initializing mobile...
  >>>>Write Boot1
  Send Flash order fail!!!
  ```
  进度 0%；无新文件；无弹窗；usbhost 设备一直是 Captured（未 re-enumerate）；手机仍 12D1:3609。
- 00:26:12 第 2 次点击 START → 同样结果。
- 00:27:20 guest 内只读探测 COM3：可打开，CD/CTS/DSR=True，读 0 字节（静默正常）。
- 00:28:48 软件 re-plug（VBoxManage controlvm usbdetach → 1.5s 后 usbattach）→ guest 仍 COM3/HUAWEI USB COM 1.0 OK → 点 START（第 3 次）→ 同样 `Write Boot1 / Send Flash order fail!!!`。
- 00:29:34 / 00:29:48 又 2 次 usbdetach/usbattach + START（第 4、5 次）→ 全部同样失败。
- 依据（CSDN COCO56 华为荣耀9 救砖，同款猎人 USB COM 1.0 页）：出现 `Sent Flash order fail!!!` 时「需要重新插拔数据线，然后再次点击 START」；成功时会出 `Write Boot1 → Write Boot3 → all is done!!! make sure adb driver is come...`。软件 detach/attach 没效果，需用户物理拔插一次（或撤短接/装回电池）。
- 00:33 用户物理拔插后：usbhost UUID 变为 bc09614d-f488-4eb8-ada2-623f40250e04（重新枚举）、仍 Captured；guest COM3 / HUAWEI USB COM 1.0 (COM3) OK；00:33:35 点 START → 仍 `Write Boot1 / Send Flash order fail!!!`。
- 00:34 把 Port 从 COM3 改为 Auto（与 CSDN 教程截图一致），00:34:35 点 START → 仍同样失败。
- 结论：软件拔插 ×3、用户物理拔插 ×1、Port=COM3/Auto 全部同错。下一步需确认手机侧物理状态：是否拆机短接进的 USB COM 1.0、短接是否还搭着、电池排线是否插回、电量/红灯状态。
