# 任务 B：协议层分析 —— WinUSB 下 14B HEAD 帧写挂起，对照客机 COM 可应答

- 分析日期：2026-12-19（UTC+8）
- 设备：nova 4（VCE-AL00，Kirin 970 / hi3660）黑砖，枚举 `12D1:3609` "USB SER"，FullSpeed。
- 硬约束：本文只做只读代码/文档分析，未向 `12D1:3609` 发任何 USB 数据或控制请求；未改驱动、未动 VBox、未碰手机。
- 现场对照：同一块手机在 Win7 客机经 hw_usbvcom 驱动开 COM3（115200 8N1、DTR/RTS 高），单次 Write 14B 后 2–20 ms 回 `0x55`；宿主机原生 WinUSB 路径 `WinUsb_WritePipe(0x01, 14B)` IO_PENDING 3 s 超时、written=0，读 `0x81` 3 s 超时。

---

## 0. 结论速览

1. **公开生态（hisi-idt.py / imageflasher.py / k970unlock.py / Kirin-Tool C# / 官方 IDT DownloadBoot.dll）在 IDT 阶段全部走 COM / vcom 串口抽象，没有任何一份实现直连 `0x01/0x81` bulk 端点。** 宿主机这条 raw WinUSB bulk 路径在公开资料里没有先例，也没有公开的 pipe policy 调参记录。
2. **WinUSB 默认行为不会拆这个 14B 帧、也不会附加 ZLP**：一次 `WinUsb_WritePipe` 对应一次 USB transfer；14 < wMaxPacketSize 64，天然单包；ZLP 只在「缓冲区长度是 max packet 倍数且 `SHORT_PACKET_TERMINATE` 开启」时才发，本帧两条都不满足。
3. **对 OUT 挂起最可能的根因是「vcom 驱动私有初始化/线态未建立，设备桥接的 OUT 端点持续 NACK」**：标准 CDC 控制请求在本机 STALL，说明桥接不讲标准 CDC 控制通道；线态/开门走驱动私有 URB 或 vendor control，raw WinUSB 绕过后这一步缺失。次高可能是上一轮超时取消后管道残留 HALT、写排在残留请求之后。
4. **pipe policy 里只有 `PIPE_TRANSFER_TIMEOUT(0x03)`、`SHORT_PACKET_TERMINATE(0x01)`、`RESET_PIPE_ON_RESUME(0x09)` 作用于 OUT；`RAW_IO(0x07)`、`ALLOW_PARTIAL_READS(0x05)`、`IGNORE_SHORT_PACKETS(0x04)`、`AUTO_FLUSH(0x06)`、`AUTO_CLEAR_STALL(0x02)` 全部是 IN 侧策略，设到 OUT 上无效。** 复位管道是 `WinUsb_ResetPipe` API，不是 policy。
5. **传输层挂起与协议层 `0x55` 是两个独立问题**：修通 WinUSB 写不改变 `0x55`；COM 路径已经证明桥接硬件能应答。`0x55` 按本机实测只能确定为「帧未被接受」，具体校验项失败缺 970 BROM 反汇编，离线不可定位。

---

## 1. 本地源码 / 文档核查结论

### 1.1 各公开实现的通道与传输假设

