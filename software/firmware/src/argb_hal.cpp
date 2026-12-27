#include "argb_hal.h"
#include "config.h"
#include <Arduino.h>
#include <math.h>
#include <string.h>

namespace {
static constexpr uint32_t ARGB_FRAME_INTERVAL_MS = 33; // ~30 FPS smooth animations
static constexpr float    TWO_PI_F               = 6.2831853f;
} // namespace

void ArgbHAL::begin() {
    rmt_ok_[0] = rmtInit(PIN_ARGB1, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000);
    rmt_ok_[1] = rmtInit(PIN_ARGB2, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000);
    memset(buf_left_, 0, sizeof(buf_left_));
    memset(buf_right_, 0, sizeof(buf_right_));
    sendChannel(PIN_ARGB1, rmt_ok_[0], buf_left_, ARGB_NUM_LEDS_LEFT, 0.0f);
    sendChannel(PIN_ARGB2, rmt_ok_[1], buf_right_, ARGB_NUM_LEDS_RIGHT, 0.0f);
    last_frame_ms_ = 0;
}

ArgbHAL::Rgb ArgbHAL::lerpRgb(Rgb a, Rgb b, float t) {
    if (t < 0.0f) t = 0.0f;
    if (t > 1.0f) t = 1.0f;
    return Rgb{
        static_cast<uint8_t>(a.r + (b.r - a.r) * t),
        static_cast<uint8_t>(a.g + (b.g - a.g) * t),
        static_cast<uint8_t>(a.b + (b.b - a.b) * t)
    };
}

ArgbHAL::Rgb ArgbHAL::hsvToRgb(float h_deg, float s, float v) {
    while (h_deg < 0.0f) h_deg += 360.0f;
    while (h_deg >= 360.0f) h_deg -= 360.0f;
    const float c = v * s;
    const float x = c * (1.0f - fabsf(fmodf(h_deg / 60.0f, 2.0f) - 1.0f));
    const float m = v - c;
    float r = 0, g = 0, b = 0;
    if      (h_deg < 60.0f)  { r = c; g = x; b = 0; }
    else if (h_deg < 120.0f) { r = x; g = c; b = 0; }
    else if (h_deg < 180.0f) { r = 0; g = c; b = x; }
    else if (h_deg < 240.0f) { r = 0; g = x; b = c; }
    else if (h_deg < 300.0f) { r = x; g = 0; b = c; }
    else                     { r = c; g = 0; b = x; }
    return Rgb{
        static_cast<uint8_t>((r + m) * 255.0f),
        static_cast<uint8_t>((g + m) * 255.0f),
        static_cast<uint8_t>((b + m) * 255.0f)
    };
}

void ArgbHAL::sendChannel(uint8_t pin, bool ready, const Rgb* pixels, uint8_t count, float brightness_scale) {
    if (!ready || count == 0) {
        return;
    }
    if (count > ARGB_MAX_LEDS_PER_CH) {
        count = ARGB_MAX_LEDS_PER_CH;
    }
    if (brightness_scale < 0.0f) brightness_scale = 0.0f;
    if (brightness_scale > 1.0f) brightness_scale = 1.0f;

    // 24 RMT symbols per LED (max 32 LEDs = 768 symbols = 3KB stack/static)
    static rmt_data_t symbols[ARGB_MAX_LEDS_PER_CH * 24];
    size_t idx = 0;

    for (uint8_t n = 0; n < count; ++n) {
        const uint8_t r = static_cast<uint8_t>(pixels[n].r * brightness_scale);
        const uint8_t g = static_cast<uint8_t>(pixels[n].g * brightness_scale);
        const uint8_t b = static_cast<uint8_t>(pixels[n].b * brightness_scale);

        uint8_t bytes[3];
        if (ARGB_COLOR_ORDER_GRB) {
            bytes[0] = g;
            bytes[1] = r;
            bytes[2] = b;
        } else {
            bytes[0] = r;
            bytes[1] = g;
            bytes[2] = b;
        }

        for (int c = 0; c < 3; ++c) {
            for (int bit = 7; bit >= 0; --bit) {
                if (bytes[c] & (1U << bit)) {
                    symbols[idx].level0    = 1;
                    symbols[idx].duration0 = 8; // 800 ns
                    symbols[idx].level1    = 0;
                    symbols[idx].duration1 = 4; // 400 ns
                } else {
                    symbols[idx].level0    = 1;
                    symbols[idx].duration0 = 4; // 400 ns
                    symbols[idx].level1    = 0;
                    symbols[idx].duration1 = 8; // 800 ns
                }
                idx++;
            }
        }
    }

    rmtWrite(pin, symbols, idx, 50);
}

