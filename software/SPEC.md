# 拯救者 R9000P 2023 迪特·拉姆斯风压散热器 — 软件架构与接口规格（SPEC）

> **硬件平台**：V5.10 3D 外壳 × V2.8 终极投产版四合一扩展母板（`hardware/Legion_R9000P_Carrier_V2_8.epro`）  
> **主控模组**：欣薇 `ESP32-S3-DevKitC-1 N16R8`（16MB Quad Flash + 8MB Octal PSRAM，CH343 USB-UART）  
> **固件版本**：`v1.0.0`

---

## 一、技术栈选型与论证

本项目选用 **方案 2：PlatformIO（pioarduino `espressif32@55.3.311` / Arduino-ESP32 `3.3.11` / ESP-IDF `5.5.5`）C++17 + LVGL 8.4 + NimBLE-Arduino 2.6 + Home Assistant MQTT 自动发现 + 本地 HTTP REST API & Web 控台 + 单文件 Web Bluetooth**，理由如下：

| 对比维度 | 选定方案（PlatformIO C++17） | ESPHome YAML 方案 |
| :--- | :--- | :--- |
| **本地真实编译验证** | 本机已预装 PlatformIO 6.2.0 + `esp32-s3-devkitc1-n16r8` + GCC 14.2，可 100% 实机编译产出 `.bin` 并运行主机 C++ 单元测试 | 需额外拉取 ESPHome + ESP-IDF 全量工具链 |
| **复杂温控与防拍频引擎** | 纯 C++ 独立模块 `ControlEngine`，精确实现查表插值、`±2°C` 迟滞、`≤6%/s` 斜率限速、双扇错频 `0%/100%` 对齐、`500ms 40%` 起转脉冲、5s 堵转与 30s 看门狗，且支持主机端 `-Wall -Wextra -Werror` 自动化测试 | 需编写大量脆弱 YAML lambda，难做边界回归测试 |
| **原生 BLE 5.0 离线直连** | 内置 NimBLE GATT 完整服务（遥测 Notify / 控制 Write / Wi-Fi+MQTT 配网），配合 `web_ble/index.html` 在无 Wi-Fi/无 HA 下浏览器直控并推温度 | 仅支持 Improv BLE 配网，不支持自定义 Web Bluetooth 实时仪表与控台 |
| **Home Assistant 完整接入** | 标准 HA MQTT Auto-Discovery（1536B 缓冲 + LWT 在线状态），自动注册 `fan / select / light / number / switch / sensor / binary_sensor` 共 16 个实体，零 YAML | 原生 API 接入便捷，但离线/免 HA 场景弱 |
| **免 HA 直推 R9000P 温度** | 内置本地 HTTP `POST /api/temp` + mDNS `legion-cooler.local` + BLE Write + USB-UART `TEMP:`，Windows 端零依赖直推 | 需依赖 HA 转发或额外配置 HTTP component |

---

## 二、V2.8 扩展母板精确引脚定义（GPIO 映射 100% 兼容，直驱 8-Pin 屏板载 S8050）（`.epro` 网表实测逐针核验）

已直接解析 `hardware/Legion_R9000P_Carrier_V2_8.epro` 内 `.epcb` 全部 `PAD_NET` 记录逐针核验，**严禁占用八线 Octal PSRAM 引脚 `GPIO35~37`**：

