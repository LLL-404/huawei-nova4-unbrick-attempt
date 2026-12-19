# A — hw_usbvcom.sys 静态逆向分析（12D1:3609 串口驱动 init 动作）

> 只读静态分析，未向 12D1:3609 发任何 USB 控制/批量请求，未改驱动、未动 VBox、未碰手机。
> 目标文件：`D:\G\github\实用工具\huawei-usb-com1\hw_usbvcom_driver\hw_usbvcom.sys`（223232 B）
> 分析工具：Python 3.13 + capstone（`%TEMP%\capstone_tmp`），PE 手工解析。

## 0. 一句话结论

- **Open（IRP_MJ_CREATE → 端口打开）路径本身不发任何控制/vendor 请求**，只做管道复位（ResetIn/ResetOut）、读注册表、起线程。
- **设备挂载/StartDevice（PNP Start，WinUSB 绑定时被跳过的那段驱动初始化）里发了两条 vendor IN 探针**：
  1. `0xC0 / 0xFE / wValue=0 / wIndex=0 / wLength=4`（IN，读 4 字节，期望 `BTST` = `42 54 53 54`）
  2. `0xC0 / 0x81 / wValue=1 / wIndex=接口号 / wLength=1`（IN，读 1 字节，期望 ==1）
- 批量读写走 **BULK_OR_INTERRUPT_TRANSFER（URB 功能码 9）**，OUT→端点 `0x01`，IN→端点 `0x81`；没有给设备发 OUT vendor 命令（`0x40/0x41/0x42/0x43` 经核对均为误报）。
- 这是内核 WDM 串口驱动，**二进制里不存在 WinUSB 主机侧管道策略（RAW_IO / IGNORE_SHORT_PACKET_TERMINATION / ALLOW_PARTIAL_READS / AUTO_CLEAR_STALL）**；ZLP 仅在 MWT 写路径按包长条件性补 0 长度包。控制/复位 URB 等待 2 s，Reset IRP 等待 10 s。

## 1. PE 结构与导入证据

| 项 | 值 |
|---|---|
| 机器类型 | `0x8664`（x64，PE32+） |
| 入口 RVA | `0x352e4`（INIT 节）→ 跳 DriverEntry 主体 `0x3f4` |
| 节区 | `.text 0x380/0x32900`，`.rdata 0x32c80`，`.data 0x33c00`，`.pdata 0x34100`，`PAGE 0x34b00`，`INIT 0x35280`，`.rsrc 0x35e00`，`.reloc 0x36700` |
| PDB | `f:\temp_code\handsetproductline\usbvcom\objfre_wlh_amd64\amd64\ewusbmdm.pdb`（DDK ewusbmdm / QC QCSER 家族串口驱动） |
| 版本串 | 2.0.6.725（来宾 Win7 内运行版本） |

导入表（仅 3 个 DLL）：

- **ntoskrnl.exe**：IoAllocateIrp / IoReuseIrp / IofCallDriver / IoCancelIrp / IofCompleteRequest / IoFreeIrp / IoBuildDeviceIoControlRequest / KeInitializeEvent / KeWaitForSingleObject / KeClearEvent / KeSetEvent / KeAcquireSpinLock* / KeReleaseSpinLock* / ExAllocatePoolWithTag / ExFreePoolWithTag / ExGetPreviousMode / PsTerminateSystemThread / ZwClose / Rtl 等。
- **USBD.SYS**（仅 2 个）：`USBD_CreateConfigurationRequestEx`、`USBD_ParseConfigurationDescriptorEx`。
- **WMILIB**：Wmi 注册。

> 关键：**没有** `UsbBuildVendorRequest` / `UsbBuildInterruptOrBulkTransferRequest` / `UsbBuildGetDescriptorRequest` / `USBD_GetUsbDeviceHandle` 等 helper。所有 URB 都是手工填结构体，再通过 `IOCTL_INTERNAL_USB_SUBMIT_URB`（`0x220003`）经 `IofCallDriver` 下发到总线驱动。

## 2. 关键函数 / 派发表（RVA）

