# B 路线核验记录：IDT v2.0.0.9 原版 + VCE-AL00 Board Software

日期：2026-12-18

## 1. IDT v2.0.0.9 原版包获取

- 来源页：https://mohamedovic.com/download-huawei-flash-tool-idt/ → 按钮指向 AndroidFileHost：https://androidfilehost.com/?fid=4349826312261681288
- 取直链方式：AFH 页面 `download_id` + POST `https://androidfilehost.com/libs/otf/mirrors.otf.php`（`submit=submit&action=getdownloadmirrors&fid=4349826312261681288`），返回镜像 `https://aVA3.androidfilehost.com/dl/EidF8t8672JuNhyqmV01QQ/1797672736/4349826312261681288/IDT_Image_Download_Tool_V2.0.0.9.zip`（临时签名链接，会过期）
- 落盘：`tools\B_IDT\IDT_Image_Download_Tool_V2.0.0.9.zip`
- 大小：5,669,654 字节
- SHA256：`A24BFA519C2ACC6CBCB2D6449AEF55B1CED4B8113150979F82463DF0653B0D21`
- 内部文件日期：2014–2019（Credits.txt 写 "Packed by www.firmwarecare.com"）

## 2. Defender 扫描

`MpCmdRun.exe -Scan -ScanType 3 -File <zip> -DisableRemediation` → **found no threats**（exit 0）。

## 3. 解包内容（`tools\B_IDT\Image_Download_Tool_v2.0.0.9\`）

| 文件 | 大小 | SHA256 | 数字签名 |
|---|---|---|---|
| IDT.exe | 460,288 | C43D85861E14E227F265745790A2BE3DF98F5B4AEAD2163A755BEAB30313D5F0 | 未签名 |
| DownloadBoot.dll | 84,480 | 95047E402C74EDDF87C5E0E58732BCF9670721502221B165D6439757B3BD9B7A | 未签名 |
| DownloadFastboot.dll | 103,424 | E560E975ECD57B5704F3F22561EC239C6E906F4038374A41F28DEC3C997AD1CE | 未签名 |
| SparseModel.dll | 58,368 | 6641E51CC142800FF15902BCC936B0B6209E82478ABE5DC45B94795E098AA915 | 未签名 |
| USB Map.exe | 94,720 | 72C4AB8726DC73C05F6DDFCE2CDCEDEDAAE48AC290FEFB33350022E4B4F4E709 | 未签名 |
| calc_checksum.exe | 102,400 | 483C20BDE3D186FAC30215C54A3431A2634ABDF37FC9745A702E60EC7B8259F6 | 未签名 |

其他：IDT user manual.pdf、IDT Help.chm、IDTCfg.ini、AdbWinApi.dll、AdbWinUsbApi.dll、mfc100u.dll、msvcp100.dll、msvcr100.dll、DownloadBoot.lib、DownloadFastboot.lib、IDTLog\USB1 下两个 2019 年 FAIL 日志。

## 4. 内容核验（strings）

- IDT.exe：`IDT Version 2.0.0.9`、`Image Files (*.xml)|*.xml|...`、`Image XML File:`、`Download Setting`、`HUAWEI USB COM 1.0`、`Change Password...`、`Start Download`、`Continue downloading with Fastboot!`、`Start downloading with VCom!`
- DownloadBoot.dll：`HUAWEI USB COM 1.0`、`LoadBoot multi-download by COM.`、`VCom download successfully.`
- DownloadFastboot.dll：`HUAWEI USB COM 1.0`
- 两个 DLL **都没有** Kirin/970/960/VCE/Venice 字样 → 芯片/机型支持走外部 XML（Board Software）驱动，不是内建。
- IDTCfg.ini 关键项：
  - `Password=aad3aad2aac8aad2aad7aad2aad8aad4aad5`（加密口令字段；工具带密码设置/校验）
  - `UsbMapImagePath=...\HALABTECH_TEAM\HalabTech.xml`（打包者机器残留路径 → 印证必须选一个 XML 镜像文件才能下载）
- 结论：IDT 本体是原版工厂工具（未签名），能识别 HUAWEI USB COM 1.0 走 VCom/Fastboot 下载，但**没有可用 XML 就无法开始下载**，XML 来自 Board Software 包。

## 5. VCE-AL00 Board Software 付费源（目前唯一见到的原始板包）

iotrom 页面（2023-02-04 发布）：

- https://www.iotrom.com/6934.html —— 华为nova4(VCE-AL00)官方 1.0.0.47 版本工程固件烧片软件
  - 文件名：`Venice-BD 1.0.0.47_Board Software_general_9.0.0_r3_EMUI9.0.1_05022NML.zip`
  - 大小：1.53 GB；ROM 用途：救黑砖；适用：VCE 全系列
  - 价格：**10 鱼鳞**（站内虚拟币），页面有「立即购买」，购买后变「立即下载」
- https://www.iotrom.com/6936.html —— 华为nova4(VCE-AL00)官方 1.0.0.45 版本工程固件烧片软件
  - 文件名：`Venice-BD 1.0.0.45_Board Software_general_9.0.0_r3_EMUI9.0.1_05022NML.zip`
  - 大小：1.53 GB；价格：**10 鱼鳞**
- 站内免费区只有卡刷包（10.0.0.157/165/166/167、9.1.0.257、鸿蒙 102.0.0.216），不含 Board Software。
- 尚未查「鱼鳞」充值兑换比例（需注册/登录后查看充值页）。

## 6. 尚未完成

- 未运行 IDT.exe（按约定未确认前不动手机；且当前无 XML）。
- 未购买 iotrom Board Software（需用户决定是否花 10 鱼鳞）。
- 其他渠道（DC-Phoenix / SigmaKey 等）价格未取。