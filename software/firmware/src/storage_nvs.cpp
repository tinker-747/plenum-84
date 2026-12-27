#include "storage_nvs.h"
#include "config.h"
#include <Preferences.h>
#include <string.h>

namespace {
static constexpr const char* NS_COOLER = "cooler_v23";
static constexpr const char* NS_NET    = "net_v23";
} // namespace

void StorageNVS::loadCoolerConfig(CoolerConfig& cfg) {
    Preferences prefs;
    if (!prefs.begin(NS_COOLER, true)) {
        return;
    }

    const uint8_t m = prefs.getUChar("mode", static_cast<uint8_t>(CoolerMode::AUTO));
    cfg.mode = (m < static_cast<uint8_t>(CoolerMode::COUNT))
                   ? static_cast<CoolerMode>(m)
                   : CoolerMode::AUTO;

    cfg.manual_pct    = prefs.getUChar("man_pct", DEFAULT_MANUAL_PCT);
    cfg.silent_pct    = prefs.getUChar("sil_pct", DEFAULT_SILENT_PCT);
    cfg.perf_pct      = prefs.getUChar("prf_pct", DEFAULT_PERF_PCT);
    cfg.anti_beat_pct = prefs.getUChar("beat", DEFAULT_ANTI_BEAT_PCT);
    if (cfg.anti_beat_pct > MAX_ANTI_BEAT_PCT) {
        cfg.anti_beat_pct = MAX_ANTI_BEAT_PCT;
    }

    const uint8_t ap = prefs.getUChar("argb_p", static_cast<uint8_t>(ArgbPreset::BRAUN_AMBER));
    cfg.argb_preset = (ap < static_cast<uint8_t>(ArgbPreset::COUNT))
                          ? static_cast<ArgbPreset>(ap)
                          : ArgbPreset::BRAUN_AMBER;
    const uint8_t lap = prefs.getUChar("argb_lp", static_cast<uint8_t>(ArgbPreset::BRAUN_AMBER));
    cfg.argb_last_on_preset = (lap < static_cast<uint8_t>(ArgbPreset::OFF))
                                  ? static_cast<ArgbPreset>(lap)
                                  : ArgbPreset::BRAUN_AMBER;
    cfg.argb_enabled    = prefs.getBool("argb_en", true);
    cfg.argb_brightness = prefs.getUChar("argb_br", 80);
    if (cfg.argb_brightness > 100) cfg.argb_brightness = 100;

    cfg.tft_brightness = prefs.getUChar("tft_br", 85);
    if (cfg.tft_brightness < 10) cfg.tft_brightness = 10;
    if (cfg.tft_brightness > 100) cfg.tft_brightness = 100;

    // Never boot stuck in silent standby across power outage; always wake active
    cfg.standby = false;

    if (prefs.isKey("curve")) {
        CurvePoint tmp[CURVE_POINTS_COUNT];
        if (prefs.getBytes("curve", tmp, sizeof(tmp)) == sizeof(tmp)) {
            bool valid = true;
            for (uint8_t i = 0; i < CURVE_POINTS_COUNT; ++i) {
                if (tmp[i].temp_c < 0.0f || tmp[i].temp_c > 120.0f || tmp[i].pwm_pct > 100) {
                    valid = false;
                    break;
                }
                if (i > 0 && tmp[i].temp_c <= tmp[i - 1].temp_c) {
                    valid = false;
                    break;
                }
            }
            if (valid) {
                memcpy(cfg.curve, tmp, sizeof(tmp));
            }
        }
    }

    prefs.end();
}

void StorageNVS::loadNetworkConfig(NetworkConfig& net) {
    Preferences prefs;
    if (!prefs.begin(NS_NET, true)) {
        return;
    }

    auto readStr = [&](const char* key, char* dst, size_t max_len, const char* def_val) {
        String s = prefs.getString(key, def_val);
        strncpy(dst, s.c_str(), max_len - 1);
        dst[max_len - 1] = '\0';
    };

    readStr("w_ssid", net.wifi_ssid, sizeof(net.wifi_ssid), DEFAULT_WIFI_SSID);
    readStr("w_pass", net.wifi_pass, sizeof(net.wifi_pass), DEFAULT_WIFI_PASS);
    readStr("m_host", net.mqtt_host, sizeof(net.mqtt_host), DEFAULT_MQTT_HOST);
    net.mqtt_port = prefs.getUShort("m_port", DEFAULT_MQTT_PORT);
    readStr("m_user", net.mqtt_user, sizeof(net.mqtt_user), DEFAULT_MQTT_USER);
    readStr("m_pass", net.mqtt_pass, sizeof(net.mqtt_pass), DEFAULT_MQTT_PASS);
    readStr("m_pref", net.mqtt_prefix, sizeof(net.mqtt_prefix), DEFAULT_MQTT_PREFIX);
    readStr("ha_pre", net.ha_disc_prefix, sizeof(net.ha_disc_prefix), DEFAULT_HA_DISC_PREFIX);

    prefs.end();
}

void StorageNVS::markCoolerDirty(uint32_t now_ms) {
    dirty_          = true;
    last_change_ms_ = now_ms;
}

void StorageNVS::loop(const CoolerConfig& cfg, uint32_t now_ms) {
    if (!dirty_) {
        return;
    }
    if ((now_ms - last_change_ms_) >= NVS_SAVE_DEBOUNCE_MS) {
        flushNow(cfg);
    }
}

void StorageNVS::flushNow(const CoolerConfig& cfg) {
    dirty_ = false;
    Preferences prefs;
    if (!prefs.begin(NS_COOLER, false)) {
        return;
    }

    prefs.putUChar("mode", static_cast<uint8_t>(cfg.mode));
    prefs.putUChar("man_pct", cfg.manual_pct);
    prefs.putUChar("sil_pct", cfg.silent_pct);
    prefs.putUChar("prf_pct", cfg.perf_pct);
    prefs.putUChar("beat", cfg.anti_beat_pct);
    prefs.putUChar("argb_p", static_cast<uint8_t>(cfg.argb_preset));
    prefs.putUChar("argb_lp", static_cast<uint8_t>(cfg.argb_last_on_preset));
    prefs.putBool("argb_en", cfg.argb_enabled);
    prefs.putUChar("argb_br", cfg.argb_brightness);
    prefs.putUChar("tft_br", cfg.tft_brightness);
    prefs.putBytes("curve", cfg.curve, sizeof(cfg.curve));

    prefs.end();
}

void StorageNVS::saveNetworkConfig(const NetworkConfig& net) {
    Preferences prefs;
    if (!prefs.begin(NS_NET, false)) {
        return;
    }

    prefs.putString("w_ssid", net.wifi_ssid);
    prefs.putString("w_pass", net.wifi_pass);
    prefs.putString("m_host", net.mqtt_host);
    prefs.putUShort("m_port", net.mqtt_port);
    prefs.putString("m_user", net.mqtt_user);
    prefs.putString("m_pass", net.mqtt_pass);
    prefs.putString("m_pref", net.mqtt_prefix);
    prefs.putString("ha_pre", net.ha_disc_prefix);

    prefs.end();
}