DriverEntry 主体 `0x3f4` 内对 `DriverObject->MajorFunction[*]`（x64 偏移 `0x80` 起）赋值，结合 IRP 派发器 `0x1dbc` 的二次分派：

| 角色 | 函数 RVA | 备注 |
|---|---|---|
| AddDevice | `0x635c` | DriverExtension->AddDevice |
| StartDevice（挂载初始化） | `0x7abc` | 两条 vendor 探针在此，见 §4 |
| Open（IRP_MJ_CREATE） | `0xbea8`（QCSER_Open） | 真实 CREATE 处理；派发器入口 `0x1dbc` |
| Close（IRP_MJ_CLOSE） | `0xc180` | |
| Write 派发 | `0x115b0` | 写线程 `0x1274c`，MWT 批量写 `0x14c28` |
| Read 派发 | `0x1b130` | 读线程 `0x17f34`，读 bulk `0x1a084 / 0x1f5f0` |
| CallUSBD（URB 统一提交） | `0x21158` | `IoBuildDeviceIoControlRequest(0x220003)` + `IofCallDriver`，事件等待 |
| 通用控制 URB 构造器 | `0x20584` | 按 bmRequestType 的 type/recipient 选 URB 类别；所有类/vendor 控制请求都经它 |
| ResetIn | `0x20a8c` | 输入管道复位/中止 |
| ResetInt | `0x20d08` | 中断管道复位（仅存在 INT 端点时） |
| ResetOut | `0x20f78` | 输出管道复位/中止 |
| Send Reset IRP | `0x395c` | 批量中止/复位 URB，10 s 等待 |
| SetRemoteWakeup | `0x2140c` | SET 功能（标准/类 feature） |
| ClearRemoteWakeup | `0x214f4` | CLEAR 功能 |
| CDC SetInterfaceIdle | `0x21684` | 类请求 `0x21 / bRequest=2` |
| GET_LINE_CODING | `0xcd7c` | `0xA1 / 0x21` |
| SET_LINE_CODING | `0xcfb8` | `0x21 / 0x20` |
| SET_CONTROL_LINE_STATE ×5 | `0xd654 / 0xd734 / 0xd7f8 / 0xd8cc / 0xd990` | `0x21 / 0x22`，DTR/RTS 五种组合 |

## 3. Open 路径（0xbea8）实际做了什么

反汇编要点（RVA）：

1. `0xbebf / 0xc015`：查移除/忙状态标志，忙则拒绝打开。
2. `0xbfad` 调 `ResetInput(0x20a8c)`；`0xbfbe` 调 `ResetOutput(0x20f78)` —— 管道复位 URB，**非控制传输**。
3. `0xbefa` 调 `0x234f4`，`0xc039` 调 `0xe024`（状态/线程初始化）。
4. 读注册表 `GPSAutoTracking`；仅当接口类型为 GPS（`+0x144==1`）且开关为 1 才走 GPS 起协议分支；本 SERIAL 设备不进该分支。
5. 全程**没有调用** `0x20584`（控制构造器）、`0x2140c/0x214f4`（feature）、`0x21684`（idle），也没有构造任何 SetupPacket。

> 即：**打开 COM 口时，老驱动不发 SET_LINE_CODING、不发 SET_CONTROL_LINE_STATE、不发 vendor 命令**。这些类请求是后续 IOCTL/线路设置时才发。

## 4. StartDevice 里的 init 动作（WinUSB 绑定时被跳过的部分）

### 4.1 配置/接口选择（`0x7abc` → `0x80ac`）

- `0x7b94`：首条 select-config URB（HdrLength `0x88`），`USBD_CreateConfigurationRequestEx`/`ParseConfigurationDescriptorEx` 解析描述符。
- `0x7d56` 起对每个接口调 `0x80ac`：发两条 select-interface URB（功能码 `0x0d`、`0x0b`，本驱动旧枚举值），解析批量/中断端点（`0x8270`），按类特征条件性调 `SetRemoteWakeup`。
- 设备只有 1 个接口、altsetting 0；**没有针对该 PID 发标准 SET_INTERFACE（bRequest 0x0B）切换 altsetting**。

