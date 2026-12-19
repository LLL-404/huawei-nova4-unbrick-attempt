# Kirin 970 BootROM IDT 上传协议 —— 源码精读与排错方案

> 范围：纯分析，不向 COM3 发帧。
> 依据源码：`k970unlock.py`、`imageflasher.py`（PotatoNV-crossplatform）、`hisi-idt.py`（96boards HiKey970）；公开分析：taszk.io CVE-2021-22434、BlackHat USA 21《How To Tame Your Unicorn》。
> 现场：nova4 VCE-AL00（麒麟 970）黑砖，未拆机，插线枚举 `12D1:3609`（HUAWEI USB COM 1.0），Win7 客户机 COM3，hw_usbvcom 驱动已装。

---

## 0. 结论摘要

1. **探针那条 head 帧的字节布局与 CRC 算术都与参考实现一致**：帧结构 `FE | seq | ~seq | type | len4BE | addr4BE | CRC2BE`，复算 CRC = `85 CD`，与探针发出的一致；start 帧 `47 E5` 同样复算吻合。**0x55 不能归因于 CRC 算错或帧序/type 填错。**
2. 按公开伪码：`0xAA` = 合法 head；`0x07` = 帧头校验过但地址不是 `0x22000`；`0x55` = 帧头校验没过（seq/长度/type/CRC 之一）。探针的 start 帧地址 `0x201`（≠`0x22000`）若帧头已过应回 `0x07`，实测回 `0x55`，说明卡在更靠前的检查，或这颗 970 BootROM 把所有拒绝统一回 `0x55`。
3. **最优先排查方向不是协议字节，而是芯片是否真的进入了 BootROM 下载态**：现场未拆机、未短接 testpoint；另一条独立路线（猎人 MRT）也在第一帧 `Send Flash order fail!!!` 失败，两侧都卡在首帧，提示芯片没按 BootROM 协议应答。
4. 参考三工具的帧格式、CRC、分片顺序已在下文逐项对齐；ACK 之后的完整上传链（xloader→uce→fastboot）、PS 2.0 实现要点、VBox 第二条 USB 过滤器命令、后续 fastboot 工具见第 5–8 节。

---

## 1. 源码事实对齐

### 1.1 三张镜像的顺序与地址（`k970unlock.py` GOOD_ORDER）

| 顺序 | 镜像 | 加载地址 | 角色 |
|---|---|---|---|
| 1 | `xloader.img` | `0x00022000` | 首段，BootROM 直接接收 |
| 2 | `uce.img` | `0x60049000` | xloader 接管后接收 |
| 3 | `fastboot.img` | `0x16800000` | 工厂 fastboot 层 |

- 镜像必须取自 PotatoNV-next v2.2.1 的 `bootloaders/hisi970`（**不是** `hisi970_V2`，V2 是另一 build，地址/槽位对不上）；上传前按 SHA-1 核验：
  - xloader `9b02bbc87743b18b4ed8f151959f11b9bea9dc0f`
  - uce `3654556fbb158a55fd1a221bd161939757311362`
  - fastboot `c2968fc1e4f002978d9fd91ff9bff6844049da75`
