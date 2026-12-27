# 拯救者 R9000P 2023 风压散热器 — 软件烧录与使用指南（V2.8 扩展母板）

> ✅ **【V2.8 不拆板安全直插 USB 烧录与联调】**  
> V2.8 扩展母板已内置 **`D_5V` (`SS34` 防倒灌肖特基二极管)** 与 **`R_A1 / R_A2` (`330Ω` ARGB 输入限流电阻)**，且屏幕背光由 `+3V3` 轨经屏幕板载 `S8050` 驱动：**无需拔下 ESP32-S3，无论 `12V DC` 断开（纯 USB 点屏调光/刷机）还是 `12V DC` 接通（带双扇/ARGB 在线联调看串口日志），均可安全直插 Type-C 数据线！**（日常升级同样支持 Wi-Fi OTA。）

---

## 一、目录总览

```text
software/
├── SPEC.md                 # 技术栈选型、V2.8 网表引脚表、状态机与协议规格
├── README.md               # 本指南（接线核对、刷机、屏幕校准、HA/BLE/PC 接入）
├── firmware/               # PlatformIO ESP32-S3-N16R8 完整可编译固件工程
│   ├── platformio.ini      # esp32s3_n16r8 实机环境 + native 单元测试环境
│   ├── include/config.h    # ★ 顶部集中参数（GPIO/灯珠数/屏幕方向/RGB/偏移/曲线）
│   ├── include/ & src/     # 温控引擎、HAL、LVGL 博朗仪表盘、NimBLE、HTTP/MQTT
│   └── test/               # 核心引擎与手势主机单元测试
├── web_ble/
│   └── index.html          # ★ 单文件零依赖浏览器蓝牙控台（Chrome/Edge 直接双击打开）
└── pc_agent/
    ├── r9000p_temp_agent.py  # Windows R9000P CPU 温度直推后台脚本（零 pip 依赖）
    ├── config.example.json   # 配置文件模板
    ├── install_autostart.ps1 # Windows 开机静默自启一键脚本
    ├── test_pc_agent.py      # PC 代理单元测试
    └── HASS_AGENT_GUIDE.md   # HASS.Agent + Home Assistant 联动配置指南
```

---

## 二、上电前接线核对（逐针对照 V2.8 母板丝印）

| 接插件 | 规格 | 实测线序（从 Pin 1 开始） | 对应 ESP32-S3 GPIO | 核对要点 |
| :--- | :--- | :--- | :--- | :--- |
| **`J_DC12V`** | `VH3.96-2P` | `1:+12V` `2:GND` | 经 `F1(16V 2.6A)`/`SMAJ15A` → `MINI560` | 确认 `DC-099` 内正外负，上电前先用万用表测母板 `+5V` 与 `+3V3` 对地无短路 |
| **`J_FAN1`** | `Molex 47053-1000` (3+1) | `1:GND` `2:+12V` `3:FG` `4:PWM` | `PWM=IO1(反相)`, `FG=IO42` | 标准 PC 4-Pin 防呆卡扣直插（左扇） |
| **`J_FAN2`** | `Molex 47053-1000` (3+1) | `1:GND` `2:+12V` `3:FG` `4:PWM` | `PWM=IO2(反相)`, `FG=IO41` | 标准 PC 4-Pin 防呆卡扣直插（右扇） |
| **`J_ARGB1`** | `1×4P 拔第3针` | `1:+5V` `2:DATA` `3:空(防呆)` `4:GND` | `IO40` (经 `U_LVL` 升 5V) | 确认母头箭头对准 `Pin 1 (+5V)`，切勿反插 |
| **`J_ARGB2`** | `1×4P 拔第3针` | `1:+5V` `2:DATA` `3:空(防呆)` `4:GND` | `IO39` (经 `U_LVL` 升 5V) | 同上 |
| **`J_TFT`** | `XH2.54-8P` | `1:G` `2:3V` `3:CK` `4:DA` `5:RS` `6:DC` `7:CS` `8:BL` | `12/11/13/9/10/14(高有效)` | **严禁接 5V！** Pin 8 (`BL`) 直连 8-Pin 屏内置 `S8050 + 1k/10k` 背光驱动（仅 2.6mA，`TFT_BLK_INVERTED=false`） |
| **`J_EC11`** | `XH2.54-4P` | `1:A` `2:B` `3:SW` `4:GND` | `4/5/6` | 裸 EC11 的公共脚（C 脚）与按键一脚并接至 `Pin 4 (GND)` |
| **`J_SHT40`** | `XH2.54-4P` | `1:3V3` `2:GND` `3:SDA` `4:SCL` | `SDA=IO8`, `SCL=IO7` | **可选模块**：不接也能正常运行，屏幕显示 `IN --°C` |

