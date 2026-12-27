#pragma once

#include <stdint.h>
#include <functional>
#include <string>
#include <WiFi.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <HTTPUpdateServer.h>
#include <PubSubClient.h>
#include "cooler_types.h"

struct NetCallbacks {
    std::function<void(float temp_c)>                                onCpuTemp;
    std::function<bool(const std::string& json_payload)>             onControlJson;
    std::function<bool(const std::string& json_payload, bool& wifi_changed)> onConfigJson;
};

// Wi-Fi STA + Fallback AP Captive Portal + mDNS + Local HTTP REST API & Web UI +
// Home Assistant MQTT Auto-Discovery + ArduinoOTA & HTTP OTA (/update).
class NetService {
public:
    void begin(const CoolerConfig* cfg, const CoolerTelemetry* tel,
               const NetworkConfig* net, NetCallbacks cbs);

    void loop(uint32_t now_ms);
    void applyNetworkConfig(uint32_t now_ms);
    void notifyStateChanged();

    bool isWifiConnected() const { return wifi_connected_; }
    bool isApMode() const { return ap_active_; }
    bool isMqttConnected() const { return mqtt_connected_; }
    void copyIpString(char* dst, size_t len) const;

private:
    const CoolerConfig*    cfg_ = nullptr;
    const CoolerTelemetry* tel_ = nullptr;
    const NetworkConfig*   net_ = nullptr;
    NetCallbacks           cbs_;

    WebServer        http_{80};
    HTTPUpdateServer ota_updater_;
    DNSServer        dns_;
    WiFiClient       wifi_client_;
    PubSubClient     mqtt_{wifi_client_};

    char     device_id_[24]       = "legion_cooler";
    bool     wifi_connected_      = false;
    bool     ap_active_           = false;
    bool     mqtt_connected_      = false;
    bool     mdns_started_        = false;
    bool     ota_started_         = false;
    bool     discovery_published_ = false;
    bool     state_dirty_         = true;

    uint32_t wifi_start_ms_       = 0;
    uint32_t last_wifi_retry_ms_  = 0;
    uint32_t last_mqtt_retry_ms_  = 0;
    uint32_t last_mqtt_pub_ms_    = 0;

    void startWifi(uint32_t now_ms);
    void startAp();
    void stopAp();
    void setupHttpRoutes();
    void handleWifiState(uint32_t now_ms);
    void handleMqtt(uint32_t now_ms);

    void publishHaDiscovery();
    void publishSingleDiscovery(const char* component, const char* obj_id, const std::string& payload);
    void publishMqttState();
    void onMqttMessage(char* topic, uint8_t* payload, unsigned int length);

    std::string buildStatusJson() const;
    void sendCorsHeaders();
};