- **本地 `pnv\bootloaders\` 下只有 hisi620/620c/65x_a/65x_b/950/960，缺 hisi970 三张镜像**；备齐并核验前不能走真实上传。

### 1.2 协议常量（`k970unlock.py` / `imageflasher.py` / `hisi-idt.py`）

| 项 | 值 | 出处 |
|---|---|---|
| 波特率 | 115200，8N1 | 三工具一致 |
| 单数据帧上限 | `0x400` = 1024 B | `MAX_DATA` / `MAX_DATA_LEN` |
| HEAD 命令 | `0xFE` | `HEAD = FE 00 FF 01` |
| DATA 命令 | `0xDA` | |
| TAIL 命令 | `0xED` | |
| INQUIRE 命令 | `0xCD` | 白帽 XMODEM 表列出；参考工具均不主动发 |
| ACK | `0xAA` | |
| 地址错 | `0x07` | taszk 伪码 |
| NACK（帧头校验失败） | `0x55` | taszk 伪码 |
| ACK 超时 | 8.0 s | `ACK_TO`（BootROM 中途可能停顿数秒） |
| HEAD 重试 | 4 次 | `head_frame` |
| DATA 重试 | 3 次 | `upload_one` |
| 镜像间隔 | 1.5 s | `upload_chain` |
| 掉线恢复 | 关端口 → 等 2 s → 重开 → 重发当前镜像 | `upload_chain` |

### 1.3 CRC 算法核对

`k970unlock.py` / `imageflasher.py` 用 `binascii.crc_hqx`（CRC-16/CCITT，poly `0x1021`，初值 0，非反射）；`hisi-idt.py` 用同多项式的 256 项查表法。**两法数学等价**，已对探针两帧复算：

| 帧 | 负载（CRC 前 12 B） | 复算 CRC | 探针所发 |
|---|---|---|---|
| head | `FE 00 FF 01 00 02 20 00 00 02 20 00` | `85 CD` | `85 CD` ✓ |
| start | `FE 00 FF 01 00 00 00 04 00 00 02 01` | `47 E5` | `47 E5` ✓ |

- 函数尾部的两次「零填充」迭代在该实现下是恒等操作，不改变最终 CRC（随机样本验证 fill 与 plain 结果一致）。
- CRC 两字节**大端**附在帧尾。

---

## 2. 探针 head 帧逐字节核对

探针帧：`FE 00 FF 01 00 02 20 00 00 02 20 00 85 CD`

| 偏移 | 字节 | 字段 | 核对结论 |
|---|---|---|---|
| 0 | `FE` | 命令字 head | ✓ 符合 `0xFE` |
| 1 | `00` | seq | ✓ 首包 seq=0（伪码 sanity 要求 seq==0） |
| 2 | `FF` | ~seq | ✓ `~0x00 = 0xFF` |
| 3 | `01` | file-type | ✓ 合法集合 {1, 2} |
| 4–7 | `00 02 20 00` | 文件长度，大端 = `0x00022000`（139264） | 字节序 ✓ 与参考实现一致；**数值是探针自填，真实上传应填镜像实际字节数** |
| 8–11 | `00 02 20 00` | 下载地址，大端 = `0x00022000` | ✓ 首包允许地址就是 `0x22000` |
| 12–13 | `85 CD` | CRC16，大端 | ✓ 复算吻合 |

**type 是 1 还是 2**：参考工具 HEAD 固定 `0x01`；公开伪码允许 `{1, 2}`。本地 `hisi960` manifest 的 `bootloader type="2"` 提示不同代际可能用 2，但 970 参考链（hisi-idt hi3660 / k970unlock）用 1。type 变体见第 4 节。

### 2.1 为什么回 0x55（对照伪码）

taszk 伪码的分支顺序：

```
cmd == 0xFE:
  若 seq==0 且 msg_len==14 且 (type-1) 合法:
      记录 length / address
      若 address == 0x22000: 初始化状态 → 回 0xAA
      否则: → 回 0x07（地址错）
  否则: → 回 0x55（NACK）
```

- 探针 head 地址就是 `0x22000`，结构上应走到 `0xAA`；实测 `0x55`。
- 探针 start 帧地址 `0x201`（≠`0x22000`），若帧头校验通过应回 `0x07`；实测也是 `0x55`。
- 推论：拒绝发生在「地址检查」之前，即帧头 sanity（或 CRC 核验）未过；**但这是 980/990 上反汇编的伪码，970 这一代的校验项偏移/分组可能不同**，不能直接把 980/990 的分支语义套到 970 上。

### 2.2 分级假设（按可能性排序）

1. **芯片未真正进入 BootROM 下载态（最可能）。** 未拆机、未短接 testpoint；12D1:3609 可能是另一路恢复/串口枚举。MRT 在同一芯片上同样首帧失败（`Send Flash order fail!!!`，5 次含物理拔插），两条独立链路都卡在第一帧。进下载态的物理条件需先确认：testpoint 是否短接到地、电池排线是否插回、电量/红灯状态、是否需要先彻底掉电再插线。
2. **970 BootROM 协议变体与参考工具不一致。** 参考实现源自 hi3660（hisi-idt）、960/970 工具链（imageflasher）与 980/990 分析（taszk）；970 头部字段偏移、长度判定或校验项可能另有约定。无 970 BootROM 反汇编前，具体卡在哪个校验项无法离线定位。
3. **CRC 变体不匹配。** 参考三法彼此一致，但 BootROM 实际 CRC 可能用不同初值/多项式/输出异或。当前探针 CRC 与参考一致；若第 4 节变体全部仍回 `0x55`，再把 CRC 变体列入排查。
4. **串口链路截断/重组。** 不提 DTR 时静默、提 DTR/RTS 后才有应答，说明通道由 DTR 门控；若 14 字节在 USB 转串途中被分片/丢字节，BootROM 侧 `msg_len` 不等于 14，也会回 `0x55`。需要在设备侧确认 14 字节完整到达。

### 2.3 快速自检方法（不落地 .py 文件）

**宿主机 `python -c` 单行**（已验证输出；host 有 Python 3.13）：复算探针帧、生成头/数据/尾帧。

```powershell
python -c "import binascii
def crc(d,c=0):
    for ch in d: c=((c<<8)|ch)^binascii.crc_hqx(bytes([(c>>8)&0xFF]),0)
    for _ in range(2): c=((c<<8)|0)^binascii.crc_hqx(bytes([(c>>8)&0xFF]),0)
    return c&0xFFFF