| 实现（本地路径） | IDT 阶段通道 | OUT 写法 | IN 写法 | 单帧 transfer / 分包 / ZLP 假设 | 流控 |
|---|---|---|---|---|---|
| `k970unlock/hisi-idt.py` | pyserial 串口 | `self.s.write(data)` + `flushOutput()` | `self.s.read()` 单字节 | 串口字节流，无 USB transfer 概念；整帧一次 write | `dsrdtr=True, rtscts=True` |
| `k970unlock/imageflasher.py` | pyserial 串口 | `reset_output_buffer()` → `serial.write(整帧+CRC)` | `serial.read(1)` | 同上 | `dsrdtr=True, rtscts=True` |
| `k970unlock/k970unlock.py` | pyserial 串口 | `reset_output_buffer()` → `ser.write(帧+CRC)` | `ser.read(1)` | 同上 | `rtscts=False, dsrdtr=False`（刻意关硬件流控，注释：开着停顿重试会楔死 Windows 串口驱动） |
| `unzip_970/kirin_tool_src/VcomFlasher.cs`（Kirin-Tool） | `System.IO.Ports.SerialPort` | `WriteAsync(整帧)` → `FlushAsync()` | `ReadAsync(1)` | 同上；HEAD 固定 14B（12B 负载 + 2B CRC） | `Handshake=RequestToSend`，`DtrEnable=true`；ACK 校验被注释掉 |
| `unzip_970/kirin_tool_src/UsbDownloadService.cs` | 另一路 DBAdapter 串口（9600） | `port.Write` 按 0x1000 分段，HDLC `0x7E` 转义分帧 | 按 `0x7E` 边界收帧 | 大块分段，但仍是串口流；CRC 用 X25（与 IDT 链路不同算法） | 无握手 |
| 官方 IDT `DownloadBoot.dll`（`tools/B_IDT/...`） | `CVSerialComm`（COM 串口类，strings 含 `CreateFileW/PurgeComm/SetCommTimeouts`） | 串口 DCB/IOCTL | 串口 | 无 EP 直连，无 WinUSB/libusb/WritePipe 字符串 | — |
| PotatoNV GUI `Potato.ImageFlasher.dll`（`pnv/`） | `SerialPort`（strings 仅串口类，无 bulk/WinUSB 字符串） | 串口写 | 串口读 | 同上 | — |
| PotatoNV GUI `Potato.Fastboot.dll`（`pnv/`） | LibUsbDotNet，fastboot 模式专用 | libusb bulk | libusb bulk | 仅 fastboot 阶段，与 IDT 链路无关 | — |
| `k970unlock.py` fastboot 阶段（`18D1:D00D`） | libusb bulk | `ep_out.write(cmd)` | `ep_in.read(4096/512)` | 按方向遍历找 EP，**无固定端点地址假设** | — |
| 本地 WinUSB 尝试（`plan/usb_winusb.py`、`usb_winusb_init.py`） | WinUSB bulk `0x01` | `WinUsb_WritePipe(0x01, 14B)` | `WinUsb_ReadPipe(0x81, 512)` | 14B 整帧；未设任何 OUT policy；只设了两 EP 的 `PIPE_TRANSFER_TIMEOUT=3000` | 脚本里补了 CDC `SET_CONTROL_LINE_STATE/SET_LINE_CODING`，均 STALL(err 31) |

核查要点：

- **帧大小假设**：HEAD 14B = `FE 00 FF 01 | len4BE | addr4BE | CRC2BE`；DATA 帧 ≤1024B 载荷；TAIL 5B。所有参考实现都是「整帧一次串口写」，没有任何一份在 USB 层做分包、拼包或补 ZLP。
- **CRC 一致性**：IDT 链路 CRC = CCITT poly `0x1021`、init 0、两次零填充、大端附帧尾（`k970unlock/calc_crc`、`imageflasher.calc_crc`、`hisi-idt.crctable`、Kirin-Tool `Utils/Crc16.cs` 的 `CrcHqx` 四者数学等价）。`Crc16X25.cs` 属于 DBAdapter 另一路，不要混用。
- **写超时记录**：本地参考实现没有记录过 raw bulk 写超时；k970unlock 注释记录的是「串口硬件流控开启后停顿重试楔死 Windows 串口驱动」，属串口层故障，与本次 bulk OUT 挂起不同类。公开 XDA/GitHub 同类问题也都是 COM 口枚举/驱动签名问题（Code 39、COM 不存在、内存完整性拦截），未见绕过 vcom 直连 bulk 端点后写挂起的公开报告。
- **libusb 路径**：`usb_probe.py` 实测 `set_configuration` / `claim_interface` 返回 NOT_SUPPORTED，这是驱动绑定（当前绑 WinUSB 设备栈/被 vcom 占用）所致，不是设备返回；与 WinUSB 路径是两个独立观察。

### 1.2 主机侧驱动事实（`hw_usbvcom_driver/hw_usbvcom.inf`、`.sys`）

