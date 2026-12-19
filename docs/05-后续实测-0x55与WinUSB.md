# 后续实测记录（VM 0x55 / 宿主机 WinUSB / vendor 探针 / 写超时）

整理：2026-12-19。本文补记 `run_log.md` 之后的一整轮排查。**全程没有向手机 flash 写过任何字节**，
所有上传只进 RAM，或仅是一帧 14 字节的 HEAD 探针。

## 0. 结论

1. Win7 客户机 COM3 用标准 IDT HEAD 帧 `FE 00 FF 01 | 00022000 | 00022000 | 85CD` 探测：**全部回 `0x55`（NACK）**；
   CRC 错→静默；改 type / addr / len / start 帧 / 不拉 DTR/RTS 等方式穷举后仍全是 `0x55`。
2. 宿主机 Win11 直接走 WinUSB（Zadig 把 `12D1:3609` 绑到 WinUSB，oem328.inf）：`CreateFile` / `WinUsb_Initialize` /
   `ResetPipe` 都成功，但 CDC 标准控制请求 **STALL**、`WinUsb_WritePipe(0x01, 14B)` **IO pending 超时（written=0）**、
   `ReadPipe(0x81)` 超时；pyusb 的 `set_configuration/claim_interface` 返回 NOT_SUPPORTED。
3. 按 `hw_usbvcom.sys` 逆向结论补发两条 vendor IN 探针（`0xC0/0xFE wValue=0 wIndex=0 wLength=4` 期望 `42 54 53 54`；
   `0xC0/0x81 wValue=1 wIndex=接口号 wLength=1` 期望 `01`）：**两条都 STALL（err31）** → 宿主机 WinUSB 路走完了。
4. 把设备 usbattach 回 VM 后，客户机写 HEAD 帧从"回 0x55"变成 **Write 超时（约 3–5 s）**；物理拔插数据线
   （设备重新枚举、VBox 重新 Captured、COM3 仍在）后仍是写超时。判读：设备疑似被半截传输楔住，
   USB 拔插不给 SoC 断电，需要拆机断电（或短接 testpoint 重来）→ 本次止损收手。

## 1. 客户机（Win7 x64 VM，COM3 / hw_usbvcom）阶段

- 标准 HEAD 帧（14 字节）：`FE 00 FF 01 00 02 20 00 00 02 20 00 85 CD`，期望 ACK `0xAA`。
- 实测回包：`0x55`（NACK）。
- 穷举过的变体（全部 `0x55` 或静默）：
  - 故意算错 CRC → **静默**（不回 0x55）；
  - type 0..255 全扫 → 全 0x55；
  - addr 改 0x1000；len 改 0x400；发 start 帧；不拉 DTR/RTS → 无响应 / 仍 0x55；
  - 物理拔插后再发 → 仍 0x55（回包约 8 ms）。
- 结论：不是 CRC/帧格式的问题，像是 BootROM 在帧头校验更早的阶段就统一拒绝，或芯片并未真正处在可接受上传的 BootROM 态。

## 2. 宿主机 Win11 阶段

### 2.1 原厂 hw_usbvcom 驱动（2.0.5.0，oem304.inf）

- COM3 `WriteFile` 全部超时；设备状态实为 `CM_PROB_DRIVER_FAILED_LOAD`（HVCI 拦截驱动加载，关 HVCI 重启后才可用）。
- 之后把设备用 Zadig 2.9 改绑 **WinUSB**（oem328.inf，libwdi，DeviceInterfaceGUID `{5C580B2C-A469-4BD1-9691-8C8B644F17F4}`）。

### 2.2 WinUSB 直连（脚本 `scripts/host/usb_winusb*.py`）

- `CreateFile` / `WinUsb_Initialize` / `ResetPipe` OK；
- CDC 标准控制请求 STALL；
- `WinUsb_WritePipe(0x01, 14B)` → IO pending 3 s 超时，written=0；`ReadPipe(0x81)` 超时；
- pyusb / libusb 的 `set_configuration` / `claim_interface` 返回 NOT_SUPPORTED；
- 驱动替换后设备一度被 VBox USB 过滤器重新 Captured（新 usbhost UUID `d2660c80-fa2e-43ef-a4c0-2051bea5d18c`，旧 `85bc5b11-…` 失效），`usbdetach` 才回到宿主机。

### 2.3 vendor IN 探针（脚本 `scripts/host/usb_winusb_probes.py`）

依据 `docs/mma/A_hw_usbvcom_analysis.md`：`hw_usbvcom.sys` 的 Open 路径不发控制请求，挂载 StartDevice 会发两条 vendor IN 探针。

| 探针 | Setup | 期望 | 实测 |
|---|---|---|---|
| 1 | `0xC0 / 0xFE / wValue=0 / wIndex=0 / wLength=4` | `42 54 53 54` ("BTST") | **STALL (err31)** |
| 2 | `0xC0 / 0x81 / wValue=1 / wIndex=接口号 / wLength=1` | `0x01` | **STALL (err31)** |

两条都 STALL → 绑定/控制面不接受 WinUSB 这一路，探针失败后没有再发 HEAD 帧。

### 2.4 回到客户机之后

- `VBoxManage usbattach` 把设备交回 `Win7-Huawei`（usbhost UUID `d2660c80-…`）；重启宿主 4599/4600 监听与客户机 agent 轮询。
- 客户机里再发 HEAD 帧：**Write 超时**（4092 → 4012 ms 等），不再是回 0x55。用 WMI 关串口失败；GC 释放旧 SerialPort 句柄后仍超时。
- 用户物理拔插数据线：设备消失 → 插回后 VBox 重新 Captured（usbhost UUID `d0032a03-bc2b-4ec3-bc8f-550b59b6c9f1`），客户机
  `HUAWEI USB COM 1.0 (COM3) OK`；再发 HEAD 两次（12:06:35 写 3031 ms、12:07:04 写 5011 ms）→ **全部"写入超时"**。
- 判读：设备疑似被半截传输楔住。`k970unlock` README 也提示：串口停滞重试会把 Windows 串口驱动楔死，
  必须**物理断电（拆机断电 + 重新短接 testpoint）**，USB 拔插不给 SoC 断电（`docs/protocol_review.md` 亦作同向判断）。
- 下一步（未执行）：拆机短接/断电 → 送修或止损。用户选择止损收手，不再碰手机。

## 3. 关键证据与对照

- 四份 `hw_usbvcom.sys`（仓库 / 主机 / 驱动 ISO / 官方包）逐字节相同：223,232 B，SHA256
  `568f5be4931299c6accd13178441d107c8ad96bbf77ce242cb53438cfdcd56d7`；"2.0.5.0" 是 INF DriverVer，
  "2.0.6.725" 是 sys 内部构建串，并非两个版本。
- `docs/mma/` 五份只读分析：A 驱动逆向、B 协议层根因、C 开源实现调研、D 路线评估、E VM 工程差异。
- 开源侧调研（联网检索）结论：现成开源项目里**没有**能直接解掉 `0x55` / 写超时的实现；最接近的 k970unlock
  （MIT，0.9.0）只做解锁不做刷机，且明确 BootROM 串口要关 RTS/CTS 流控、停滞后需断电重短接。