def head(L,a):
    f=bytes([0xFE,0,0xFF,1])+L.to_bytes(4,'big')+a.to_bytes(4,'big'); return f+crc(f).to_bytes(2,'big')
def data(s,p):
    f=bytes([0xDA,s&0xFF,(~s)&0xFF])+p; return f+crc(f).to_bytes(2,'big')
def tail(s):
    f=bytes([0xED,s&0xFF,(~s)&0xFF]); return f+crc(f).to_bytes(2,'big')
print(head(0x22000,0x22000).hex())
print(head(0x1D400,0x22000).hex())
print(len(data(1,bytes(1024))), tail(2).hex())"
```

已验证结果：
- `head(0x22000,0x22000)` → `fe00ff01000220000002200085cd`（即探针帧，CRC `85cd`）
- `head(0x1D400,0x22000)` → `fe00ff010001d40000022000ca52`
- 数据帧长 = 3 + 1024 + 2 = **1029 B**；尾帧 `ed02fdbab0`（5 B）

**客户机 PS 2.0 内联 CRC**（查表法，等价 hisi-idt；已验证对探针两帧输出 `85CD` / `47E5`）：

```powershell
$tbl = New-Object "int[]" 256
for ($n=0; $n -lt 256; $n++) {
  $c = $n -shl 8
  for ($b=0; $b -lt 8; $b++) {
    if ($c -band 0x8000) { $c = (($c -shl 1) -bxor 0x1021) -band 0xFFFF } else { $c = ($c -shl 1) -band 0xFFFF }
  }
  $tbl[$n] = $c
}
function Crc16([byte[]]$data) {
  $crc = 0
  foreach ($ch in $data) {
    $crc = (((($crc -shl 8) -bor $ch) -band 0xFFFF) -bxor $tbl[($crc -shr 8) -band 0xFF])
  }
  for ($i=0; $i -lt 2; $i++) { $crc = ((($crc -shl 8) -band 0xFFFF) -bxor $tbl[($crc -shr 8) -band 0xFF]) }
  return $crc -band 0xFFFF
}
$head = [byte[]](0xFE,0x00,0xFF,0x01,0x00,0x02,0x20,0x00,0x00,0x02,0x20,0x00)
"{0:X4}" -f (Crc16 $head)   # 期望 85CD
```

---

## 3. 帧格式（ACK 后真实上传用）

### 3.1 HEAD 帧（14 B = 12 B 负载 + 2 B CRC）

```
FE | seq=00 | ~seq=FF | type | len(4,BE) | addr(4,BE) | CRC(2,BE)
```

### 3.2 DATA 帧（3 B 头 + ≤1024 B 载荷 + 2 B CRC）

```
DA | seq(1B) | ~seq(1B) | payload(≤0x400) | CRC(2,BE)
```
- seq 从 1 递增，`~seq = (~seq) & 0xFF`。
- 每帧载荷满 1024 B，最后一帧可不足 1024 B。

### 3.3 TAIL 帧（5 B）

```
ED | (seq+1) | ~(seq+1) | CRC(2,BE)
```

### 3.4 INQUIRE 帧（白帽表中的 `0xCD`，参考工具未用，仅作排查变体）

```
CD | seq | ~seq | CRC(2,BE)
```

---

## 4. 可试帧变体与安全边界

### 4.1 安全边界（先读）

- 本阶段全部是 **RAM 下载帧**：数据写到 `file_download_addr + 0x400 × latest_seq`，**不写 flash**。
- **HEAD 未回 `0xAA` 之前，绝不发 `0xDA` 数据帧。** 数据帧只在 head 被接受后才有意义。
- 错误地址/半截传输只会把芯片楔在 RAM 态；恢复方式是掉电、重新进下载态，不会因此变砖。任何 flash 擦写/刷写命令都不在本阶段。
- 每次只改一个变量，记录应答字节与耗时，便于定位是哪一项被拒。

### 4.2 变体清单（按推荐顺序）

| # | 变体 | 改动 | 期望判读 |
|---|---|---|---|
| A | type 改 `0x02` | 帧头第 4 字节 `01 → 02`，其余同探针 head | 回 `0xAA` = type 问题；仍 `0x55` 排除 type |
| B | 地址保持 `0x22000`，长度填真实 xloader 大小 | 拿到镜像后用真实字节数填 len | 回 `0xAA` = 之前长度校验未过；回 `0x07` 才是地址问题 |
| C | hisi-idt 原型 start 帧 | `FE 00 FF 01 00 00 00 04 00 00 02 01` + CRC `47 E5`（已复算） | 对照探针已测：回 `0x55` |
| D | INQUIRE 帧 `0xCD` | `CD 00 FF` + CRC，先于 head 发一次 | 若设备主动吐出字节，说明会话需要 inquire 触发 |
| E | len/addr 改小端 | 仅排查字节序；参考实现是大端 | 回 `0xAA` = 字节序问题（概率低） |
| F | 链路完整性确认 | 提 DTR/RTS、Handshake=None，发 14 B 后在设备侧确认无截断 | 排除 USB 转串分片导致 `msg_len≠14` |

### 4.3 应答判读表

| 应答 | 含义 | 下一步 |
|---|---|---|
| `0xAA` | 帧被接受 | 继续 DATA 帧序列 |
| `0x07` | 帧头/CRC 过，地址不对 | 帧格式已 OK，改地址；首包必须 `0x22000` |
| `0x55` | 帧头校验未过（seq/长度/type/CRC） | 回到第 2.2 节假设排查 |
| 超时静默 | 链路未起 / 会话未进入下载态 / DTR 未拉高 | 先确认物理下载态与串口门控 |

---

## 5. 完整上传流程（HEAD 被 ACK 之后）

### 5.1 单张镜像上传（`upload_one` 流程）

1. **HEAD**：`FE 00 FF 01 | len(4,BE) | addr(4,BE) | CRC(2,BE)`，重试至多 4 次，等 `0xAA`。
2. **DATA 循环**：按 1024 B 切片，seq 从 1 递增；每帧 `DA | seq | ~seq | payload | CRC`，重试至多 3 次，每帧等 `0xAA`。
3. **TAIL**：`ED | seq+1 | ~(seq+1) | CRC`；超时仅 0.01 s（尾帧不需要长等）。
4. 一张镜像结束后 **间隔 1.5 s** 再发下一张。

### 5.2 三张镜像链（`upload_chain` 顺序，不可换地址/换序）

1. `xloader.img` → `0x22000`
2. （间隔 1.5 s）`uce.img` → `0x60049000`
3. （间隔 1.5 s）`fastboot.img` → `0x16800000`

> 注意：第 2、3 张 head 地址 ≠ `0x22000`。按 980/990 伪码这会回 `0x07`；970 链路上首段 xloader 接管后由其自身 XMODEM 层接收 uce/fastboot，这是 proven 顺序，**不要自行改地址或调序**。

### 5.3 异常恢复

- 单帧超时/非 ACK：按上述重试次数重发当前帧。
- 端口掉线/读写出错：关闭端口 → 等 2 s → 重开 → **重发当前整张镜像**（从该镜像 HEAD 重来，不续传半截）。
- 上传期间禁止拔线、禁止中断；半截传输会楔死芯片，需掉电重进下载态。

---

## 6. Win7 x64 客户机 PowerShell 2.0 实现要点

### 6.1 串口参数

```powershell
$port = New-Object System.IO.Ports.SerialPort
$port.PortName = 'COM3'          # 以客户机设备管理器为准，客户机口号可能不等于主机 COM3
$port.BaudRate = 115200
$port.DataBits = 8
$port.Parity   = [System.IO.Ports.Parity]::None
$port.StopBits = [System.IO.Ports.StopBits]::One
$port.Handshake = [System.IO.Ports.Handshake]::None
$port.DtrEnable = $true          # 探针实测：不提 DTR 通道静默，必须拉高
$port.RtsEnable = $true
$port.ReadTimeout  = 8000        # ACK 超时 8 s
$port.WriteTimeout = 8000
$port.Open()
```

### 6.2 实现纪律

- **流控取「Handshake=None + 手动拉高 DTR/RTS」**：参考工具之间有分歧——hisi-idt/imageflasher 开 `rtscts/dsrdtr`，k970unlock 刻意关硬件流控（开着时一次停顿重试会楔死 Windows 串口驱动，恢复要重新短接）。取后者：不握手，但 DTR/RTS 线拉高。
- **按字节读 ACK**：用 `$port.Read($buf,0,1)` 读单字节；不要用 `ReadExisting()` 走字符串编码，避免字节被编码层污染。
- 发每帧前 `$port.DiscardInBuffer(); $port.DiscardOutBuffer()` 清残留。
- 帧字节用 `[byte[]]` 组装后 `$port.Write($buf,0,$buf.Length)`；CRC 用第 2.3 节 PS 查表函数。
- 应答分类：`0xAA` 过；`0x07` 地址错；`0x55` 帧头错；超时抛 `TimeoutException` → 走 5.3 恢复流程。
- **PS 2.0 语法约束**：没有 `[Convert]::ToHexString`，hex 手动拼；没有三元运算符；不要用 PS7 链式/新枚举语法。
- 端口用完 `$port.Close()`；重开前确保旧句柄已释放。

### 6.3 探针已确认的串口行为

- `Handshake=None` + `DtrEnable=RtsEnable=True` → 对合法帧回 `0x55`；`RequestToSend` / `RequestToSendXOnXOff` 握手模式同样回 `0x55`。
- 不提 DTR/RTS → 3 s 超时静默。
- 乱字节（`01 02 03 04`）→ 静默（未进入 head 分支，被 `next_seq==0` 忽略）。

---

## 7. 上传成功后的设备形态与 USB 过滤器

### 7.1 预期枚举

- 三张镜像链跑完后，设备从 RAM 里的工厂 fastboot 启动，枚举为 **`18D1:D00D`**（FB_VID/FB_PID），**屏幕保持黑屏属正常**。
- 此时 BootROM 串口 `12D1:3609` 消失，换成 fastboot 接口。

### 7.2 必须提前补第二条 VBox 过滤器

现有过滤器只抓 `12d1:3609`（索引 0）。设备切到 `18D1:D00D` 后，若没有第二条过滤器，VirtualBox 不会把新设备直通进客户机，会落回主机。

宿主机 PowerShell（VBoxManage）：

```powershell
# 先核对现有过滤器与索引
VBoxManage list usbfilters

