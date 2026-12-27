#include "fan_hal.h"
#include "config.h"
#include <Arduino.h>
#include <esp_timer.h>
#include <math.h>

namespace {

portMUX_TYPE g_tach_mux = portMUX_INITIALIZER_UNLOCKED;
volatile uint32_t g_pulses[2]       = {0, 0};
volatile int64_t  g_last_edge_us[2] = {0, 0};

// 120us blanking filters out PWM switching noise while safely allowing up to 250,000 RPM
static constexpr int64_t TACH_MIN_EDGE_US = 120;

void IRAM_ATTR onFan1Pulse() {
    const int64_t now = esp_timer_get_time();
    portENTER_CRITICAL_ISR(&g_tach_mux);
    if (now - g_last_edge_us[0] >= TACH_MIN_EDGE_US) {
        g_last_edge_us[0] = now;
        g_pulses[0] = g_pulses[0] + 1;
    }
    portEXIT_CRITICAL_ISR(&g_tach_mux);
}

void IRAM_ATTR onFan2Pulse() {
    const int64_t now = esp_timer_get_time();
    portENTER_CRITICAL_ISR(&g_tach_mux);
    if (now - g_last_edge_us[1] >= TACH_MIN_EDGE_US) {
        g_last_edge_us[1] = now;
        g_pulses[1] = g_pulses[1] + 1;
    }
    portEXIT_CRITICAL_ISR(&g_tach_mux);
}

} // namespace

void FanHAL::begin(float initial_pwm_pct) {
    // Immediately configure 25kHz inverted LEDC PWM to exit reset fail-open cleanly
    ledcAttach(PIN_FAN1_PWM, FAN_PWM_FREQ_HZ, FAN_PWM_RES_BITS);
    ledcAttach(PIN_FAN2_PWM, FAN_PWM_FREQ_HZ, FAN_PWM_RES_BITS);

    if (FAN_PWM_INVERTED) {
        ledcOutputInvert(PIN_FAN1_PWM, true);
        ledcOutputInvert(PIN_FAN2_PWM, true);
    }

    setPwm(initial_pwm_pct, initial_pwm_pct);

    // Tach inputs have onboard 10k pull-up to 3.3V; INPUT_PULLUP adds safe idle high if unplugged
    pinMode(PIN_FAN1_FG, INPUT_PULLUP);
    pinMode(PIN_FAN2_FG, INPUT_PULLUP);
    attachInterrupt(digitalPinToInterrupt(PIN_FAN1_FG), onFan1Pulse, FALLING);
    attachInterrupt(digitalPinToInterrupt(PIN_FAN2_FG), onFan2Pulse, FALLING);

    last_tach_ms_ = millis();
}

void FanHAL::writeChannel(uint8_t pin, float pct) {
    if (pct < 0.0f) pct = 0.0f;
    if (pct > 100.0f) pct = 100.0f;
    const uint32_t max_duty = (1UL << FAN_PWM_RES_BITS) - 1UL;
    const uint32_t duty = static_cast<uint32_t>(lroundf((pct * static_cast<float>(max_duty)) / 100.0f));
    ledcWrite(pin, duty);
}

void FanHAL::setPwm(float fan1_pct, float fan2_pct) {
    writeChannel(PIN_FAN1_PWM, fan1_pct);
    writeChannel(PIN_FAN2_PWM, fan2_pct);
}

void FanHAL::updateTach(uint32_t now_ms) {
    const uint32_t dt_ms = now_ms - last_tach_ms_;
    if (dt_ms < 1000) {
        return;
    }
    last_tach_ms_ = now_ms;

    uint32_t p1 = 0;
    uint32_t p2 = 0;
    portENTER_CRITICAL(&g_tach_mux);
    p1 = g_pulses[0];
    p2 = g_pulses[1];
    g_pulses[0] = 0;
    g_pulses[1] = 0;
    portEXIT_CRITICAL(&g_tach_mux);

    // RPM = (pulses / pulses_per_rev) * (60000 / dt_ms) -> for 2 PPR @ 1000ms: RPM = Hz * 30
    const uint64_t denom = static_cast<uint64_t>(FAN_TACH_PULSES_PER_REV) * static_cast<uint64_t>(dt_ms);
    const uint64_t r1 = (static_cast<uint64_t>(p1) * 60000ULL + denom / 2) / denom;
    const uint64_t r2 = (static_cast<uint64_t>(p2) * 60000ULL + denom / 2) / denom;

    rpm_[0] = (r1 > 65535ULL) ? 65535 : static_cast<uint16_t>(r1);
    rpm_[1] = (r2 > 65535ULL) ? 65535 : static_cast<uint16_t>(r2);
}