---

## 三、一步步编译与 USB 烧录

### 第 1 步：确认顶部可配参数（`firmware/include/config.h`）

打开 `firmware/include/config.h`，按你的实际风扇灯珠数调整以下两行（默认每扇 8 颗，常见为 8 或 12）：

```cpp
static constexpr uint8_t ARGB_NUM_LEDS_LEFT  = 8;
static constexpr uint8_t ARGB_NUM_LEDS_RIGHT = 8;
```

### 第 2 步：编译固件

在终端进入 `software/firmware/` 目录执行（或用 VS Code + PlatformIO 插件打开该目录）：

```bash
cd software/firmware
pio run -e esp32s3_n16r8
```

（若使用本机默认安装路径，命令为 `~/.platformio/penv/bin/pio run -e esp32s3_n16r8`。
> **跨机编译说明**：本固件基于 **Arduino-ESP32 3.x** API（`ledcAttach` / `ledcOutputInvert` / `rmtInit`）。若在新电脑上默认 `platform = espressif32` 拉取了旧版 2.0.x 报未定义错误，按 `platformio.ini` 注释切换为 `pioarduino/platform-espressif32` 即可。）

### 第 3 步：不拆板安全 USB 烧录

1. 保持 ESP32-S3 插在 V2.8 主板上即可（`12V` 断开可纯 USB 烧录并点亮屏幕，接通亦可带风扇在线联调）；
2. 用 Type-C 数据线连接欣薇 ESP32-S3-DevKitC-1 上标注 **`UART` / `COM`（CH343 芯片侧）** 的 Type-C 口到电脑；
3. 执行烧录并查看启动日志：

```bash
pio run -e esp32s3_n16r8 -t upload && pio device monitor -b 115200
```

> 若系统未识别 CH343 串口，请先安装沁恒 `CH343SER` 驱动（macOS 14+ 自带驱动，Windows 安装官方 `CH343SER.EXE`）。

4. 烧录完成后拔掉 USB 线，插上 `12V 3A` DC 电源。屏幕点亮博朗仪表盘、双扇柔缓起转、ARGB 亮起博朗暖橙即表示硬件与固件工作正常！

---

## 四、首次上电校准（屏幕方向 / 色彩偏移 / 旋钮方向）

由于不同批次的 1.8" ST7735 屏玻璃与 EC11 编码器可能存在出厂方向或色序差异，全部校准开关均集中在 `firmware/include/config.h` 顶部，按实测现象修改后重新刷写（或 Wi-Fi OTA 上传）即可：

| 实测现象 | 修改 `firmware/include/config.h` 对应项 |
| :--- | :--- |
| 屏幕画面上下颠倒（180°） | 将 `TFT_ROTATION` 在 `1` 与 `3` 之间互换 |
| 博朗橙显示成蓝色（红蓝反转） | 将 `TFT_COLOR_ORDER_BGR` 从 `true` 改为 `false` |
| 纯黑底色显示成纯白反色 | 将 `TFT_INVERT_COLORS` 从 `false` 改为 `true` |
| 屏幕边缘出现 1~2 像素雪花杂点 | 微调 `TFT_X_OFFSET` / `TFT_Y_OFFSET`（常见组合：`0,0`、`1,2`、`2,1`） |
| 顺时针旋转旋钮时风速反而减小 | 将 `EC11_INVERT_DIR` 从 `false` 改为 `true` |
| 拧 1 格数值跳 2 次（半步 EC11） | 将 `EC11_EDGES_PER_DETENT` 从 `4` 改为 `2` |
| 没接 SHT40 时希望主屏右下角显示左右扇 RPM | 将 `UI_FALLBACK_SHOW_LR_RPM` 改为 `true` |

