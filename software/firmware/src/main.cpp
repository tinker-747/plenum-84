#include <Arduino.h>
#include <ArduinoJson.h>
#include <lvgl.h>
#include <math.h>
#include <string.h>

#include "config.h"
#include "cooler_types.h"
#include "control_engine.h"
#include "button_fsm.h"
#include "fan_hal.h"
#include "argb_hal.h"
#include "sht40_hal.h"
#include "st7735s_hal.h"
#include "ec11_hal.h"
#include "storage_nvs.h"
#include "ui_braun.h"
#include "ble_service.h"
#include "net_service.h"

namespace {

CoolerConfig    g_cfg;
NetworkConfig   g_net_cfg;
CoolerTelemetry g_tel;

ControlEngine   g_ctrl;
ButtonFSM       g_btn;
FanHAL          g_fans;
ArgbHAL         g_argb;
Sht40HAL        g_sht40;
St7735sHAL      g_tft;
Ec11HAL         g_ec11;
StorageNVS      g_nvs;
UiBraun         g_ui;
BleService      g_ble;
NetService      g_net;

uint32_t g_last_ctrl_ms = 0;
uint32_t g_last_ui_ms   = 0;
uint32_t g_last_lvgl_ms = 0;
String   g_serial_line;

bool parseModeString(const char* s, CoolerMode& out) {
    if (!s) return false;
    if (strcasecmp(s, "AUTO") == 0)                       { out = CoolerMode::AUTO;   return true; }
    if (strcasecmp(s, "SILENT") == 0)                     { out = CoolerMode::SILENT; return true; }
    if (strcasecmp(s, "PERF") == 0)                       { out = CoolerMode::PERF;   return true; }
    if (strcasecmp(s, "TURBO") == 0)                      { out = CoolerMode::TURBO;  return true; }
    if (strcasecmp(s, "MANUAL") == 0 || strcasecmp(s, "MAN") == 0) { out = CoolerMode::MANUAL; return true; }
    return false;
}

bool parseArgbName(const char* s, ArgbPreset& out) {
    if (!s) return false;
    if (strcasecmp(s, "Braun Amber") == 0   || strcasecmp(s, "amber") == 0)    { out = ArgbPreset::BRAUN_AMBER;   return true; }
    if (strcasecmp(s, "Thermal Sync") == 0  || strcasecmp(s, "thermal") == 0)  { out = ArgbPreset::THERMAL_SYNC;  return true; }
    if (strcasecmp(s, "Soft Breath") == 0   || strcasecmp(s, "breath") == 0)   { out = ArgbPreset::SOFT_BREATH;   return true; }
    if (strcasecmp(s, "Dual Spectrum") == 0 || strcasecmp(s, "spectrum") == 0) { out = ArgbPreset::DUAL_SPECTRUM; return true; }
    if (strcasecmp(s, "Off") == 0)                                             { out = ArgbPreset::OFF;           return true; }
    return false;
}

void setStandby(bool enable, uint32_t now_ms) {
    if (g_cfg.standby == enable) return;
    g_cfg.standby = enable;
    if (enable) {
        g_ui.exitSettings();
        g_tft.setSleep(true);
        g_argb.update(g_cfg, g_tel, now_ms, true);
        g_fans.setPwm(0.0f, 0.0f);
    } else {
        g_tft.setSleep(false);
        g_tft.setBacklight(g_cfg.tft_brightness);
        g_argb.update(g_cfg, g_tel, now_ms, true);
    }
    g_net.notifyStateChanged();
}

void toggleArgbQuick(uint32_t now_ms) {
    if (g_cfg.argb_enabled && g_cfg.argb_preset != ArgbPreset::OFF) {
        g_cfg.argb_last_on_preset = g_cfg.argb_preset;
        g_cfg.argb_enabled        = false;
    } else {
        g_cfg.argb_enabled = true;
        if (g_cfg.argb_preset == ArgbPreset::OFF) {
            g_cfg.argb_preset = (g_cfg.argb_last_on_preset == ArgbPreset::OFF)
                                    ? ArgbPreset::BRAUN_AMBER
                                    : g_cfg.argb_last_on_preset;
        }
    }
    g_argb.update(g_cfg, g_tel, now_ms, true);
    g_nvs.markCoolerDirty(now_ms);
    g_net.notifyStateChanged();
}

// Unified JSON control applier shared by HTTP /api/control, BLE GATT, HA MQTT & Serial
bool applyControlJson(const std::string& json_str) {
    JsonDocument doc;
    if (deserializeJson(doc, json_str) != DeserializationError::Ok) {
        return false;
    }

    const uint32_t now_ms = millis();
    bool changed = false;

    if (doc["cpu_temp"].is<float>() || doc["cpu_temp"].is<int>()) {
        g_ctrl.updateCpuTemp(doc["cpu_temp"].as<float>(), now_ms);
    }
    if (doc["standby"].is<bool>()) {
        setStandby(doc["standby"].as<bool>(), now_ms);
        changed = true;
    }
    if (doc["mode"].is<const char*>()) {
        CoolerMode m;
        if (parseModeString(doc["mode"].as<const char*>(), m)) {
            g_cfg.mode = m;
            changed = true;
        }
    }
    if (doc["manual_pct"].is<int>()) {
        g_cfg.manual_pct = ControlEngine::sanitizeManualPct(doc["manual_pct"].as<int>());
        changed = true;
    }
    if (doc["anti_beat"].is<int>()) {
        int v = doc["anti_beat"].as<int>();
        if (v < 0) v = 0;
        if (v > MAX_ANTI_BEAT_PCT) v = MAX_ANTI_BEAT_PCT;
        g_cfg.anti_beat_pct = static_cast<uint8_t>(v);
        changed = true;
    }
    if (doc["argb_preset"].is<int>()) {
        int p = doc["argb_preset"].as<int>();
        if (p >= 0 && p < static_cast<int>(ArgbPreset::COUNT)) {
            g_cfg.argb_preset = static_cast<ArgbPreset>(p);
            if (g_cfg.argb_preset != ArgbPreset::OFF) {
                g_cfg.argb_last_on_preset = g_cfg.argb_preset;
                g_cfg.argb_enabled        = true;
            } else {
                g_cfg.argb_enabled = false;
            }
            changed = true;
        }
    }
    if (doc["argb_name"].is<const char*>()) {
        ArgbPreset p;
        if (parseArgbName(doc["argb_name"].as<const char*>(), p)) {
            g_cfg.argb_preset = p;
            if (p != ArgbPreset::OFF) {
                g_cfg.argb_last_on_preset = p;
                g_cfg.argb_enabled        = true;
            } else {
                g_cfg.argb_enabled = false;
            }
            changed = true;
        }
    }
    if (doc["argb_enabled"].is<bool>()) {
        bool en = doc["argb_enabled"].as<bool>();
        g_cfg.argb_enabled = en;
        if (en && g_cfg.argb_preset == ArgbPreset::OFF) {
            g_cfg.argb_preset = (g_cfg.argb_last_on_preset == ArgbPreset::OFF)
                                    ? ArgbPreset::BRAUN_AMBER
                                    : g_cfg.argb_last_on_preset;
        }
        changed = true;
    }
    if (doc["argb_brightness"].is<int>()) {
        int b = doc["argb_brightness"].as<int>();
        if (b < 0) b = 0;
        if (b > 100) b = 100;
        g_cfg.argb_brightness = static_cast<uint8_t>(b);
        changed = true;
    }
    if (doc["tft_brightness"].is<int>()) {
        int b = doc["tft_brightness"].as<int>();
        if (b < 10) b = 10;
        if (b > 100) b = 100;
        g_cfg.tft_brightness = static_cast<uint8_t>(b);
        g_tft.setBacklight(g_cfg.tft_brightness);
        changed = true;
    }

    if (changed) {
        g_argb.update(g_cfg, g_tel, now_ms, true);
        g_nvs.markCoolerDirty(now_ms);
        g_net.notifyStateChanged();
    }
    return true;
}

bool applyConfigJson(const std::string& json_str, bool& wifi_changed) {
    wifi_changed = false;
    JsonDocument doc;
    if (deserializeJson(doc, json_str) != DeserializationError::Ok) {
        return false;
    }

    bool net_dirty = false;
    auto copyIfStr = [&](const char* key, char* dst, size_t max_len) {
        if (doc[key].is<const char*>()) {
            const char* s = doc[key].as<const char*>();
            strncpy(dst, s, max_len - 1);
            dst[max_len - 1] = '\0';
            net_dirty    = true;
            wifi_changed = true;
        }
    };

    copyIfStr("wifi_ssid",      g_net_cfg.wifi_ssid,      sizeof(g_net_cfg.wifi_ssid));
    copyIfStr("wifi_pass",      g_net_cfg.wifi_pass,      sizeof(g_net_cfg.wifi_pass));
    copyIfStr("mqtt_host",      g_net_cfg.mqtt_host,      sizeof(g_net_cfg.mqtt_host));
    copyIfStr("mqtt_user",      g_net_cfg.mqtt_user,      sizeof(g_net_cfg.mqtt_user));
    copyIfStr("mqtt_pass",      g_net_cfg.mqtt_pass,      sizeof(g_net_cfg.mqtt_pass));
    copyIfStr("mqtt_prefix",    g_net_cfg.mqtt_prefix,    sizeof(g_net_cfg.mqtt_prefix));
    copyIfStr("ha_disc_prefix", g_net_cfg.ha_disc_prefix, sizeof(g_net_cfg.ha_disc_prefix));
    if (doc["mqtt_port"].is<int>()) {
        int p = doc["mqtt_port"].as<int>();
        if (p > 0 && p <= 65535) {
            g_net_cfg.mqtt_port = static_cast<uint16_t>(p);
            net_dirty           = true;
            wifi_changed        = true;
        }
    }
    if (net_dirty) {
        g_nvs.saveNetworkConfig(g_net_cfg);
        g_ble.refreshConfigChar(g_net_cfg);
    }

    // Optional runtime thermal curve update: {"curve":[{"t":45,"p":25}, ... 6 items]}
    if (doc["curve"].is<JsonArray>()) {
        JsonArray arr = doc["curve"].as<JsonArray>();
        if (arr.size() == CURVE_POINTS_COUNT) {
            CurvePoint tmp[CURVE_POINTS_COUNT];
            bool ok = true;
            for (uint8_t i = 0; i < CURVE_POINTS_COUNT; ++i) {
                float t = arr[i]["t"] | -1.0f;
                int   p = arr[i]["p"] | -1;
                if (t < 0.0f || t > 120.0f || p < 0 || p > 100 || (i > 0 && t <= tmp[i - 1].temp_c)) {
                    ok = false;
                    break;
                }
                tmp[i] = CurvePoint{t, static_cast<uint8_t>(p)};
            }
            if (ok) {
                memcpy(g_cfg.curve, tmp, sizeof(tmp));
                g_nvs.markCoolerDirty(millis());
            }
        }
    }

    return true;
}

void handleEncoderAndButton(uint32_t now_ms) {
    const int detents = g_ec11.consumeDetents();
    const bool raw_pressed = g_ec11.readButtonRaw();

    // Standby wake: ANY rotation or press immediately wakes without triggering extra actions
    if (g_cfg.standby) {
        if (detents != 0 || raw_pressed) {
            setStandby(false, now_ms);
            if (raw_pressed) {
                g_btn.suppressCurrentPress();
            }
        }
        g_btn.update(raw_pressed, now_ms);
        return;
    }

    // Rotation handling
    if (detents != 0) {
        if (g_ui.isInSettings()) {
            if (g_ui.handleSettingsRotate(detents, g_cfg)) {
                g_tft.setBacklight(g_cfg.tft_brightness);
                g_argb.update(g_cfg, g_tel, now_ms, true);
                g_nvs.markCoolerDirty(now_ms);
                g_net.notifyStateChanged();
            }
        } else {
            // Main screen rotation: auto-switch to MANUAL and pop 1.5s percentage HUD
            if (g_cfg.mode != CoolerMode::MANUAL) {
                g_cfg.mode = CoolerMode::MANUAL;
                const int cur_rounded = static_cast<int>(lroundf(g_tel.ctrl.smoothed_base_pct));
                g_cfg.manual_pct = ControlEngine::sanitizeManualPct(cur_rounded);
            }
            g_cfg.manual_pct = ControlEngine::stepManualPct(g_cfg.manual_pct, detents, EC11_MANUAL_STEP_PCT);
            g_ui.showManualHud(g_cfg.manual_pct, g_cfg.anti_beat_pct, now_ms);
            g_nvs.markCoolerDirty(now_ms);
            g_net.notifyStateChanged();
        }
    }

    // Push-button gesture handling
    const ButtonEvent ev = g_btn.update(raw_pressed, now_ms);
    switch (ev) {
        case ButtonEvent::SHORT_PRESS:
            if (g_ui.isInSettings()) {
                g_ui.handleSettingsPress(g_cfg);
            } else {
                // Cycle AUTO -> SILENT -> PERF -> TURBO -> MANUAL -> AUTO
                const uint8_t next = (static_cast<uint8_t>(g_cfg.mode) + 1) %
                                     static_cast<uint8_t>(CoolerMode::COUNT);
                g_cfg.mode = static_cast<CoolerMode>(next);
                g_nvs.markCoolerDirty(now_ms);
                g_net.notifyStateChanged();
            }
            break;

        case ButtonEvent::DOUBLE_CLICK:
            if (!g_ui.isInSettings()) {
                toggleArgbQuick(now_ms);
            }
            break;

        case ButtonEvent::LONG_PRESS:
            if (g_ui.isInSettings()) {
                g_ui.exitSettings();
            } else {
                g_ui.enterSettings();
            }
            break;

        case ButtonEvent::SUPER_LONG_PRESS:
            g_nvs.flushNow(g_cfg);
            setStandby(true, now_ms);
            break;

        case ButtonEvent::NONE:
        default:
            break;
    }
}

void pollSerialCommands(uint32_t now_ms) {
    while (Serial.available() > 0) {
        const char c = static_cast<char>(Serial.read());
        if (c == '\r') continue;
        if (c == '\n') {
            g_serial_line.trim();
            if (g_serial_line.startsWith("TEMP:")) {
                const float t = g_serial_line.substring(5).toFloat();
                if (g_ctrl.updateCpuTemp(t, now_ms)) {
                    Serial.printf("OK TEMP=%.1f\n", t);
                }
            } else if (g_serial_line.startsWith("{")) {
                applyControlJson(g_serial_line.c_str());
                Serial.println("OK JSON");
            } else if (g_serial_line.equalsIgnoreCase("STATUS")) {
                Serial.printf("MODE=%s PWM=%.0f%% L=%uRPM R=%uRPM CPU=%s SHT40=%s IP=%s\n",
                              coolerModeToString(g_cfg.mode),
                              g_tel.ctrl.smoothed_base_pct,
                              static_cast<unsigned>(g_tel.fan1_rpm),
                              static_cast<unsigned>(g_tel.fan2_rpm),
                              g_tel.ctrl.cpu_temp_valid ? String(g_tel.ctrl.cpu_temp_raw_c, 1).c_str() : "--",
                              g_tel.sht40_present ? String(g_tel.intake_temp_c, 1).c_str() : "--",
                              g_tel.ip_addr);
            }
            g_serial_line = "";
        } else if (g_serial_line.length() < 256) {
            g_serial_line += c;
        }
    }
}

} // namespace