| 外设模块 | 接插件与实测线序 | 信号网络名 | ESP32-S3 GPIO | 电气与固件驱动要点 |
| :--- | :--- | :--- | :---: | :--- |
| **左风扇 FAN1** | `J_FAN1` (`Molex 47053-1000`)<br>`1:GND 2:12V 3:FG 4:PWM` | `MCU_PWM1` | **`GPIO1`** | `330Ω` + `2N7000` (满压 3.3V Vgs) (`Q1`) 开漏反相驱动，`10kΩ` 下拉；LEDC **25 kHz / 10-bit** + `ledcOutputInvert(1, true)` |
| | | `FAN1_FG` | **`GPIO42`** | 板载 `10kΩ` 上拉至 `3.3V`，`INPUT_PULLUP` 下降沿中断 + `120μs` 消抖，**2 脉冲/转**（`RPM = Hz × 30`） |
| **右风扇 FAN2** | `J_FAN2` (`Molex 47053-1000`)<br>`1:GND 2:12V 3:FG 4:PWM` | `MCU_PWM2` | **`GPIO2`** | 同左扇，`2N7000` (`Q2`) 反相驱动，**25 kHz 反相 PWM** |
| | | `FAN2_FG` | **`GPIO41`** | 板载 `10kΩ` 上拉至 `3.3V`，2 脉冲/转 |
| **左扇 ARGB1** | `J_ARGB1` (`4P 拔第3针`)<br>`1:5V 2:DATA 3:NC 4:GND` | `MCU_ARGB1` | **`GPIO40`** | `SN74AHCT125N (DIP-14)` (`U_LVL` 通道 1) **同相** 3.3V→5V + `330Ω`，独立硬件 RMT TX（10 MHz tick），`GRB` |
| **右扇 ARGB2** | `J_ARGB2` (`4P 拔第3针`)<br>`1:5V 2:DATA 3:NC 4:GND` | `MCU_ARGB2` | **`GPIO39`** | `SN74AHCT125N (DIP-14)` (`U_LVL` 通道 2) **同相** 3.3V→5V + `330Ω`，独立硬件 RMT TX，`GRB` |
| **1.8" ST7735** | `J_TFT` (`B8B-XH-A`)<br>`1:GND 2:3V3 3:SCK 4:SDA`<br>`5:RES 6:DC 7:CS 8:BLK` | `TFT_SCK` | **`GPIO12`** | SPI2 (`FSPI`) 27 MHz，`160×128` 横屏 |
| | | `TFT_SDA` | **`GPIO11`** | SPI2 MOSI |
| | | `TFT_RES` | **`GPIO13`** | **V2.3 实测 GPIO13**（非早期草稿 IO9） |
| | | `TFT_DC` | **`GPIO9`** | **V2.3 实测 GPIO9** |
| | | `TFT_CS` | **`GPIO10`** | **V2.3 实测 GPIO10** |
| | | `TFT_BLK` | **`GPIO14`** | **V2.8 高电平有效**（`TFT_BLK_INVERTED=false`，直驱 8-Pin 屏板载 `S8050 + 1k/10k` 驱动，仅 2.6 mA），5 kHz 8-bit Gamma 调光 + 待机 `SLPIN` 彻底熄屏 |
| **EC11 旋钮** | `J_EC11` (`B4B-XH-A`)<br>`1:A 2:B 3:SW 4:GND` | `EC11_A` | **`GPIO4`** | `INPUT_PULLUP` + 板载 `100nF` 硬件消抖，16 态格雷码四倍频中断解码 |
| | | `EC11_B` | **`GPIO5`** | `INPUT_PULLUP` + 板载 `100nF` 硬件消抖（支持 `EC11_INVERT_DIR` 翻转） |
| | | `EC11_SW` | **`GPIO6`** | `INPUT_PULLUP`，低电平触发，`ButtonFSM` 手势状态机 |
| **可选 SHT40** | `J_SHT40` (`B4B-XH-A`)<br>`1:3V3 2:GND 3:SDA 4:SCL` | `I2C_SDA` | **`GPIO8`** | 标准 I2C 100 kHz，地址 `0x44`，`20ms` 总线超时 + CRC-8 校验 |
| | | `I2C_SCL` | **`GPIO7`** | 未插不阻塞/不重启，每 10s 轻量重试，UI 优雅降级显示 `--°C` |

---

## 三、核心控制与交互状态机设计

### 1. 双扇温控与防拍频引擎（`ControlEngine`）

