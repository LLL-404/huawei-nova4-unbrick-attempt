# 猎人华为单机破解版（2022）核验与 A 路线试跑记录

日期：2026-12-18
设备：HUAWEI nova 4 VCE-AL00（Kirin 970 / Venice），黑砖，枚举 USB\VID_12D1&PID_3609，驱动为 HUAWEI USB COM 1.0 (COM3)，Status=OK。

## 1. 文件哈希

| 文件 | 大小(字节) | SHA256 |
|---|---|---|
| tools\猎人华为单机破解版-2022.rar | 55,443,261 | 77BE6C9063C3E3EABC16AA5BFB2713D8BE725E424940F2D1BE348534C688906A |
| program\hw_flasher.exe（7z 密码 123 解开） | 5,104,640 | 904C333FB15C5026399EE6D9D113EE514B9531ABEDDB9023A261E7E94F1DFC68 |
| program\crack\64\10\华为线刷.exe（loader） | 23,167 | A9C9F33EA4AC462EA6D15A2A76ABD5B30A79ED4FDE5F2051E633DF36ACB5D138 |

## 2. VirusTotal（hw_flasher.exe）

- 来源：https://www.virustotal.com/gui/file/904C333FB15C5026399EE6D9D113EE514B9531ABEDDB9023A261E7E94F1DFC68
- 检测结果：24 / 72 引擎报毒（页面显示为约 8 个月前的分析）
- 主要标签：trojan.occamy；Microsoft 报 Trojan:Win32/Occamy!rfn；CrowdStrike 90% malicious；Sophos/SentinelOne/Symantec/Trellix/McAfee/Fortinet/Sangfor/Kingsoft/Rising/Elastic 等命中；Kaspersky/ESET/BitDefender/Avast/AVG/Malwarebytes/Huorong/Tencent/Baidu/TrendMicro/ClamAV 未报
- 结构：PE 带 .vmp0/.vmp1（VMProtect 加壳）

## 3. Defender 处置与放行范围

- Defender 历史记录（17:03–17:04）命中：Trojan:Win32/Occamy!rfn / HackTool:Win32/Keygen / Trojan:Win32/AutoKMS!pz / Adware:Win32/Agent。
- 按用户授权，仅对精确路径 `program\hw_flasher.exe` 添加了 Defender 文件排除并用 MpCmdRun -Restore 恢复该文件（哈希复核 904C… 一致）。脚本：tools\hunter2022\restore_hwflasher.ps1，日志 restore_log.txt。
- **未**放行/未运行：华为线刷.exe、华为工具.exe、华为牛逼驱动.exe、hw_tool_cn.exe。

## 4. 直接启动 hw_flasher.exe 的结果（未越界）

- 直接 Start-Process program\hw_flasher.exe（pid 16872）：立即弹出模态对话框
  `mrt dongle not found,please make sure you has connect it!!!`
- 主界面 TForm1（MRT HW Flash Tool）为隐藏状态；TForm2 猎人登录窗口、TForm3 MRT HW Flash Activate 也隐藏。
- 尝试用窗口消息（BM_CLICK/WM_COMMAND）、SetForegroundWindow+发送 Enter、SetCursorPos+mouse_event 真实点击等均未关闭该对话框。
- 未进入主界面，未读取到任何设备信息，**未对手机执行任何写入**；COM3 保持 Status=OK、Problem=CM_PROB_NONE。进程已结束清理。
- 结论：直启 hw_flasher.exe 绕不过 dongle 检查。

## 5. crack\华为线刷.exe 分析（仅静态）

- 23KB VB6 程序（MSVBVM60.DLL），imports VirtualAlloc/VirtualProtect/LoadLibraryA/GetProcAddress，字符串含 FindRSR_Loader、nThread、Keyb、XpSnap 等 → 内存补丁 loader（运行后向 hw_flasher.exe 注入补丁以跳过 dongle 校验）。
- program\run.bat 会从 program\crack\64\10\华为线刷.7z 解出该 loader 并运行。

## 6. 待用户决定

- 是否放行并运行 `华为线刷.exe`（AutoKMS 标记 Trojan:Win32/AutoKMS!pz，Defender 会拦截）。若同意：只对单一精确文件加排除 → 运行 loader → 出现错误对话框点确定进入主界面 → **先只读识别 COM3 / Kirin 970，不点写底层**，回报后再动。
## 7. 2026-12-18 17:28–17:31 授权运行 loader（64\10）实测结果