void setup() {
    // 1. Immediately attach 25kHz inverted fan PWM first so boot fail-open lasts <50ms
    g_nvs.loadCoolerConfig(g_cfg);
    g_nvs.loadNetworkConfig(g_net_cfg);

    const float init_pct = (g_cfg.mode == CoolerMode::SILENT) ? static_cast<float>(g_cfg.silent_pct)
                         : (g_cfg.mode == CoolerMode::PERF)   ? static_cast<float>(g_cfg.perf_pct)
                         : (g_cfg.mode == CoolerMode::TURBO)  ? 100.0f
                         : (g_cfg.mode == CoolerMode::MANUAL) ? static_cast<float>(g_cfg.manual_pct)
                         : CPU_TEMP_FALLBACK_PCT;
    g_fans.begin(init_pct);
    g_ctrl.reset(millis(), init_pct);

    Serial.begin(115200);
    Serial.printf("\n[Cooler] %s FW %s (HW %s) starting...\n",
                  DEVICE_MODEL, FIRMWARE_VERSION, HARDWARE_REVISION);

    // 2. Peripherals
    g_ec11.begin();
    g_sht40.begin();
    g_argb.begin();
    g_tft.begin(g_cfg.tft_brightness);
    g_ui.begin(&g_tft);

    // 3. BLE 5.0 GATT (always available even without Wi-Fi)
    g_ble.begin(g_net_cfg);

    // 4. Wi-Fi STA / AP Setup + HTTP API + HA MQTT Auto-Discovery + OTA
    NetCallbacks cbs;
    cbs.onCpuTemp = [](float temp_c) {
        g_ctrl.updateCpuTemp(temp_c, millis());
    };
    cbs.onControlJson = [](const std::string& payload) {
        return applyControlJson(payload);
    };
    cbs.onConfigJson = [](const std::string& payload, bool& wifi_changed) {
        return applyConfigJson(payload, wifi_changed);
    };
    g_net.begin(&g_cfg, &g_tel, &g_net_cfg, std::move(cbs));

    // Initial render
    const uint32_t now = millis();
    g_tel.ctrl = g_ctrl.tick(g_cfg, now, 0, 0);
    g_argb.update(g_cfg, g_tel, now, true);
    g_ui.update(g_cfg, g_tel, now, 0);
    lv_timer_handler();
}