- INF 绑 `USB\VID_12d1&PID_3609`，Class=Ports（COM 口），服务名 `HSPL_usbvcom`，即华为私有 vcom 驱动。
- `.sys` strings 显示它是 Qualcomm 风格串口驱动：实现全套 `IOCTL_SERIAL_SET_DTR/CLR_DTR/SET_RTS/CLR_RTS/SET_HANDFLOW/...`，私有 URB 路径含 `RESET_IN/RESET_OUT`、`INT: NO_MEM Urb`、`INT: URB error`、`Set DTR on IOCTL_SERIAL_SET_HANDFLOW`。
- 即：**COM 打开时线态/开门由这个私有驱动经它自己的 URB（或 vendor control）序列完成**；序列内容不在公开源码里，反汇编 `.sys` 才能拿到。

### 1.3 客机侧实测记录（`plan/guest_out.txt`、`run_log.md`）

- 不提 DTR/RTS：3 s 静默；拉高后才回 `0x55`（`B|None|True|True => resp=55 ms=0` 等三条）。
- 合法 HEAD 帧（type 1/2、addr `0x22000`/`0x1000`、len `0x400`、start 帧）→ `0x55`，2–21 ms；未出现 `0x07`。
- CRC 变体（init FFFF / 无零填充 / 小端）→ 1500 ms 超时（静默）；乱字节 `01 02 03 04` → 静默。
- MRT（猎人 2022）首帧 `Write Boot1 / Send Flash order fail!!!`，软件拔插 ×3、物理拔插 ×1、Port=COM3/Auto 全部同错。

---

## 2. 逐项回答任务问题

### 2.1 BootROM 是否要求这 14 字节作为「单次 transfer」送达？

- **字节流层：不要求。** IDT 协议是 UART 式字节累加帧（按 seq/长度/CRC 校验），没有 USB transfer 概念；参考工具都是整帧一次串口写。
- **USB 层：桥接固件未公开，无法从源码确认。** 但客机 COM 路径证明：vcom 驱动把字节打成的任意 USB 包序列，桥接都能收并在 2–20 ms 内应答——桥接容忍分包。14B 在 WinUSB 下天然落在一个 64B 包内，不存在被拆成两个 transfer 的现实可能。
- 唯一需要留意的嵌入式 BROM 行为：部分实现要求帧字节间间隔足够小（断帧即丢弃）。USB 分包边界引入的间隔在 COM 路径同样存在，已被实测接受，不构成额外风险。

### 2.2 WinUSB 默认会不会拆包 / 附加 ZLP？

- **不拆**：一次 `WinUsb_WritePipe` 提交一次 USB transfer；缓冲区大于 wMaxPacketSize 时会在同一 transfer 内生成多个包，但本帧 14 < 64，单包完成。
- **不加 ZLP**：WinUSB 只在 `SHORT_PACKET_TERMINATE(0x01)=TRUE` 且缓冲区长度是端点 max packet 的倍数时，才在写后补一个 ZLP；本帧 14B 非倍数，默认 FALSE、甚至开启后都无差别。
- **IN 侧**：设备应答单字节本身就是短包，默认 WinUSB 读到短包即完成读取，不需要额外策略。

### 2.3 需要在 WinUSB 里设 RAW_IO / IGNORE_SHORT_PACKET_TERMINATION / 其他策略吗？

先给**官方 WinUSB pipe policy 编号表**（MS Learn，winusb.h），并纠正任务清单里的常量猜测：

| 编号 | 官方名称 | 作用方向 | 默认值 | 对本次 OUT 挂起是否相关 |
|---|---|---|---|---|
| 0x01 | `SHORT_PACKET_TERMINATE` | Bulk/Interrupt **OUT** | FALSE | 仅 OUT；长度为 max packet 倍数时写后补 ZLP。本帧无关 |
| 0x02 | `AUTO_CLEAR_STALL` | Bulk/Interrupt **IN** | FALSE | 否，IN 侧 |
| 0x03 | `PIPE_TRANSFER_TIMEOUT` | 双向 | 0（无限等待；控制管 5000） | 是，OUT 超时兜底 |
| 0x04 | `IGNORE_SHORT_PACKETS`（旧称 IGNORE_SHORT_PACKET_TERMINATION） | **IN** | FALSE | 否，IN 侧 |
| 0x05 | `ALLOW_PARTIAL_READS` | **IN** | TRUE | 否，IN 侧 |
| 0x06 | `AUTO_FLUSH` | **IN** | FALSE | 否，IN 侧 |
| 0x07 | `RAW_IO` | **IN** | FALSE | 否，IN 侧；任务清单把它列给 OUT 是错的 |
| 0x08 | `MAXIMUM_TRANSFER_SIZE` | 双向 | 只读 | 只读，可拿来核最大 transfer |
| 0x09 | `RESET_PIPE_ON_RESUME` | 双向 | FALSE | 否，仅挂起恢复场景 |
| — | `WinUsb_ResetPipe(handle, ep)` | API | — | 复位管道/清 HALT，不是 policy；任务清单写的 `RESET_PIPE=0x01` 不存在，0x01 是 SHORT_PACKET_TERMINATE |