### 4.2 两条 vendor IN 探针（核心证据）

探针 1 —— ByteStuffing 能力（`0x7df3`–`0x7e0e`，SetupPacket 在栈 `rsp+0x38`）：

| SetupPacket 字段 | 值 | 指令证据 |
|---|---|---|
| bmRequestType | `0xC0`（IN / Vendor / Device） | `0x7df8: mov byte [rsp+0x38], 0xC0` |
| bRequest | `0xFE` | `0x7dfd: mov byte [rsp+0x39], 0xFE` |
| wValue | `0` | `0x7e02: mov word [rsp+0x3A], r14w`（r14=0） |
| wIndex | `0` | `0x7e08: mov word [rsp+0x3C], r14w` |
| wLength | `4` | `0x7e0E: mov word [rsp+0x3E], ax`（ax=4） |
| 方向/缓冲 | IN，输出 4 字节 | 经 `0x20584`（r8d=0x10）提交 |

返回判定（`0x7e40`–`0x7e61`）：4 字节依次等于 `0x42 'B'`、`0x54 'T'`、`0x53 'S'`、`0x54 'T'`（"BTST"），且读到 4 字节 → 置 ByteStuffing 支持标志 `+0xf1a`。

探针 2 —— BytePadding 能力（`0x7efb`–`0x7f27`，SetupPacket 在栈 `rsp+0x38`）：

| SetupPacket 字段 | 值 | 指令证据 |
|---|---|---|
| bmRequestType | `0xC0`（IN / Vendor / Device） | `0x7f02: mov byte [rsp+0x38], 0xC0` |
| bRequest | `0x81` | `0x7f07: mov byte [rsp+0x39], 0x81` |
| wValue | `1` | `0x7f0C: mov word [rsp+0x3A], r15w`（r15=1） |
| wIndex | 接口号（`+0x1e7`） | `0x7f27: mov word [rsp+0x3C], ax` |
| wLength | `1` | `0x7f27 段: mov word [rsp+0x3E], r15w`（=1） |
| 方向/缓冲 | IN，输出 1 字节 | 经 `0x20584` 提交 |

返回判定（`0x7f5b`–`0x7f70`）：1 字节 == 1 → 置 BytePadding 标志 `+0xf2d`。

> 两条探针都受 `test byte [rsi+0x2a0], 1` 门控；该标志在 StartDevice 入口 `0x7b22` 置 1，故挂载时会执行。
> 全量扫描 SetupPacket 立即字节：真正的 vendor 类型只有这两条 `0xC0`；`0x40/0x41/0x42/0x43` 在 `0x395c`/`0x9680`/`0x3df0` 中出现的位置经核对是 **IRP 栈 Control 标志**或 **ASCII "USBC" 串字节**，不是 bmRequestType。**未发现 OUT vendor 请求（0x40/0x41/0x42/0x43 作为 SetupPacket 首字节）。**

### 4.3 类 CDC 请求（运行期，非 open/start 必发）

| 请求 | bmRequestType | bRequest | 函数 RVA |
|---|---|---|---|
| GET_LINE_CODING | `0xA1`（IN 类接口） | `0x21` | `0xcd7c` |
| SET_LINE_CODING | `0x21`（OUT 类接口） | `0x20` | `0xcfb8` |
| SET_CONTROL_LINE_STATE | `0x21` | `0x22` | `0xd654/d734/d7f8/d8cc/d990` |
| CDC SetInterfaceIdle | `0x21` | `0x02` | `0x21684` |
| RemoteWakeup SET/CLEAR feature | 类/标准 feature | — | `0x2140c / 0x214f4` |

背景中标准 `SET_LINE_CODING(0x21/0x20)`、`SET_CONTROL_LINE_STATE(0x21/0x22)` 被 STALL（WinUSB err 31），与本驱动分类一致：这些是线路控制类请求，**不在 open 阶段发**。

## 5. 批量读写 / 端点 / 中断 / 复位 / 超时 / ZLP

### 5.1 批量 URB（功能码 9）