void loop() {
    const uint32_t now_ms = millis();

    // 1. Optional USB-UART offline temp push / diagnostics
    pollSerialCommands(now_ms);

    // 2. Physical EC11 knob & push-button gestures
    handleEncoderAndButton(now_ms);

    // 3. Drain queued BLE commands / config writes safely on main thread
    std::string ble_payload;
    if (g_ble.popCommand(ble_payload)) {
        applyControlJson(ble_payload);
    }
    if (g_ble.popConfigWrite(ble_payload)) {
        bool wifi_changed = false;
        if (applyConfigJson(ble_payload, wifi_changed) && wifi_changed) {
            g_net.applyNetworkConfig(now_ms);
        }
    }

    // 4. Tachometer & optional SHT40 non-blocking sampling
    g_fans.updateTach(now_ms);
    g_sht40.update(now_ms);

    // 5. Thermal & Anti-Beat control tick (10ms = 100Hz smooth slew)
    if ((now_ms - g_last_ctrl_ms) >= 10) {
        g_last_ctrl_ms = now_ms;
        g_tel.fan1_rpm       = g_fans.fan1Rpm();
        g_tel.fan2_rpm       = g_fans.fan2Rpm();
        g_tel.sht40_present  = g_sht40.isPresent();
        g_tel.intake_temp_c  = g_sht40.temperatureC();
        g_tel.intake_rh_pct  = g_sht40.humidityPct();
        g_tel.wifi_connected = g_net.isWifiConnected();
        g_tel.ap_mode        = g_net.isApMode();
        g_tel.mqtt_connected = g_net.isMqttConnected();
        g_tel.ble_connected  = g_ble.isConnected();
        g_tel.wifi_rssi      = g_tel.wifi_connected ? static_cast<int8_t>(WiFi.RSSI()) : 0;
        g_tel.uptime_sec     = now_ms / 1000;
        g_net.copyIpString(g_tel.ip_addr, sizeof(g_tel.ip_addr));

        g_tel.ctrl = g_ctrl.tick(g_cfg, now_ms, g_tel.fan1_rpm, g_tel.fan2_rpm);
        g_fans.setPwm(g_tel.ctrl.fan1_pwm_pct, g_tel.ctrl.fan2_pwm_pct);
    }

    // 6. Dual-channel RMT ARGB update (~30 FPS)
    g_argb.update(g_cfg, g_tel, now_ms);

    // 7. LVGL Dashboard refresh (100ms data sync, 10ms LVGL pump)
    if (!g_cfg.standby && (now_ms - g_last_ui_ms) >= 100) {
        g_last_ui_ms = now_ms;
        g_ui.update(g_cfg, g_tel, now_ms, g_btn.holdDurationMs(now_ms));
    }
    if (!g_cfg.standby && (now_ms - g_last_lvgl_ms) >= 10) {
        g_last_lvgl_ms = now_ms;
        lv_timer_handler();
    }

    // 8. Network (Wi-Fi / HTTP / HA MQTT / OTA) & BLE GATT telemetry notify
    g_net.loop(now_ms);
    g_ble.update(g_cfg, g_tel, g_net_cfg, now_ms);

    // 9. Flash-wear-safe 3s debounced NVS persistence
    g_nvs.loop(g_cfg, now_ms);

    delay(2);
}