结论：**OUT 侧没有「RAW_IO 类」策略可救；把 IN 侧策略（0x02/0x04/0x05/0x06/0x07）设到 `0x01` 上无效。** 真正可调的 OUT 参数只有 0x03 超时、0x01 ZLP 终止、0x09 恢复复位；管道卡死靠 `WinUsb_ResetPipe`。

### 2.4 EP `0x01/0x81` 的 bulk 用法是否与公开实现一致？

- 与本机描述符一致：`0x01` OUT bulk、`0x81` IN bulk、wMaxPacket 64、FullSpeed；无控制端点/中断端点。
- 但公开实现 IDT 阶段**根本不直连端点**；fastboot 阶段也是按方向遍历找 EP，无固定地址。**没有公开资料说明 12D1:3609 的 BROM 桥接把哪个端点当数据通道、开门前是否接受 bulk 写**——这正是 raw WinUSB 路径的证据缺口。

### 2.5 复核 `0x55` 本身的含义

**位型关系**：`0xAA = 10101010b`，`0x55 = 01010101b = ~0xAA`，即反相 ACK 位型，是自定义拒绝标记（不是 XMODEM 标准 NACK `0x15`）。

**taszk 伪码（980/990 反汇编，不能直接套 970）分支**：

```
cmd==0xFE:
  若 seq==0 且 msg_len==14 且 type∈{1,2}: 记录 len/addr
      addr==0x22000 → 0xAA
      否则 → 0x07
  否则 → 0x55
```

**本机实测对照（`guest_out.txt`）**：

| 实测 | 现象 | 与伪码的关系 |
|---|---|---|
| CRC 错（init FFFF / 无填充 / 小端） | 1500 ms 超时，静默 | 伪码说 CRC 错回 0x55；970 实测是丢弃/等待，说明 970 先验 CRC，不过不进 NACK 分支 |
| 乱字节 | 静默 | 首字节非 `0xFE` 被忽略，符合伪码 `next_seq==0` 忽略 |
| 合法帧、addr `0x1000` / len `0x400` / type 全扫 | 全 `0x55`，无 `0x07` | 两种可能：① 970 把所有拒绝统一回 `0x55`；② 帧在到达地址检查前就被前面的 sanity（seq 镜像、msg_len、type 集合）拒掉 |
| 不拉线态 | 静默 | 与 0x55 不同：门控未开，桥接/BROM 根本没看帧 |

**结论**：`0x55` 在本机证据下只能确定为「帧未被接受」；具体是 seq/长度/type/CRC/地址哪一项失败，缺 970 BROM 反汇编，离线不可定位。另需排除一种可能：`0x55` 是桥接层/串口透传层给的固定 NACK，并非 BROM 协议层回的。

---

## 3. 根因假设排序（WinUSB 写挂起，逐条：依据 / 如何验证 / 预期结果）

### H1（最高）vcom 私有初始化/线态未建立，OUT 端点持续 NACK

- **依据**：
  - 全部公开实现 + 官方 IDT dll 都经 COM；私有 vcom 驱动在打开端口时经私有 URB/vendor control 完成开门，序列未公开。
  - 标准 CDC 控制请求 `0x21/0x22`、`0x21/0x20` 在本机 STALL(err 31)，桥接不讲标准 CDC 控制通道；线态门控应答（客机：不提 DTR/RTS 静默，拉高才回 0x55）。
  - 症状吻合：`WritePipe` IO_PENDING 3 s 不完成、written=0；IN 读 200 ms 干净超时。若是 EP 已 STALL，传输一般返回 STALL 失败状态，而不是静默挂起；静默挂起 = 设备一直 NACK 该 OUT 传输。