# 追加 fastboot 过滤器（索引 1，避开已占用的 0）
VBoxManage usbfilter add 1 --target Win7-Huawei `
  --name "Fastboot 18D1:D00D" --active yes `
  --vendorid 0x18d1 --productid 0xd00d
```

- `--target` 用虚拟机名 `Win7-Huawei`（机器级过滤器）。
- 过滤器在设备上线前加好即可；设备重新枚举时自动匹配接管。
- 复核：`VBoxManage showvminfo "Win7-Huawei" --machinereadable` 应能看到两条 `USBFilter`。

### 7.3 后续 fastboot 交互工具

- **标准 fastboot**：Android SDK platform-tools 的 `fastboot.exe` 可对话普通 fastboot 命令（`getvar product`、`reboot` 等）。
- **私有命令**：工厂 fastboot 额外支持 `upload_memory:<addr>:<len>`、`upload_storage:<start>:<len>`、`oem write@<addr>@<val>`、`oem read@<addr>@<val>`；k970unlock 的 `FB` 类走 raw libusb 直接发这些命令。
- **驱动绑定**：若设备管理器认到 `18D1:D00D` 但工具看不到，多为 libusb/WinUSB 未能 claim；用 Zadig 给该 USB ID 绑 WinUSB（事后在设备管理器回退驱动即可）。
- 连上后先 `fastboot getvar product`，返回应含 `kirin970`；任何写操作前先备份 NVME / OEMINFO。

---

## 8. 未决事项与风险

1. **缺 970 BootROM 反汇编**：`0x55` 具体校验项（seq 对、msg_len、type、CRC 变体、字段偏移）无法离线定位；第 4 节变体按单变量逐项试，用应答字节反推。
2. **本地缺 hisi970 三张镜像**（`pnv\bootloaders\` 无 hisi970 目录）；备齐并按第 1.1 节 SHA-1 核验前，不进行真实上传。
3. **物理下载态是前置条件**：未短接 testpoint 的枚举不应默认视为 BootROM 下载态；MRT 首帧失败与探针 `0x55` 都应先回到物理条件排查（短接、电池排线、电量、彻底掉电重进、数据线/直连口）。
4. 本阶段不写 flash；任何擦除/刷写/FRP 清除按钮在协议链路跑通、备份完成前都不触碰。
