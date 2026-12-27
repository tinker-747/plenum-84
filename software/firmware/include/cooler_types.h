#pragma once

#include <stdint.h>
#include "config.h"

enum class CoolerMode : uint8_t {
    AUTO   = 0,
    SILENT = 1,
    PERF   = 2,
    TURBO  = 3,
    MANUAL = 4,
    COUNT  = 5
};

enum class ArgbPreset : uint8_t {
    BRAUN_AMBER   = 0,
    THERMAL_SYNC  = 1,
    SOFT_BREATH   = 2,
    DUAL_SPECTRUM = 3,
    OFF           = 4,
    COUNT         = 5
};

inline const char* coolerModeToString(CoolerMode m) {
    switch (m) {
        case CoolerMode::AUTO:   return "AUTO";
        case CoolerMode::SILENT: return "SILENT";
        case CoolerMode::PERF:   return "PERF";
        case CoolerMode::TURBO:  return "TURBO";
        case CoolerMode::MANUAL: return "MANUAL";
        default:                 return "AUTO";
    }
}

inline const char* coolerModeToShortString(CoolerMode m) {
    switch (m) {
        case CoolerMode::AUTO:   return "AUTO";
        case CoolerMode::SILENT: return "SILENT";
        case CoolerMode::PERF:   return "PERF";
        case CoolerMode::TURBO:  return "TURBO";
        case CoolerMode::MANUAL: return "MAN";
        default:                 return "AUTO";
    }
}

inline const char* argbPresetToString(ArgbPreset p) {
    switch (p) {
        case ArgbPreset::BRAUN_AMBER:   return "Braun Amber";
        case ArgbPreset::THERMAL_SYNC:  return "Thermal Sync";
        case ArgbPreset::SOFT_BREATH:   return "Soft Breath";
        case ArgbPreset::DUAL_SPECTRUM: return "Dual Spectrum";
        case ArgbPreset::OFF:           return "Off";
        default:                        return "Braun Amber";
    }
}

struct CurvePoint {
    float   temp_c;
    uint8_t pwm_pct;
};

struct CoolerConfig {
    CoolerMode mode                = CoolerMode::AUTO;
    uint8_t    manual_pct          = DEFAULT_MANUAL_PCT;
    uint8_t    silent_pct          = DEFAULT_SILENT_PCT;
    uint8_t    perf_pct            = DEFAULT_PERF_PCT;
    uint8_t    anti_beat_pct       = DEFAULT_ANTI_BEAT_PCT;

    ArgbPreset argb_preset         = ArgbPreset::BRAUN_AMBER;
    ArgbPreset argb_last_on_preset = ArgbPreset::BRAUN_AMBER;
    bool       argb_enabled        = true;
    uint8_t    argb_brightness     = 80; // User 0..100 (capped at ARGB_MAX_BRIGHTNESS_PCT in HAL)

    uint8_t    tft_brightness      = 85; // 10..100%
    bool       standby             = false;

    CurvePoint curve[CURVE_POINTS_COUNT] = {
        {DEFAULT_CURVE_TEMPS[0], DEFAULT_CURVE_PWMS[0]},
        {DEFAULT_CURVE_TEMPS[1], DEFAULT_CURVE_PWMS[1]},
        {DEFAULT_CURVE_TEMPS[2], DEFAULT_CURVE_PWMS[2]},
        {DEFAULT_CURVE_TEMPS[3], DEFAULT_CURVE_PWMS[3]},
        {DEFAULT_CURVE_TEMPS[4], DEFAULT_CURVE_PWMS[4]},
        {DEFAULT_CURVE_TEMPS[5], DEFAULT_CURVE_PWMS[5]}
    };
};

struct NetworkConfig {
    char     wifi_ssid[64]       = DEFAULT_WIFI_SSID;
    char     wifi_pass[64]       = DEFAULT_WIFI_PASS;
    char     mqtt_host[64]       = DEFAULT_MQTT_HOST;
    uint16_t mqtt_port           = DEFAULT_MQTT_PORT;
    char     mqtt_user[48]       = DEFAULT_MQTT_USER;
    char     mqtt_pass[64]       = DEFAULT_MQTT_PASS;
    char     mqtt_prefix[32]     = DEFAULT_MQTT_PREFIX;
    char     ha_disc_prefix[32]  = DEFAULT_HA_DISC_PREFIX;
};

struct ControlOutput {
    float desired_base_pct   = 0.0f;
    float smoothed_base_pct  = 0.0f;
    float fan1_pwm_pct       = 0.0f;
    float fan2_pwm_pct       = 0.0f;
    bool  fan1_kickstarting  = false;
    bool  fan2_kickstarting  = false;
    bool  fan1_stall_alarm   = false;
    bool  fan2_stall_alarm   = false;
    bool  cpu_temp_valid     = false;
    float cpu_temp_raw_c     = 0.0f;
    float cpu_temp_latched_c = 0.0f;
};

struct CoolerTelemetry {
    ControlOutput ctrl;
    uint16_t fan1_rpm        = 0;
    uint16_t fan2_rpm        = 0;
    bool     sht40_present   = false;
    float    intake_temp_c   = 0.0f;
    float    intake_rh_pct   = 0.0f;
    bool     wifi_connected  = false;
    bool     ap_mode         = false;
    bool     mqtt_connected  = false;
    bool     ble_connected   = false;
    int8_t   wifi_rssi       = 0;
    char     ip_addr[20]     = "0.0.0.0";
    uint32_t uptime_sec      = 0;
};