void ArgbHAL::update(const CoolerConfig& cfg, const CoolerTelemetry& tel, uint32_t now_ms, bool force) {
    if (!force && last_frame_ms_ != 0 && (now_ms - last_frame_ms_) < ARGB_FRAME_INTERVAL_MS) {
        return;
    }
    last_frame_ms_ = now_ms;

    const uint8_t n_left  = (ARGB_NUM_LEDS_LEFT  <= ARGB_MAX_LEDS_PER_CH) ? ARGB_NUM_LEDS_LEFT  : ARGB_MAX_LEDS_PER_CH;
    const uint8_t n_right = (ARGB_NUM_LEDS_RIGHT <= ARGB_MAX_LEDS_PER_CH) ? ARGB_NUM_LEDS_RIGHT : ARGB_MAX_LEDS_PER_CH;

    // Hardware protection cap: user 0..100% scaled by ARGB_MAX_BRIGHTNESS_PCT (75%)
    const float user_pct = (cfg.argb_brightness > 100) ? 100.0f : static_cast<float>(cfg.argb_brightness);
    const float cap_scale = (user_pct / 100.0f) * (static_cast<float>(ARGB_MAX_BRIGHTNESS_PCT) / 100.0f);

    if (cfg.standby || !cfg.argb_enabled || cfg.argb_preset == ArgbPreset::OFF || cap_scale <= 0.001f) {
        memset(buf_left_, 0, sizeof(buf_left_));
        memset(buf_right_, 0, sizeof(buf_right_));
        sendChannel(PIN_ARGB1, rmt_ok_[0], buf_left_, n_left, 0.0f);
        sendChannel(PIN_ARGB2, rmt_ok_[1], buf_right_, n_right, 0.0f);
        return;
    }

    // Subtle visual alert if either fan has stalled (slow red pulse on the stalled fan only!)
    const Rgb braun_amber{232, 90, 27};
    const float t_sec = static_cast<float>(now_ms) * 0.001f;

    switch (cfg.argb_preset) {
        case ArgbPreset::BRAUN_AMBER: {
            for (uint8_t i = 0; i < n_left; ++i)  buf_left_[i]  = braun_amber;
            for (uint8_t i = 0; i < n_right; ++i) buf_right_[i] = braun_amber;
            break;
        }
        case ArgbPreset::THERMAL_SYNC: {
            Rgb col{195, 178, 158}; // Warm neutral white fallback when CPU temp unavailable
            if (tel.ctrl.cpu_temp_valid) {
                const float tc = tel.ctrl.cpu_temp_raw_c;
                const Rgb ice_blue{155, 210, 255};
                const Rgb alarm_red{255, 38, 28};
                if (tc <= 45.0f) {
                    col = ice_blue;
                } else if (tc < 65.0f) {
                    col = lerpRgb(ice_blue, braun_amber, (tc - 45.0f) / 20.0f);
                } else if (tc < 85.0f) {
                    col = lerpRgb(braun_amber, alarm_red, (tc - 65.0f) / 20.0f);
                } else {
                    // Gentle warning pulse >=85C
                    const float pulse = 0.65f + 0.35f * sinf(t_sec * 4.5f);
                    col = Rgb{
                        static_cast<uint8_t>(alarm_red.r * pulse),
                        static_cast<uint8_t>(alarm_red.g * pulse),
                        static_cast<uint8_t>(alarm_red.b * pulse)
                    };
                }
            }
            for (uint8_t i = 0; i < n_left; ++i)  buf_left_[i]  = col;
            for (uint8_t i = 0; i < n_right; ++i) buf_right_[i] = col;
            break;
        }
        case ArgbPreset::SOFT_BREATH: {
            // 4.2s smooth sine breathing in Braun Amber (never fully dark: 14%..100%)
            const float wave = 0.5f - 0.5f * cosf(t_sec * (TWO_PI_F / 4.2f));
            const float mult = 0.14f + 0.86f * wave;
            const Rgb col{
                static_cast<uint8_t>(braun_amber.r * mult),
                static_cast<uint8_t>(braun_amber.g * mult),
                static_cast<uint8_t>(braun_amber.b * mult)
            };
            for (uint8_t i = 0; i < n_left; ++i)  buf_left_[i]  = col;
            for (uint8_t i = 0; i < n_right; ++i) buf_right_[i] = col;
            break;
        }
        case ArgbPreset::DUAL_SPECTRUM: {
            // Restrained low-saturation dual-fan gradient with 180-deg phase shift between L & R
            const float base_hue = fmodf(t_sec * 22.0f, 360.0f);
            for (uint8_t i = 0; i < n_left; ++i) {
                const float h = base_hue + (static_cast<float>(i) * 40.0f / static_cast<float>(n_left));
                buf_left_[i] = hsvToRgb(h, 0.72f, 0.95f);
            }
            for (uint8_t i = 0; i < n_right; ++i) {
                const float h = base_hue + 180.0f + (static_cast<float>(i) * 40.0f / static_cast<float>(n_right));
                buf_right_[i] = hsvToRgb(h, 0.72f, 0.95f);
            }
            break;
        }
        default:
            memset(buf_left_, 0, sizeof(buf_left_));
            memset(buf_right_, 0, sizeof(buf_right_));
            break;
    }

    // Override individual stalled fan channel with calm 1Hz red alert pulse
    const float stall_pulse = 0.35f + 0.65f * (0.5f + 0.5f * sinf(t_sec * TWO_PI_F));
    if (tel.ctrl.fan1_stall_alarm) {
        const Rgb red{static_cast<uint8_t>(255 * stall_pulse), 24, 24};
        for (uint8_t i = 0; i < n_left; ++i) buf_left_[i] = red;
    }
    if (tel.ctrl.fan2_stall_alarm) {
        const Rgb red{static_cast<uint8_t>(255 * stall_pulse), 24, 24};
        for (uint8_t i = 0; i < n_right; ++i) buf_right_[i] = red;
    }

    sendChannel(PIN_ARGB1, rmt_ok_[0], buf_left_, n_left, cap_scale);
    sendChannel(PIN_ARGB2, rmt_ok_[1], buf_right_, n_right, cap_scale);
}