- 写 URB 构造（`0x12fcd`，WriteThread）：HdrLength `0x80`；`Function = 0x80-0x77 = 0x09`（BULK_OR_INTERRUPT_TRANSFER）；`+0x18` 管道句柄（OUT 端点索引 `+0x1e2`）；`+0x24` 缓冲长度；`+0x28` 数据缓冲；其余字段 0。提交走 `0x220003`。
- MWT `0x14c28`：复用同一类 bulk URB；`0x15104 / 0x15245` 以功能码 `9` 调 IRP 提交；完成例程 `0x1dbc` 按 URB 功能码分流（比较 `9 / 0xe / 0xf / 0x16 / 8 / 6 / 2 / 3`）。
- 读路径 `0x17f34 / 0x1a084 / 0x1f5f0`：同类 bulk IN URB，管道句柄取 IN 端点索引 `+0x1e3`。
- 端点对应：OUT `0x01`，IN `0x81`（与背景描述符一致）。

### 5.2 中断端点

- 驱动保留中断管道路径：ResetInt `0x20d08`、INT 读线程 `0x9680`（串 "INT: Waiting pipe INT"、"Interrupt: USB frame err"）。
- **仅当描述符声明了 INT 端点才打开**；12D1:3609 描述符只有 `0x81 IN Bulk` + `0x01 OUT Bulk` 两个端点，因此本设备实际**不使用中断端点**。

### 5.3 复位

- Open/Start/出错时调 ResetIn/ResetOut/ResetInt 发管道复位/中止 URB；`0x395c` "Send Reset IRP" 发一条 bulk 中止类 URB（功能码 `0x09`）。
- **open/start 路径未见设备级 USB Reset（RESET_DEVICE）URB**；不向端点发标准 CLEAR_FEATURE(HALT) 之外的额外复位。

### 5.4 超时（KeWaitForSingleObject 相对超时，100 ns 单位）

| 路径 | 超时常量 | 换算 |
|---|---|---|
| CallUSBD 控制/复位等待 | `0xfffffffffeced300` | **2.0 s** |
| Reset IRP（`0x395c`）等待 | `0xfffffffffa0a1f00` | **10.0 s** |
| 读线程等待（各分支） | `0xfffffffffd050f80 / f4143e00 / ee1e5d00 / dc3cba00` | **5 / 20 / 30 / 60 s** |

### 5.5 ZLP / 管道策略

- **ZLP**：MWT 在批量长度为最大包长整数倍、且 ByteStuffing 特性允许时，补一个 0 长度 OUT URB（`0x14f9d`–`0x14faa`，日志 "sent %uB, add 0-len"）；普通写 URB 本身不置 ZLP 标志位。
- **管道策略**：本驱动是内核端口驱动，**不含** WinUSB 主机侧策略属性 `RAW_IO(0x07)`、`IGNORE_SHORT_PACKET_TERMINATION(0x09)`、`ALLOW_PARTIAL_READS(0x05)`、`AUTO_CLEAR_STALL(0x02)`；这些是 WinUSB/主机 API 概念，只能在主机侧脚本里作为“可尝试项”设置，不能从老驱动里复刻出来。

## 6. WinUSB 可执行验证脚本清单（只读复现，按顺序）

> 前提：设备已用 Zadig 绑到 WinUSB（oem328.inf），句柄已 `WinUsb_Initialize`。下列步骤先于 `WritePipe(0x01, 14B)` 执行；每步记录返回码、读到的字节数与内容，便于判定卡点。
> 脚本形态沿用 `usb_winusb_init.py` 的 ctypes/`WinUsb_ControlTransfer` 风格；**发之前需用户确认**，本清单只给步骤与期望。

### 步骤 0 — 基线
- 直接 `WinUsb_WritePipe(0x01, 14B 帧 FE 00 FF 01 00022000 00022000 85CD)`，再 `WinUsb_ReadPipe(0x81, 64B)`。
- 期望（现状）：Write pending 约 3 s 超时 written=0；Read 超时。作为对照基线。

