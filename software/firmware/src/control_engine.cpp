#include "control_engine.h"
#include <algorithm>
#include <cmath>

ControlEngine::ControlEngine() = default;

void ControlEngine::reset(uint32_t now_ms, float initial_pct) {
    initialized_        = true;
    last_tick_ms_       = now_ms;
    smoothed_base_pct_  = std::clamp(initial_pct, 0.0f, 100.0f);
    cpu_temp_received_  = false;
    last_cpu_temp_ms_   = 0;
    cpu_temp_raw_c_     = 0.0f;
    hyst_initialized_   = false;
    cpu_temp_latched_c_ = 0.0f;
    for (int i = 0; i < 2; ++i) {
        fan_running_[i]     = (smoothed_base_pct_ > 0.01f);
        kickstart_until_[i] = 0;
        stall_timing_[i]    = false;
        stall_start_ms_[i]  = 0;
        stall_alarm_[i]     = false;
    }
}

bool ControlEngine::updateCpuTemp(float temp_c, uint32_t now_ms) {
    if (!std::isfinite(temp_c) || temp_c < -20.0f || temp_c > 130.0f) {
        return false;
    }

    // If previous sample had expired beyond watchdog, re-seed hysteresis cleanly
    if (cpu_temp_received_ && (now_ms - last_cpu_temp_ms_ > CPU_TEMP_WATCHDOG_MS)) {
        hyst_initialized_ = false;
    }

    cpu_temp_received_ = true;
    last_cpu_temp_ms_  = now_ms;
    cpu_temp_raw_c_    = temp_c;

    if (!hyst_initialized_) {
        cpu_temp_latched_c_ = temp_c;
        hyst_initialized_   = true;
    } else {
        // Symmetric +/-2.0 degC hysteresis deadband + immediate response at >=90 degC critical
        if (temp_c >= cpu_temp_latched_c_ + AUTO_TEMP_HYSTERESIS_C ||
            temp_c <= cpu_temp_latched_c_ - AUTO_TEMP_HYSTERESIS_C ||
            (temp_c >= 90.0f && temp_c > cpu_temp_latched_c_)) {
            cpu_temp_latched_c_ = temp_c;
        }
    }
    return true;
}

bool ControlEngine::isCpuTempValid(uint32_t now_ms) const {
    if (!cpu_temp_received_) {
        return false;
    }
    return (now_ms - last_cpu_temp_ms_) <= CPU_TEMP_WATCHDOG_MS;
}

float ControlEngine::evaluateCurve(const CurvePoint* curve, uint8_t count, float temp_c) {
    if (!curve || count == 0) {
        return CPU_TEMP_FALLBACK_PCT;
    }
    if (temp_c <= curve[0].temp_c) {
        return static_cast<float>(curve[0].pwm_pct);
    }
    if (temp_c >= curve[count - 1].temp_c) {
        return static_cast<float>(curve[count - 1].pwm_pct);
    }
    for (uint8_t i = 0; i + 1 < count; ++i) {
        const float t0 = curve[i].temp_c;
        const float t1 = curve[i + 1].temp_c;
        if (temp_c >= t0 && temp_c <= t1) {
            const float span = t1 - t0;
            if (span <= 0.0001f) {
                return static_cast<float>(curve[i + 1].pwm_pct);
            }
            const float ratio = (temp_c - t0) / span;
            const float p0 = static_cast<float>(curve[i].pwm_pct);
            const float p1 = static_cast<float>(curve[i + 1].pwm_pct);
            return p0 + ratio * (p1 - p0);
        }
    }
    return static_cast<float>(curve[count - 1].pwm_pct);
}

uint8_t ControlEngine::sanitizeManualPct(int pct) {
    if (pct <= 0) {
        return 0;
    }
    if (pct < MANUAL_MIN_NONZERO_PCT) {
        return MANUAL_MIN_NONZERO_PCT;
    }
    if (pct > 100) {
        return 100;
    }
    return static_cast<uint8_t>(pct);
}

uint8_t ControlEngine::stepManualPct(uint8_t current_pct, int detents, uint8_t step_pct) {
    if (detents == 0) {
        return sanitizeManualPct(current_pct);
    }
    if (step_pct == 0) {
        step_pct = 1;
    }

    int cur = current_pct;
    if (detents > 0) {
        if (cur == 0) {
            // Turning up from 0% jumps immediately to 15%, then adds remaining detents
            cur = MANUAL_MIN_NONZERO_PCT + (detents - 1) * static_cast<int>(step_pct);
        } else {
            cur += detents * static_cast<int>(step_pct);
        }
        if (cur > 100) {
            cur = 100;
        }
        return static_cast<uint8_t>(cur);
    } else {
        if (cur == 0) {
            return 0;
        }
        cur += detents * static_cast<int>(step_pct);
        if (cur < MANUAL_MIN_NONZERO_PCT) {
            return 0;
        }
        return static_cast<uint8_t>(cur);
    }
}

float ControlEngine::applyKickstart(uint8_t idx, float base_pct, uint32_t now_ms, bool& active_out) {
    active_out = false;
    if (base_pct <= 0.01f) {
        fan_running_[idx]     = false;
        kickstart_until_[idx] = 0;
        return 0.0f;
    }

    if (!fan_running_[idx]) {
        fan_running_[idx] = true;
        if (base_pct < KICKSTART_THRESHOLD_PCT) {
            kickstart_until_[idx] = now_ms + KICKSTART_DURATION_MS;
        }
    }

    if (kickstart_until_[idx] != 0) {
        if (static_cast<int32_t>(kickstart_until_[idx] - now_ms) > 0) {
            active_out = true;
            return std::max(base_pct, KICKSTART_DUTY_PCT);
        } else {
            kickstart_until_[idx] = 0;
        }
    }

    return base_pct;
}

