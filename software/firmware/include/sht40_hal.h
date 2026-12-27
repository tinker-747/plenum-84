#pragma once

#include <stdint.h>

// Non-blocking I2C SHT40 driver (GPIO8 SDA, GPIO7 SCL, 0x44).
// Gracefully degrades when SHT40 is not populated on J_SHT40.
class Sht40HAL {
public:
    void begin();
    void update(uint32_t now_ms);

    bool  isPresent() const { return present_; }
    float temperatureC() const { return temp_c_; }
    float humidityPct() const { return rh_pct_; }

private:
    enum class State : uint8_t { IDLE, MEASURING };

    State    state_           = State::IDLE;
    bool     present_         = false;
    uint8_t  fail_streak_     = 0;
    uint32_t last_trigger_ms_ = 0;
    float    temp_c_          = 0.0f;
    float    rh_pct_          = 0.0f;

    static uint8_t crc8(const uint8_t* data, uint8_t len);
};