- **验证**（只读，不发业务帧）：
  1. 反汇编/strings 复核 `hw_usbvcom.sys` attach/open 阶段发出的 setup packet（bmRequestType/bRequest/Value/Index/数据）与 DTR/RTS 私有 URB 序列；
  2. 用 `WinUsb_GetDescriptor` 类只读请求核对设备配置，不发业务帧；
  3. 对照客机 COM 路径：桥接硬件可应答，缺的是主机侧开门序列。
- **预期**：补齐等价开门/线态后，OUT 传输被接受（written=14），再读 `0x81` 拿到应答字节；序列缺失则继续 NACK 挂起。

### H2（次高）上一轮超时取消后管道残留 HALT / 残留未完成请求，新写排在其后

- **依据**：3 s 超时取消请求后，若未 `WinUsb_ResetPipe`，端点可能保持 HALT；`AUTO_CLEAR_STALL` 是 IN 侧策略，OUT 必须手动复位。本地 `usb_winusb.py` 流程写前未复位（`usb_winusb_init.py` 做了 ResetPipe 两 EP）。
- **验证**：初始化后先 `WinUsb_ResetPipe(0x01)`、`WinUsb_ResetPipe(0x81)`，等完成、确认无 pending IRP，再写。
- **预期**：残留 HALT 清除后写快速返回 written=14；若桥接仍 NACK，症状不变（与 H1 区分开）。

### H3（低）桥接要求 OUT 以 ZLP/短包结束，或要求 14B 落在单次 USB 包内

- **依据**：14 < 64，单包已满足；COM 路径 vcom 分包也被接受，桥接容忍分片；协议帧按字节流累加。
- **验证**：矩阵 M3 测 `SHORT_PACKET_TERMINATE` 开关；**不要手动补 ZLP**（补包会改变帧内容）。
- **预期**：无差别。

### H4（低）接口 / alternate / 配置绑定错位

- **依据**：描述符单接口 alt 0；WinUSB 自动 claim。libusb NOT_SUPPORTED 是驱动绑定现象，不是设备返回。
- **验证**：`WinUsb_QueryInterfaceSettings` 打印接口与 EP 描述符，与任务清单核对。
- **预期**：一致。

### H5（低）重叠 IO / 句柄复用缺陷

- **依据**：脚本每次调用新建 `OVERLAPPED` 与 manual-reset event，未见复用缺陷。
- **验证**：改同步调用（`WinUsb_WritePipe` 传 NULL overlapped）观察行为。
- **预期**：无差别。

### H6（背景，非传输层）芯片未真正进入 BootROM 下载态

- **依据**：`protocol_review.md` 2.2、MRT 首帧失败、`0x55` 泛化。这解释 COM 路径的 `0x55`；**不解释 WinUSB 写挂起**（挂起是传输层症状）。两者独立：即使 WinUSB 写通，帧仍可能被拒。

---

## 4. Pipe policy 实验矩阵（顺序与取值）

> 前提：本次只读分析，下列步骤为后续获批后执行的实验顺序；每步先做只读核对，再动 policy。所有 policy 调用 `WinUsb_SetPipePolicy(handle, ep, policy, length, value)`。