```
CPU 原始温度 ──► 范围校验(-20..130°C) ──► ±2.0°C 迟滞锁存(≥90°C直通) ──► 6点线性插值曲线
                                                                               │
30s 温度看门狗超时 ────────────────────────────────────────────► 35% 温和回退 ──┤
                                                                               ▼
                                                                   模式路由 (AUTO/SILENT/PERF/TURBO/MANUAL/STANDBY)
                                                                               │
                                                                               ▼
                                                       斜率平滑限速 (AUTO/预设 ≤6%/s, MANUAL ≤25%/s)
                                                                               │
                                            ┌──────────────────────────────────┴──────────────────────────────────┐
                                            ▼                                                                     ▼
                                     FAN1 = smoothed                                            FAN2 = 0% / 100% 对齐, 否则 +offset(0..8%)
                                            │                                                                     │
                                            ▼                                                                     ▼
                              低速起转脉冲 (0%→<25%: 40% × 500ms)                                   低速起转脉冲 (0%→<25%: 40% × 500ms)
                                            │                                                                     │
                                            ▼                                                                     ▼
                                堵转监控 (PWM≥25% & RPM=0 持续5s)                                     堵转监控 (PWM≥25% & RPM=0 持续5s)
```

- **默认 AUTO 曲线**：`<45°C→25%`, `55°C→38%`, `65°C→55%`, `75°C→75%`, `85°C→92%`, `≥90°C→100%`（编译期可改 `config.h`，运行期可通过 `POST /api/config` 动态修改并写入 NVS）。
- **MANUAL 有效区**：`0%` 或 `15%~100%`（从 `0%` 顺时针扭 1 格直接跳至 `15%`，从 `15%` 逆时针扭 1 格直接归 `0%`，避开 1%~14% 电机无效抖动区）。
- **NVS 掉电记忆**：参数修改后打脏标并重置 `3000ms` 定时器，操作静默 3 秒后合并写入 ESP32 NVS（`cooler_v23` 命名空间），防止频繁旋钮操作磨损 Flash；上电自动退出待机状态以防失电后误锁死。

### 2. EC11 盲操手势状态机（`ButtonFSM` + `UiBraun`）

| 物理操作 | 待机状态 | 主仪表盘 / HUD | 二级设置页 (`SETTINGS`) |
| :--- | :--- | :--- | :--- |
| **旋转** | 立即唤醒（消费本次事件） | 自动切入 `MANUAL` 并弹出 `1.5s` 大字百分比 HUD（含 L/R 占空比） | 浏览模式：切换菜单项；编辑模式：调整数值（橙色高亮 `<值>`） |
| **短按**（释放后 `320ms` 内无二次点击） | 立即唤醒 | 依次循环 `AUTO → SILENT → PERF → TURBO → MANUAL` | 进入/退出当前项编辑，或打开 `Net/Fans` 详情 / 退出设置 |
| **双击**（`≤320ms`） | — | 一键开关双路 ARGB（记忆上次非 Off 预设） | — |
| **长按 `1.5s`**（按住 `1.5s~4.99s` 释放触发） | — | 进入二级设置页（顶边同步显示橙色进度条） | 退出二级设置页回到主表盘 |
| **超长按 `5.0s`**（按满 5 秒即时触发） | — | 立即刷写 NVS 并进入深度待机（风扇 `0%` + 关灯 + ST7735S `SLPIN` 息屏） | 同左，直接进入待机 |

> **关键防误触设计**：`LONG_PRESS` 在 `[1.5s, 5.0s)` 释放时触发，而 `SUPER_LONG_PRESS` 在按满 `5.0s` 时立刻触发并屏蔽松手事件，确保长按 5 秒进入待机时绝不会先误切一次设置页。

---

## 四、通信协议定义

### 1. 本地 HTTP REST API（端口 `80`，mDNS：`http://legion-cooler.local`）