### 步骤 1 — 管道策略（主机侧可尝试项，非老驱动行为）
对 OUT `0x01`、IN `0x81` 分别 `WinUsb_SetPipePolicy`：
- `ALLOW_PARTIAL_READS = 1`（仅 IN 管）
- `IGNORE_SHORT_PACKET_TERMINATION = 1`
- `AUTO_CLEAR_STALL = 1`
- `RAW_IO = 1`（可先试 0，再试 1 对比）
- 管道超时 `PIPE_TRANSFER_TIMEOUT` 设 2000–5000 ms（对应老驱动控制 2 s）。
- 期望：策略设置本身成功；不改变设备是否回包的判定，仅排除主机侧拆包/短包/挂起干扰。

### 步骤 2 — 复现 vendor 探针 1（`0xC0 / 0xFE`）
`WinUsb_ControlTransfer`：
- `bmRequestType=0xC0`（IN Vendor Device），`bRequest=0xFE`，`wValue=0`，`wIndex=0`，`wLength=4`，方向 IN，输出缓冲 4 B。
- 期望 A：成功且读到 4 B = `42 54 53 54`（"BTST"）→ 设备接受 vendor 通道，继续步骤 3。
- 期望 B：STALL / err 31 / 超时 → 该绑定下设备不响应 `0xFE`，与 CDC 请求同属不被接受的控制面；问题不在“漏了某条初始化”，而在绑定/设备状态。

### 步骤 3 — 复现 vendor 探针 2（`0xC0 / 0x81`）
`WinUsb_ControlTransfer`：
- `bmRequestType=0xC0`，`bRequest=0x81`，`wValue=1`，`wIndex=0`（接口 0；如枚举多接口填实际接口号），`wLength=1`，IN。
- 期望 A：成功，1 字节 == 1。
- 期望 B：STALL/超时 → 同步骤 2 判定。

### 步骤 4 — 再发批量帧
- 策略保持步骤 1 状态；`WritePipe(0x01, 14B)` 原样帧；`ReadPipe(0x81, 64B)` 等 2 s。
- 期望 A：探针通过后，OUT 被接受、IN 在 ~8 ms 级回 `0x55` 类应答（对齐来宾 Win7 + 老驱动 8 ms 回包现象）。
- 期望 B：探针通过但 bulk 仍超时 → 卡点在端点挂起/管道状态/设备未退出错误模式，可再 `WinUsb_ResetPipe(0x01/0x81)` 或重新枚举后复测；与控制面 vendor 初始化无关。

### 步骤 5 — 可选：类请求对照（解释为何 STALL）
- 试 `0x21/0x20 SET_LINE_CODING`、`0x21/0x22 SET_CONTROL_LINE_STATE`：背景已知 STALL err 31；老驱动 open 也不发这两条，仅用于确认设备对类控制请求的态度，不作为初始化补漏。

### 判定树（速查）
1. 探针 1/2 都 STALL/超时 → 设备在该 WinUSB 绑定下不接受控制面，换绑定/驱动方向，补 vendor 初始化无效。
2. 探针成功但 bulk 超时 → 端点/管道挂起或设备错误态，走 ResetPipe / 重新枚举。
3. 探针成功且 bulk 回包 → 来宾老驱动能用、宿主机 WinUSB 不能用的差异，主要就是 StartDevice 这两条 vendor 探针（及挂载期管道复位）未复现。

## 7. 局限与未决

- 本分析为静态反汇编；URB 功能码沿用该旧驱动自有枚举，数值与现代 WDK 名称不完全一一对应，结论以“行为类别（bulk/vendor/feature/reset）”和立即数证据为准。
- 未动态抓包验证两条探针在 12D1:3609 上的实际应答；步骤 2/3 的期望字节来自驱动内判定逻辑反推。
- `0x3df0`（内部 IRP 派发器）分支众多，其中 0x42/0x43 已核为 ASCII 串字节；其余运行期 IOCTL 分支未逐条展开，但不影响 open/start 初始化结论。
- 未核对来宾 Win7 内 2.0.6.725 与宿主机 2.0.5.0 两份驱动二进制是否有 init 差异（任务给的宿主机文件即本次分析对象）。
