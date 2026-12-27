#pragma once

#include <stdint.h>

// ESP32-S3 hardware driver for dual 25kHz inverted PWM fans (2N7000 open-drain)
// and 2-pulse/rev tachometer RPM measurement.
class FanHAL {
public:
    void begin(float initial_pwm_pct = 35.0f);

    // Apply PWM percentage (0..100%) to fan1 (GPIO1) and fan2 (GPIO2)
    void setPwm(float fan1_pct, float fan2_pct);

    // Call periodically in main loop; updates RPM every 1000ms
    void updateTach(uint32_t now_ms);

    uint16_t fan1Rpm() const { return rpm_[0]; }
    uint16_t fan2Rpm() const { return rpm_[1]; }

private:
    uint32_t last_tach_ms_ = 0;
    uint16_t rpm_[2]       = {0, 0};

    void writeChannel(uint8_t pin, float pct);
};