| 端点 | 方法 | 请求体示例 | 说明 |
| :--- | :---: | :--- | :--- |
| `/` | `GET` | — | 内置博朗风极简 Web 仪表盘与 Wi-Fi / MQTT 配网表单 |
| `/api/status` | `GET` | — | 返回完整遥测、设置与脱敏网络配置 JSON |
| `/api/temp` | `POST` | `{"cpu_temp": 64.5}` 或纯文本 `64.5` | 离线/免 HA 直推 R9000P CPU 温度（刷新 30s 看门狗） |
| `/api/control` | `POST` | `{"mode":"AUTO","manual_pct":60,"anti_beat":3,"argb_preset":0,"argb_brightness":80,"argb_enabled":true,"tft_brightness":85,"standby":false}` | 任意子集字段实时控制 |
| `/api/config` | `POST` | `{"wifi_ssid":"...","wifi_pass":"...","mqtt_host":"192.168.1.10","mqtt_port":1883,"mqtt_user":"...","mqtt_pass":"..."}` | 保存 Wi-Fi / MQTT / 自定义 6 点温控曲线至 NVS 并重连 |
| `/update` | `GET/POST` | — | HTTP 浏览器一键 OTA 固件升级页面（同时支持 ArduinoOTA） |

### 2. BLE 5.0 GATT 协议（广播名：`Legion-Cooler-R9000P`）

- **Primary Service UUID**：`7a500001-b5a3-f393-e0a9-e50e24dcca9e`
- **Telemetry Characteristic** (`7a500002-b5a3-f393-e0a9-e50e24dcca9e`，`READ | NOTIFY`)：每 `1s` 主动推送完整状态 JSON。
- **Command Characteristic** (`7a500003-b5a3-f393-e0a9-e50e24dcca9e`，`WRITE | WRITE_NR`)：写入与 `/api/control` 同构 JSON（亦支持 `{"cpu_temp": 64.5}` 纯蓝牙推温）。
- **Config Characteristic** (`7a500004-b5a3-f393-e0a9-e50e24dcca9e`，`READ | WRITE`)：读取当前 Wi-Fi/MQTT 配置（密码脱敏为 `wifi_pass_set`），写入即可离线蓝牙配网。

### 3. Home Assistant MQTT 自动发现主题（默认前缀 `legion_cooler`）

- 在线状态（LWT 遗嘱）：`legion_cooler/availability`（`"online"` / `"offline"`）
- 聚合状态主题：`legion_cooler/state`、`legion_cooler/argb_state`
- CPU 温度输入主题：`legion_cooler/input/cpu_temp`（接受纯数字 `64.5` 或 JSON `{"cpu_temp":64.5}`）
- 自动发现实体（16 项）：`fan`（双扇主控）、`select`（模式）、`light`（ARGB 5 种预设+亮度）、`number`×2（错频偏置、屏幕亮度）、`switch`（待机）、`sensor`×7（CPU 温度、进风温/湿度、左/右 RPM、左/右 PWM）、`binary_sensor`×4（左/右堵转告警、CPU 温度源在线、SHT40 在线）。

---

## 五、验收标准清单

1. **硬件安全**：PWM 25 kHz 经 `2N7000` 实测反相输出（0% 停转时 GPIO1/2 恒高、100% 满载时恒低）；ARGB 默认亮度硬件上限 `75%` 生效；未插 SHT40 上电零报错、零重启。
2. **温控与手势单测**：主机 C++17 单元测试 7/7 通过（曲线插值、`±2°C` 迟滞、`≤6%/s` 斜率、错频 `0%/100%` 对齐、`500ms 40%` 起转、5s 堵转、30s 看门狗回退 `35%`、EC11 四种手势）。
3. **固件实机编译**：PlatformIO `esp32s3_n16r8` 环境编译零错误产出 `firmware.bin`，RAM 与 Flash 留有充裕余量。
4. **PC 温控代理验证**：Python 单元测试 5/5 通过（覆盖 AMD Ryzen `Core (Tctl/Tdie)` 解析、ACPI 温度换算、EMA 滤波与无代理直连本地 HTTP 推送）。
