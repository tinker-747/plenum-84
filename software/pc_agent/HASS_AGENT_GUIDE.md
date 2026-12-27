# 拯救者 R9000P 通过 HASS.Agent 接入 Home Assistant 温控指南

如果你家中已经部署了 **Home Assistant + Mosquitto MQTT Broker**，不想单独维护 Python 脚本，可以直接使用 Windows 开源工具 **HASS.Agent** 把 R9000P 的 CPU 温度接入 Home Assistant，再由一条极简 HA 自动化实时转发给散热器。

> **对比二选一**：
> - **方案 A（`r9000p_temp_agent.py`）**：零 HA 依赖，局域网直推 `POST http://legion-cooler.local/api/temp`，延迟 <5ms，适合便携/无服务器环境；
> - **方案 B（本指南 `HASS.Agent` + HA MQTT）**：全生态整合，R9000P 温度/功耗/风扇/灯效全部沉淀到 Home Assistant 历史曲线与联动自动化（例如关机后自动待机、游戏启动自动切 `PERF`）。

---

## 一、前提条件

1. 散热器已通过 Web 页面（`http://legion-cooler.local` 或 `192.168.4.1`）或 BLE 控台配置好 **Wi-Fi** 与 **MQTT Broker**；
2. Home Assistant 的 **设置 → 设备与服务 → MQTT** 中已自动发现设备 **`Legion R9000P Cooler`**（固件内置标准 MQTT Auto-Discovery，无需手写 YAML 实体）。

---

## 二、在拯救者 R9000P 上安装并配置 HASS.Agent

1. 下载并安装最新维护版 [HASS.Agent-2](https://github.com/hass-agent/HASS.Agent/releases)（Windows 10/11 64-bit）。
2. 首次启动向导中：
   - 填写你的 Home Assistant 地址（如 `http://homeassistant.local:8123`）与长期访问令牌（Long-Lived Access Token）；
   - 勾选 **MQTT** 并填写与散热器相同的 Mosquitto Broker 地址、账号和密码；
   - 在 **Configuration → Startup** 中勾选 **Start on Login** 与 **Start Minimized**，并以管理员权限安装后台服务（否则 AMD Ryzen 温度传感器无法读取）。
3. 添加 **CPU 温度传感器**：
   - 打开 **Sensors → Add New → WMI / Hardware Sensor（或 `CpuTemp` / `LibreHardwareMonitor` 类型）**；
   - 若使用 LibreHardwareMonitor 集成：先运行一次 LibreHardwareMonitor，选择 **`AMD Ryzen 7 7745HX / 7945HX` → `Temperatures` → `Core (Tctl/Tdie)`**；
   - 命名传感器为 `r9000p_cpu_temp`，更新间隔设为 **`5` 秒**（必须明显小于散热器 `30s` 看门狗超时）。
4. 点击 **Store & Activate**，在 Home Assistant 开发者工具中确认出现实体 `sensor.r9000p_cpu_temp` 且数值正常（如 `56.4` °C）。

---

## 三、在 Home Assistant 中添加温度转发自动化

在 Home Assistant 的 `automations.yaml`（或界面「设置 → 自动化 → 编辑 YAML」）添加以下自动化。它会**在 CPU 温度变化时立即推送**，同时**每 10 秒保活心跳一次**（确保 CPU 温度恒定时也不会触发散热器 30 秒看门狗）：

```yaml
alias: "R9000P CPU温度推送至风压散热器"
description: "将 HASS.Agent 采集的 R9000P CPU 温度转发至散热器 MQTT 输入主题"
mode: single
triggers:
  - trigger: state
    entity_id: sensor.r9000p_cpu_temp
  - trigger: time_pattern
    seconds: "/10"
conditions:
  - condition: template
    value_template: >
      {{ states('sensor.r9000p_cpu_temp') not in ['unknown', 'unavailable', 'none'] }}
actions:
  - action: mqtt.publish
    data:
      topic: "legion_cooler/input/cpu_temp"
      payload: "{{ states('sensor.r9000p_cpu_temp') | float(0) | round(1) }}"
      qos: 0
      retain: false
```

### 进阶联动示例：R9000P 关机/休眠时自动进入待机

```yaml
alias: "R9000P 离线后散热器自动待机"
mode: single
triggers:
  - trigger: state
    entity_id: sensor.r9000p_cpu_temp
    to: "unavailable"
    for: "00:02:00"
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.legion_r9000p_cooler_standby_sleep
```

---

## 四、推荐 Home Assistant Lovelace 卡片 YAML

```yaml
type: entities
title: 拯救者 R9000P 风压散热器
entities:
  - entity: fan.legion_r9000p_cooler_pressure_fans
    name: 双扇风压控制
  - entity: select.legion_r9000p_cooler_cooling_mode
    name: 运行模式
  - entity: sensor.legion_r9000p_cooler_r9000p_cpu_temperature
    name: R9000P CPU 温度
  - entity: sensor.legion_r9000p_cooler_intake_temperature
    name: 进风温度 (SHT40)
  - entity: sensor.legion_r9000p_cooler_left_fan_rpm
    name: 左扇转速
  - entity: sensor.legion_r9000p_cooler_right_fan_rpm
    name: 右扇转速
  - entity: number.legion_r9000p_cooler_anti_beat_fan2_offset
    name: 双扇错频偏置
  - entity: light.legion_r9000p_cooler_argb_ambient_light
    name: 双路 ARGB 氛围灯
  - entity: number.legion_r9000p_cooler_display_brightness
    name: 屏幕亮度
  - entity: binary_sensor.legion_r9000p_cooler_left_fan_stall_alarm
    name: 左扇堵转告警
  - entity: binary_sensor.legion_r9000p_cooler_right_fan_stall_alarm
    name: 右扇堵转告警
```
