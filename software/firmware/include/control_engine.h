#pragma once

#include <stdint.h>
#include "cooler_types.h"

// Pure platform-independent thermal & dual-fan anti-beat-frequency controller.
// Decoupled from ESP32 HAL so every spec rule can be exhaustively unit-tested.
class ControlEngine {
public:
    ControlEngine();

    void reset(uint32_t now_ms, float initial_pct = 0.0f);

    // Feed a new R9000P CPU temperature sample (returns false if out of physical bounds)
    bool updateCpuTemp(float temp_c, uint32_t now_ms);

    // Piecewise linear interpolation on the configured thermal curve
    static float evaluateCurve(const CurvePoint* curve, uint8_t count, float temp_c);

    // Quantize manual target obeying 0% or 15..100% rule
    static uint8_t sanitizeManualPct(int pct);

    // Apply encoder detents in MANUAL mode obeying 0% <-> 15%..100% jump
    static uint8_t stepManualPct(uint8_t current_pct, int detents, uint8_t step_pct = EC11_MANUAL_STEP_PCT);

    // Advance engine by elapsed time since last tick
    ControlOutput tick(const CoolerConfig& cfg, uint32_t now_ms, uint16_t fan1_rpm, uint16_t fan2_rpm);

    bool isCpuTempValid(uint32_t now_ms) const;

private:
    bool     initialized_         = false;
    uint32_t last_tick_ms_        = 0;

    bool     cpu_temp_received_   = false;
    uint32_t last_cpu_temp_ms_    = 0;
    float    cpu_temp_raw_c_      = 0.0f;
    bool     hyst_initialized_    = false;
    float    cpu_temp_latched_c_  = 0.0f;

    float    smoothed_base_pct_   = 0.0f;

    bool     fan_running_[2]      = {false, false};
    uint32_t kickstart_until_[2]  = {0, 0};

    bool     stall_timing_[2]     = {false, false};
    uint32_t stall_start_ms_[2]   = {0, 0};
    bool     stall_alarm_[2]      = {false, false};

    float applyKickstart(uint8_t idx, float base_pct, uint32_t now_ms, bool& active_out);
    void  updateStall(uint8_t idx, float applied_pct, uint16_t rpm, uint32_t now_ms);
};
