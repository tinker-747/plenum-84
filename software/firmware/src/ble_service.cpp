#include "ble_service.h"
#include "config.h"
#include <Arduino.h>
#include <ArduinoJson.h>
#include <NimBLEDevice.h>

namespace {

portMUX_TYPE g_ble_mux = portMUX_INITIALIZER_UNLOCKED;

class CoolerServerCallbacks : public NimBLEServerCallbacks {
public:
    explicit CoolerServerCallbacks(BleService* owner) : owner_(owner) {}

    void onConnect(NimBLEServer* pServer, NimBLEConnInfo& connInfo) override {
        (void)pServer;
        (void)connInfo;
        owner_->onClientConnected(true);
    }

    void onDisconnect(NimBLEServer* pServer, NimBLEConnInfo& connInfo, int reason) override {
        (void)connInfo;
        (void)reason;
        owner_->onClientConnected(false);
        owner_->onSubscribed(false);
        NimBLEDevice::startAdvertising();
        (void)pServer;
    }

private:
    BleService* owner_;
};

class TelemetryCharCallbacks : public NimBLECharacteristicCallbacks {
public:
    explicit TelemetryCharCallbacks(BleService* owner) : owner_(owner) {}

    void onSubscribe(NimBLECharacteristic* pChar, NimBLEConnInfo& connInfo, uint16_t subValue) override {
        (void)pChar;
        (void)connInfo;
        owner_->onSubscribed(subValue != 0);
    }

private:
    BleService* owner_;
};

class CommandCharCallbacks : public NimBLECharacteristicCallbacks {
public:
    explicit CommandCharCallbacks(BleService* owner) : owner_(owner) {}

    void onWrite(NimBLECharacteristic* pChar, NimBLEConnInfo& connInfo) override {
        (void)connInfo;
        std::string val = pChar->getValue();
        if (!val.empty()) {
            owner_->enqueueCommand(val);
        }
    }

private:
    BleService* owner_;
};

class ConfigCharCallbacks : public NimBLECharacteristicCallbacks {
public:
    explicit ConfigCharCallbacks(BleService* owner) : owner_(owner) {}

    void onWrite(NimBLECharacteristic* pChar, NimBLEConnInfo& connInfo) override {
        (void)connInfo;
        std::string val = pChar->getValue();
        if (!val.empty()) {
            owner_->enqueueConfigWrite(val);
        }
    }

private:
    BleService* owner_;
};

} // namespace

void BleService::begin(const NetworkConfig& net) {
    NimBLEDevice::init(BLE_DEVICE_NAME);
    NimBLEDevice::setMTU(512);
    NimBLEDevice::setPower(ESP_PWR_LVL_P3);

    NimBLEServer* srv = NimBLEDevice::createServer();
    srv->setCallbacks(new CoolerServerCallbacks(this));
    server_ = srv;

    NimBLEService* svc = srv->createService(SERVICE_UUID);

    NimBLECharacteristic* c_tel = svc->createCharacteristic(
        TELEMETRY_UUID, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY
    );
    c_tel->setCallbacks(new TelemetryCharCallbacks(this));
    c_tel->setValue("{}");
    char_telemetry_ = c_tel;

    NimBLECharacteristic* c_cmd = svc->createCharacteristic(
        COMMAND_UUID, NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_NR
    );
    c_cmd->setCallbacks(new CommandCharCallbacks(this));
    char_command_ = c_cmd;

    NimBLECharacteristic* c_cfg = svc->createCharacteristic(
        CONFIG_UUID, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::WRITE
    );
    c_cfg->setCallbacks(new ConfigCharCallbacks(this));
    char_config_ = c_cfg;

    refreshConfigChar(net);
    srv->start();

    NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
    adv->addServiceUUID(SERVICE_UUID);
    adv->setName(BLE_DEVICE_NAME);
    adv->enableScanResponse(true);
    adv->start();
}

void BleService::onClientConnected(bool conn) {
    connected_ = conn;
}

void BleService::onSubscribed(bool sub) {
    subscribed_ = sub;
}

void BleService::enqueueCommand(const std::string& payload) {
    portENTER_CRITICAL(&g_ble_mux);
    pending_cmd_ = payload;
    has_cmd_     = true;
    portEXIT_CRITICAL(&g_ble_mux);
}

void BleService::enqueueConfigWrite(const std::string& payload) {
    portENTER_CRITICAL(&g_ble_mux);
    pending_cfg_ = payload;
    has_cfg_     = true;
    portEXIT_CRITICAL(&g_ble_mux);
}

