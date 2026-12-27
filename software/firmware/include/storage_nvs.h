#pragma once

#include <stdint.h>
#include "cooler_types.h"

// Flash-wear-safe NVS persistence (3s debounced write for runtime settings,
// immediate write on explicit Wi-Fi/MQTT configuration changes).
class StorageNVS {
public:
    void loadCoolerConfig(CoolerConfig& cfg);
    void loadNetworkConfig(NetworkConfig& net);

    void markCoolerDirty(uint32_t now_ms);
    void loop(const CoolerConfig& cfg, uint32_t now_ms);
    void flushNow(const CoolerConfig& cfg);

    void saveNetworkConfig(const NetworkConfig& net);

private:
    bool     dirty_          = false;
    uint32_t last_change_ms_ = 0;
};
