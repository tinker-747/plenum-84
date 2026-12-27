#pragma once

#include <stdint.h>
#include <string>
#include "cooler_types.h"

// Native BLE 5.0 GATT Service powered by NimBLE-Arduino 2.x.
// Compatible with software/web_ble/index.html (single-file Web Bluetooth console).
// Thread-safe: BLE writes are buffered and drained synchronously in main loop.
class BleService {
public:
    static constexpr const char* SERVICE_UUID   = "7a500001-b5a3-f393-e0a9-e50e24dcca9e";
    static constexpr const char* TELEMETRY_UUID = "7a500002-b5a3-f393-e0a9-e50e24dcca9e";
    static constexpr const char* COMMAND_UUID   = "7a500003-b5a3-f393-e0a9-e50e24dcca9e";
    static constexpr const char* CONFIG_UUID    = "7a500004-b5a3-f393-e0a9-e50e24dcca9e";

    void begin(const NetworkConfig& net);

    // Push live JSON status every 1s to subscribed BLE client
    void update(const CoolerConfig& cfg, const CoolerTelemetry& tel,
                const NetworkConfig& net, uint32_t now_ms);

    // Refresh cached BLE config read value only when network config changes
    void refreshConfigChar(const NetworkConfig& net);

    bool isConnected() const { return connected_; }

    // Drain any pending JSON command or config payload written by BLE client
    bool popCommand(std::string& out_json);
    bool popConfigWrite(std::string& out_json);

    // Internal hooks invoked from NimBLE callbacks
    void onClientConnected(bool conn);
    void onSubscribed(bool sub);
    void enqueueCommand(const std::string& payload);
    void enqueueConfigWrite(const std::string& payload);

private:
    bool        connected_      = false;
    bool        subscribed_     = false;
    uint32_t    last_notify_ms_ = 0;

    void*       server_         = nullptr;
    void*       char_telemetry_ = nullptr;
    void*       char_command_   = nullptr;
    void*       char_config_    = nullptr;

    bool        has_cmd_        = false;
    std::string pending_cmd_;
    bool        has_cfg_        = false;
    std::string pending_cfg_;
};