- 用户授权后，仅对精确路径 `program\华为线刷.exe`（从 crack\64\10\华为线刷.7z 以 -p123 解出，SHA256 A9C9F33E…B5D138，23167 字节）加 Defender 排除（Get-MpPreference 显示排除共 2 条：hw_flasher.exe、华为线刷.exe）。
- 提权脚本 `tools\hunter2022\run_loader.ps1` 启动 loader（pid 16908）→ 它拉起 hw_flasher（pid 5248）→ 弹出 `TMessageForm "mrt dongle not found,please make sure you has connect it!!!"`。
- 提权脚本内 BM_CLICK 成功关闭该对话框（同完整性级别可行）；随即 loader 弹出 `#32770 Error!`，Static 文本为 **`Process terminated!`**；点确定后 loader 与 hw_flasher 均退出。
- 结果：**未进入主界面**（reachedMain=False），未读到 COM3/970，未写手机。日志：`tools\hunter2022\loader_run_log.txt`，截图 `dlg_395058.png`、`dlg_1247108.png`、`loader_stage.png`。
- 包内 run.bat 注释原文：「提示Process terminated说明此破解方案可能不适合你的电脑。可以选择3自动识别。」→ 64\10 方案在 Win11 26300 不工作。
- 其他方案 loader 哈希（内存解压计算，未落盘）：
  - crack\64\8\华为线刷.7z → A9C9F33EA4AC462EA6D15A2A76ABD5B30A79ED4FDE5F2051E633DF36ACB5D138（与 64\10 同一文件）
  - crack\64\7\华为线刷.7z → E9B9CA2909697424224B5190E181BD80E70E54F8DED07BA24EBA6BC28EC002D2
  - crack\32\10、32\8\华为线刷.7z → BBDA4542587C21B961FE8FEB9BA383968B86ED783608C3E49F8F0EE9BAFF3168
  - crack\32\7\华为线刷.7z → 8F49BB5148C8A12B98C03A1AF9DB2B46D586D4912BCBD7ECE01DD897B64DFA4F
- 下一步候选：64\7 或 32\7/32\8 方案（都是不同哈希的 loader，需用户另行授权排除并运行）。

## 8. 2026-12-18 17:38–17:40 授权继续试其余 loader 变体（逐文件单哈希核验）

统一用 `tools\hunter2022\run_loader_v2.ps1 -Variant <方案> -Expect <hash>`（提权、只对 `program\华为线刷.exe` 这一精确路径加/沿用排除、每次覆盖解压后先核对 SHA256 再启动，自动化点掉第一个对话框）。

| 方案 | 解出 exe 大小 | SHA256 | 结果 |
|---|---|---|---|
| 64\10（前次） | 23167 | A9C9F33E…B5D138 | 第一个对话框 OK 后 → loader 弹 `Process terminated!` |
| 64\7 | 23155 | E9B9CA2909697424224B5190E181BD80E70E54F8DED07BA24EBA6BC28EC002D2 | 同上：`Process terminated!` |
| 32\8 | 23167 | BBDA4542587C21B961FE8FEB9BA383968B86ED783608C3E49F8F0EE9BAFF3168 | 同上：`Process terminated!` |
| 32\7 | 23155 | 8F49BB5148C8A12B98C03A1AF9DB2B46D586D4912BCBD7ECE01DD897B64DFA4F | 同上：`Process terminated!` |

- 32\10 与 32\8 哈希相同（BBDA…），64\8 与 64\10 哈希相同（A9C9…），所以 4 个不同文件已全部试过。
- 每次都出现完全相同的序列：loader pid → 拉起 hw_flasher（pid 不同）→ `TMessageForm 'hw_flasher'` 对话框 → 点 OK → `#32770 'Error!'` Static=`Process terminated!` → 点确定 → 两进程退出。主界面从未出现。
- 教程图《软件打开教程.png》里正常流程应为第一个报错「error data readback form dongle,mzybe is damaget!」→「Access violation at address ...」→ 主界面；即破解补丁在这台 Win11 26300 上没有生效（hw_flasher 仍按未破解逻辑退出）。包内 run.bat 自述「Win10 高版本或 11 可能无法正常运行」「提示 Process terminated 说明此破解方案可能不适合你的电脑」。
- 当前 `program\华为线刷.exe` 留在 32\7 版本（哈希 8F49…）；Defender 精确排除仍是该路径 1 条 + hw_flasher.exe 1 条。手机 COM3 仍 Status=OK、Problem=CM_PROB_NONE。
- 结论：猎人 2022 破解版 4 个变体在 Windows 11 26300 上均不可用，A 路线到此为止需换思路（如 Win10/Win7 虚拟机 + USB 直通、或走 B 路线 IDT + Board Software）。
