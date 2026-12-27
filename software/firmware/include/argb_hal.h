#pragma once

#include <stdint.h>
#include "cooler_types.h"

// Dual independent ESP32-S3 hardware RMT TX driver for 5V WS2812B/SK6812 (GRB)
// Left fan: GPIO40, Right fan: GPIO39 (via SN74AHCT125DR non-inverting buffer + 330 Ohm).
// Enforces ARGB_MAX_BRIGHTNESS_PCT (75%) software cap to protect MINI560 5V rail.
class ArgbHAL {
public:
    void begin();
    void update(const CoolerConfig& cfg, const CoolerTelemetry& tel, uint32_t now_ms, bool force = false);

private:
    struct Rgb {
        uint8_t r;
        uint8_t g;
        uint8_t b;
    };

    bool     rmt_ok_[2]     = {false, false};
    uint32_t last_frame_ms_ = 0;
    Rgb      buf_left_[ARGB_MAX_LEDS_PER_CH];
    Rgb      buf_right_[ARGB_MAX_LEDS_PER_CH];

    static Rgb hsvToRgb(float h_deg, float s, float v);
    static Rgb lerpRgb(Rgb a, Rgb b, float t);
    void sendChannel(uint8_t pin, bool ready, const Rgb* pixels, uint8_t count, float brightness_scale);
};