void ControlEngine::updateStall(uint8_t idx, float applied_pct, uint16_t rpm, uint32_t now_ms) {
    if (applied_pct >= STALL_MIN_PWM_PCT && rpm == 0) {
        if (!stall_timing_[idx]) {
            stall_timing_[idx]   = true;
            stall_start_ms_[idx] = now_ms;
        } else if (now_ms - stall_start_ms_[idx] >= STALL_DETECT_MS) {
            stall_alarm_[idx] = true;
        }
    } else {
        stall_timing_[idx] = false;
        stall_alarm_[idx]  = false;
    }
}

ControlOutput ControlEngine::tick(const CoolerConfig& cfg, uint32_t now_ms,
                                  uint16_t fan1_rpm, uint16_t fan2_rpm) {
    if (!initialized_) {
        reset(now_ms, cfg.standby ? 0.0f : static_cast<float>(cfg.silent_pct));
    }

    uint32_t dt_ms = now_ms - last_tick_ms_;
    if (dt_ms > 500) {
        dt_ms = 500; // Guard against huge jumps after sleep/OTA
    }
    last_tick_ms_ = now_ms;
    const float dt_sec = static_cast<float>(dt_ms) * 0.001f;

    const bool temp_valid = isCpuTempValid(now_ms);
    if (!temp_valid) {
        hyst_initialized_ = false;
    }

    // 1. Resolve target base percentage
    float desired = 0.0f;
    if (cfg.standby) {
        desired = 0.0f;
    } else {
        switch (cfg.mode) {
            case CoolerMode::AUTO:
                desired = temp_valid
                    ? evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, cpu_temp_latched_c_)
                    : CPU_TEMP_FALLBACK_PCT;
                break;
            case CoolerMode::SILENT:
                desired = static_cast<float>(std::clamp<uint8_t>(cfg.silent_pct, 0, 100));
                break;
            case CoolerMode::PERF:
                desired = static_cast<float>(std::clamp<uint8_t>(cfg.perf_pct, 0, 100));
                break;
            case CoolerMode::TURBO:
                desired = static_cast<float>(DEFAULT_TURBO_PCT);
                break;
            case CoolerMode::MANUAL:
                desired = static_cast<float>(sanitizeManualPct(cfg.manual_pct));
                break;
            default:
                desired = CPU_TEMP_FALLBACK_PCT;
                break;
        }
    }

    // 2. Slew-rate limiter (<= 6%/s in AUTO/presets, smooth <= 25%/s in MANUAL, instant stop on standby)
    if (cfg.standby) {
        smoothed_base_pct_ = 0.0f;
    } else if (dt_sec > 0.0f) {
        const float max_rate  = (cfg.mode == CoolerMode::MANUAL)
                                    ? MANUAL_SLEW_RATE_PCT_S
                                    : AUTO_SLEW_RATE_PCT_S;
        const float max_delta = max_rate * dt_sec;
        const float diff      = desired - smoothed_base_pct_;
        if (std::fabs(diff) <= max_delta) {
            smoothed_base_pct_ = desired;
        } else {
            smoothed_base_pct_ += (diff > 0.0f ? max_delta : -max_delta);
        }

        // Avoid lingering in <15% buzz zone when ramping down to 0%
        if (desired <= 0.01f && smoothed_base_pct_ < static_cast<float>(MANUAL_MIN_NONZERO_PCT)) {
            smoothed_base_pct_ = 0.0f;
        }
    }
    smoothed_base_pct_ = std::clamp(smoothed_base_pct_, 0.0f, 100.0f);

    // 3. Anti-beat-frequency dual-fan offset (aligned at 0% and 100%)
    const uint8_t offset = std::min<uint8_t>(cfg.anti_beat_pct, MAX_ANTI_BEAT_PCT);
    float fan1_base = smoothed_base_pct_;
    float fan2_base = 0.0f;
    if (smoothed_base_pct_ <= 0.01f) {
        fan1_base = 0.0f;
        fan2_base = 0.0f;
    } else if (smoothed_base_pct_ >= 99.99f) {
        fan1_base = 100.0f;
        fan2_base = 100.0f;
    } else {
        fan2_base = std::min(100.0f, smoothed_base_pct_ + static_cast<float>(offset));
    }

    // 4. Per-fan low-speed anti-stall kickstart pulse (40% for 500ms)
    bool kick1 = false;
    bool kick2 = false;
    const float fan1_out = applyKickstart(0, fan1_base, now_ms, kick1);
    const float fan2_out = applyKickstart(1, fan2_base, now_ms, kick2);

    // 5. Per-fan tachometer stall monitor (PWM >= 25% & RPM == 0 for 5s)
    updateStall(0, fan1_out, fan1_rpm, now_ms);
    updateStall(1, fan2_out, fan2_rpm, now_ms);

    ControlOutput out;
    out.desired_base_pct   = desired;
    out.smoothed_base_pct  = smoothed_base_pct_;
    out.fan1_pwm_pct       = fan1_out;
    out.fan2_pwm_pct       = fan2_out;
    out.fan1_kickstarting  = kick1;
    out.fan2_kickstarting  = kick2;
    out.fan1_stall_alarm   = stall_alarm_[0];
    out.fan2_stall_alarm   = stall_alarm_[1];
    out.cpu_temp_valid     = temp_valid;
    out.cpu_temp_raw_c     = cpu_temp_raw_c_;
    out.cpu_temp_latched_c = cpu_temp_latched_c_;
    return out;
}