---

## 五、物理旋钮盲操速查表

| 手势 | 功能 |
| :--- | :--- |
| **旋转** | 主界面直接切入 `MANUAL` 无级调速并弹出 `1.5s` 大字百分比 HUD（`0%` 或 `15%~100%`） |
| **短按** | 循环切换 `AUTO → SILENT (30%) → PERF (75%) → TURBO (100%) → MANUAL` |
| **双击** | 一键开关双扇 ARGB 灯效 |
| **长按 `1.5s`**（见顶边橙色进度条后松手） | 进入 / 退出二级设置页（RGB 模式、RGB 亮度、屏显亮度、双扇错频、网络/双扇转速详情） |
| **超长按 `5s`**（按满顶边红色进度条） | 一键待机（停扇 + 关灯 + 熄屏；任意旋转或短按立即唤醒） |

---

## 六、配网、BLE 离线直连与 Home Assistant 接入

### 方式 1：免 Wi-Fi 浏览器蓝牙直连（最快捷）
1. 用 **Chrome 或 Edge** 直接双击打开 `software/web_ble/index.html`；
2. 点击右上角 **Connect BLE**，选择 **`Legion-Cooler-R9000P`**；
3. 即可实时查看博朗表盘、切换模式/错频/灯效，甚至直接在页面底部写入家里的 **2.4GHz Wi-Fi 与 MQTT Broker** 凭据完成蓝牙配网！

### 方式 2：Wi-Fi 热点配网（Captive Portal）
1. 首次未配网时，散热器自动开启热点 **`Legion-Cooler-Setup`**（无密码）；
2. 手机或电脑连接该热点后，浏览器打开 **`http://192.168.4.1`**；
3. 填入你的 **2.4GHz Wi-Fi SSID/密码**（ESP32-S3 仅支持 2.4GHz），若接入 Home Assistant 再填入 **MQTT Broker IP / 端口(1883) / 账号 / 密码**，点击 **Save & Apply**；
4. 连网成功后，局域网任意浏览器访问 **`http://legion-cooler.local`** 即可打开内置 Web 控台，访问 **`http://legion-cooler.local/update`** 可直接上传新 `.bin` 进行无线 OTA 升级。

### 方式 3：Home Assistant 自动发现
- 只要填写了正确的 Mosquitto MQTT Broker，固件连接后会自动发布标准 **HA MQTT Auto-Discovery**；
- 打开 Home Assistant「**设置 → 设备与服务 → MQTT → 设备**」，即可看到 **`Legion R9000P Cooler`** 及其全部 16 个控制与诊断实体（含左右扇堵转告警 `binary_sensor`）。

---

## 七、拯救者 R9000P Windows 端 CPU 温度回传（二选一）

### 方案 A：免 Home Assistant 局域网直推（推荐，零依赖）
1. 在 R9000P 上下载开源工具 [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases)，右键管理员运行，勾选：
   - `Options → Run On Windows Startup` & `Start Minimized`
   - `Options → Remote Web Server → Run`（默认端口 `8085`）
2. 将 `software/pc_agent/` 复制到 R9000P 本地目录，复制 `config.example.json` 为 `config.json`（若路由器不支持 mDNS，将 `cooler_url` 中的 `legion-cooler.local` 改为散热器实际局域网 IP，如 `http://192.168.1.88/api/temp`）；
3. 命令行测试单次推送（无需 `pip install` 任何第三方包）：
   ```powershell
   python .\r9000p_temp_agent.py --once -v
   ```
4. 确认散热器屏幕 `CPU` 橙字实时亮起温度后，执行一键开机静默自启脚本：
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install_autostart.ps1
   ```
   > **提示**：脚本内置直连无代理 `HTTP Opener`，即使 R9000P 开启了系统代理/VPN 也不会劫持局域网温度推送。

### 方案 B：通过 `HASS.Agent` 接入 Home Assistant 联动
详见 [`software/pc_agent/HASS_AGENT_GUIDE.md`](pc_agent/HASS_AGENT_GUIDE.md)，内含 HASS.Agent 安装步骤、AMD Ryzen `Core (Tctl/Tdie)` 传感器选取与完整 HA 自动化 / Lovelace 卡片 YAML。