| 步 | 对象 | policy（编号） | 取值 | 目的 / 预期 |
|---|---|---|---|---|
| M0 只读 | `0x01` / `0x81` | `WinUsb_GetPipePolicy` 逐项读取；`WinUsb_QueryInterfaceSettings` 核对 EP 地址/方向/maxpkt/bInterval；记录 CreateFile 路径与 GUID | — | 建立基线，确认端点与描述符一致 |
| M1 复位管道 | `0x01` / `0x81` | `WinUsb_ResetPipe`（API，非 policy） | — | 清 HALT 与残留；等完成后确认无 pending IRP（对应 H2） |
| M2 超时 | `0x01` / `0x81` | `0x03 PIPE_TRANSFER_TIMEOUT` | 3000 ms（默认 0 = 无限等待） | 超时兜底；已做过，保留 |
| M3 OUT 终止包 | `0x01` | `0x01 SHORT_PACKET_TERMINATE` | 先 FALSE（默认）；若怀疑桥接要 ZLP 再测 TRUE | 14B 非倍数，理论无差别；禁止手动补 ZLP（对应 H3） |
| M4 恢复策略 | `0x01` / `0x81` | `0x09 RESET_PIPE_ON_RESUME` | FALSE（默认） | 仅挂起恢复场景需要，本次保持默认 |
| M5 IN 侧（备后续读应答，对 OUT 挂起无效） | `0x81` | `0x02 AUTO_CLEAR_STALL` = TRUE；可选 `0x07 RAW_IO` = TRUE；`0x05 ALLOW_PARTIAL_READS` 保持 TRUE；`0x04 IGNORE_SHORT_PACKETS` / `0x06 AUTO_FLUSH` 保持 FALSE | — | 仅在 IN 读出现 stall/短包误判时启用 |
| M6 未决项（最高优先） | 设备桥接 | 反汇编 `hw_usbvcom.sys` 提取 attach/open 阶段的 vendor setup packet 与线态 URB 序列；获批后在 WinUSB 路径用 `WinUsb_ControlTransfer` 等价复刻 | — | 对应 H1；未复刻前，raw WinUSB 不视为可用通道，COM/vcom 仍是唯一 proven 通道 |

**顺序原则**：M0 → M1 → M2 先排除管道残留与超时；M3/M4 属于低概率旁路；M5 不影响 OUT 挂起；M6 是真正需要补的证据缺口。不要在 M1 未复位前连发写请求，不要把 IN 侧策略写到 `0x01`。

---

## 5. 与现有结论的衔接 / 未决项

1. **传输层**：raw WinUSB bulk 写挂起最可能是缺 vcom 私有开门序列（H1），其次是管道残留（H2）；policy 调参对 OUT 挂起帮助有限，因为 OUT 侧可调策略很少。
2. **协议层**：`0x55` 是泛化拒绝；本机实测 CRC 失败走静默而非 0x55，说明 970 校验顺序与 980/990 伪码不同。要定位具体校验项，需要 970 BROM 反汇编或在真机按单变量变体（type/addr/len/字节序）逐项收应答。
3. **通道选择建议**：继续以 COM/vcom 为对照基准；raw WinUSB 路径在拿到 `.sys` 私有序列之前，不投入写帧尝试。
4. **物理前提未变**：未拆机、未短接 testpoint；两条独立链路（MRT、探针）都卡在首帧，芯片是否真在 BootROM 下载态仍是前置条件（见 `protocol_review.md` 2.2、`alt_route_research.md` §2.1）。

## 6. 本地证据清单

- `plan/k970unlock/hisi-idt.py`、`imageflasher.py`、`k970unlock.py`（IDT 串口链路 + fastboot libusb 链路）
- `plan/k970unlock/unzip_970/kirin_tool_src/VcomFlasher.cs`、`UsbDownloadService.cs`、`Crc16X25.cs`、`Crc16.cs`（Utils，IDT 链路）
- `plan/k970unlock/protocol_review.md`、`alt_route_research.md`、`README.md`
- `plan/usb_probe.py`、`usb_winusb.py`、`usb_winusb_init.py`（宿主机 WinUSB 尝试）
- `plan/guest_out.txt`、`plan/run_log.md`（客机 COM 实测与 MRT 首帧失败记录）
- `hw_usbvcom_driver/hw_usbvcom.inf`、`hw_usbvcom.sys`（私有 vcom 驱动）
- `tools/B_IDT/Image_Download_Tool_v2.0.0.9/DownloadBoot.dll`（官方 IDT 串口类，无 EP 直连字符串）
- `pnv/Potato.ImageFlasher.dll`（IDT 阶段仅 SerialPort）、`pnv/Potato.Fastboot.dll`（fastboot 阶段 LibUsbDotNet）
- 官方 policy 编号：MS Learn《WinUSB functions for pipe policy modification》；公开 XDA/GitHub 同类问题均为 COM 口枚举/驱动签名，无 bulk 写挂起报告