bool BleService::popCommand(std::string& out_json) {
    bool got = false;
    portENTER_CRITICAL(&g_ble_mux);
    if (has_cmd_) {
        out_json = pending_cmd_;
        pending_cmd_.clear();
        has_cmd_ = false;
        got = true;
    }
    portEXIT_CRITICAL(&g_ble_mux);
    return got;
}

bool BleService::popConfigWrite(std::string& out_json) {
    bool got = false;
    portENTER_CRITICAL(&g_ble_mux);
    if (has_cfg_) {
        out_json = pending_cfg_;
        pending_cfg_.clear();
        has_cfg_ = false;
        got = true;
    }
    portEXIT_CRITICAL(&g_ble_mux);
    return got;
}

void BleService::refreshConfigChar(const NetworkConfig& net) {
    if (!char_config_) return;
    JsonDocument doc;
    doc["wifi_ssid"]      = net.wifi_ssid;
    doc["wifi_pass_set"]  = (net.wifi_pass[0] != '\0');
    doc["mqtt_host"]      = net.mqtt_host;
    doc["mqtt_port"]      = net.mqtt_port;
    doc["mqtt_user"]      = net.mqtt_user;
    doc["mqtt_prefix"]    = net.mqtt_prefix;
    doc["ha_disc_prefix"] = net.ha_disc_prefix;

    std::string out;
    serializeJson(doc, out);
    static_cast<NimBLECharacteristic*>(char_config_)->setValue(out);
}

void BleService::update(const CoolerConfig& cfg, const CoolerTelemetry& tel,
                        const NetworkConfig& net, uint32_t now_ms) {
    if (!char_telemetry_) return;
    if (last_notify_ms_ != 0 && (now_ms - last_notify_ms_) < 1000) {
        return;
    }
    last_notify_ms_ = now_ms;

    JsonDocument doc;
    doc["mode"]        = coolerModeToString(cfg.mode);
    doc["standby"]     = cfg.standby;
    doc["pwm"]         = static_cast<int>(lroundf(tel.ctrl.smoothed_base_pct));
    doc["pwm1"]        = static_cast<int>(lroundf(tel.ctrl.fan1_pwm_pct));
    doc["pwm2"]        = static_cast<int>(lroundf(tel.ctrl.fan2_pwm_pct));
    doc["manual_pct"]  = cfg.manual_pct;
    doc["anti_beat"]   = cfg.anti_beat_pct;
    doc["rpm1"]        = tel.fan1_rpm;
    doc["rpm2"]        = tel.fan2_rpm;
    doc["stall1"]      = tel.ctrl.fan1_stall_alarm;
    doc["stall2"]      = tel.ctrl.fan2_stall_alarm;

    if (tel.ctrl.cpu_temp_valid) {
        doc["cpu_temp"] = roundf(tel.ctrl.cpu_temp_raw_c * 10.0f) / 10.0f;
    } else {
        doc["cpu_temp"] = nullptr;
    }

    doc["sht40"] = tel.sht40_present;
    if (tel.sht40_present) {
        doc["in_temp"] = roundf(tel.intake_temp_c * 10.0f) / 10.0f;
        doc["in_rh"]   = roundf(tel.intake_rh_pct * 10.0f) / 10.0f;
    } else {
        doc["in_temp"] = nullptr;
        doc["in_rh"]   = nullptr;
    }

    doc["argb_en"]     = cfg.argb_enabled;
    doc["argb_preset"] = static_cast<uint8_t>(cfg.argb_preset);
    doc["argb_name"]   = argbPresetToString(cfg.argb_preset);
    doc["argb_brt"]    = cfg.argb_brightness;
    doc["tft_brt"]     = cfg.tft_brightness;
    doc["wifi"]        = tel.wifi_connected;
    doc["ap"]          = tel.ap_mode;
    doc["mqtt"]        = tel.mqtt_connected;
    doc["ip"]          = tel.ip_addr;
    doc["fw"]          = FIRMWARE_VERSION;
    doc["hw"]          = HARDWARE_REVISION;

    std::string payload;
    serializeJson(doc, payload);

    auto* c_tel = static_cast<NimBLECharacteristic*>(char_telemetry_);
    c_tel->setValue(payload);
    if (connected_ && subscribed_) {
        c_tel->notify();
    }
    (void)net;
}
