#include <cassert>
#include <cmath>
#include <cstdio>
#include "control_engine.h"
#include "button_fsm.h"

static bool approx(float a, float b, float eps = 0.2f) {
    return std::fabs(a - b) <= eps;
}

static void test_curve_interpolation() {
    CoolerConfig cfg;
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 30.0f), 25.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 45.0f), 25.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 50.0f), 31.5f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 55.0f), 38.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 65.0f), 55.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 75.0f), 75.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 85.0f), 92.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 90.0f), 100.0f));
    assert(approx(ControlEngine::evaluateCurve(cfg.curve, CURVE_POINTS_COUNT, 102.0f), 100.0f));
    std::printf("[PASS] test_curve_interpolation\n");
}

static void test_hysteresis_and_slew_rate() {
    ControlEngine eng;
    CoolerConfig cfg;
    cfg.mode = CoolerMode::AUTO;
    cfg.anti_beat_pct = 3;

    eng.reset(0, 55.0f);
    assert(eng.updateCpuTemp(65.0f, 100));
    auto out = eng.tick(cfg, 100, 1800, 1850);
    assert(approx(out.desired_base_pct, 55.0f));
    assert(approx(out.fan1_pwm_pct, 55.0f));
    assert(approx(out.fan2_pwm_pct, 58.0f)); // +3% anti-beat offset

    // Oscillate within +/- 2 degC -> desired must NOT move at all!
    eng.updateCpuTemp(66.8f, 200);
    out = eng.tick(cfg, 200, 1800, 1850);
    assert(approx(out.desired_base_pct, 55.0f));
    eng.updateCpuTemp(63.2f, 300);
    out = eng.tick(cfg, 300, 1800, 1850);
    assert(approx(out.desired_base_pct, 55.0f));

    // Jump to 75 degC (desired = 75%) -> verify <= 6%/s slew limiter!
    eng.updateCpuTemp(75.0f, 1000);
    out = eng.tick(cfg, 1000, 1800, 1850); // dt=700ms capped at 500ms -> <= 3.0% step
    assert(approx(out.desired_base_pct, 75.0f));
    assert(out.smoothed_base_pct <= 58.05f);

    // Step cleanly by 100ms increments for 1 second -> exact +6.0%/s
    float before = out.smoothed_base_pct;
    for (uint32_t t = 1100; t <= 2000; t += 100) {
        out = eng.tick(cfg, t, 2000, 2060);
    }
    assert(approx(out.smoothed_base_pct - before, 6.0f, 0.05f));
    std::printf("[PASS] test_hysteresis_and_slew_rate\n");
}

static void test_anti_beat_alignment() {
    ControlEngine eng;
    CoolerConfig cfg;
    cfg.anti_beat_pct = 5;

    // 0% aligned
    cfg.mode = CoolerMode::MANUAL;
    cfg.manual_pct = 0;
    eng.reset(0, 0.0f);
    auto out = eng.tick(cfg, 100, 0, 0);
    assert(approx(out.fan1_pwm_pct, 0.0f));
    assert(approx(out.fan2_pwm_pct, 0.0f));

    // Mid-speed offset
    cfg.manual_pct = 50;
    eng.reset(0, 50.0f);
    out = eng.tick(cfg, 100, 1500, 1600);
    assert(approx(out.fan1_pwm_pct, 50.0f));
    assert(approx(out.fan2_pwm_pct, 55.0f));

    // 100% aligned
    cfg.mode = CoolerMode::TURBO;
    eng.reset(0, 100.0f);
    out = eng.tick(cfg, 100, 3000, 3000);
    assert(approx(out.fan1_pwm_pct, 100.0f));
    assert(approx(out.fan2_pwm_pct, 100.0f));
    std::printf("[PASS] test_anti_beat_alignment\n");
}

static void test_kickstart_pulse() {
    ControlEngine eng;
    CoolerConfig cfg;
    cfg.mode = CoolerMode::MANUAL;
    cfg.manual_pct = 18; // < 25% threshold
    cfg.anti_beat_pct = 3;

    eng.reset(0, 0.0f);
    // Start from 0% -> tick at t=100ms
    auto out = eng.tick(cfg, 100, 0, 0);
    assert(out.fan1_kickstarting);
    assert(out.fan2_kickstarting);
    assert(approx(out.fan1_pwm_pct, 40.0f));
    assert(approx(out.fan2_pwm_pct, 40.0f));

    // Still kickstarting at t=500ms (400ms elapsed < 500ms)
    out = eng.tick(cfg, 500, 1200, 1200);
    assert(out.fan1_kickstarting);
    assert(approx(out.fan1_pwm_pct, 40.0f));

    // At t=610ms (510ms elapsed >= 500ms) -> drops back to target
    for (uint32_t t = 610; t <= 1500; t += 100) {
        out = eng.tick(cfg, t, 800, 900);
    }
    assert(!out.fan1_kickstarting);
    assert(!out.fan2_kickstarting);
    assert(approx(out.fan1_pwm_pct, 18.0f));
    assert(approx(out.fan2_pwm_pct, 21.0f));
    std::printf("[PASS] test_kickstart_pulse\n");
}

static void test_stall_and_temp_watchdog() {
    ControlEngine eng;
    CoolerConfig cfg;
    cfg.mode = CoolerMode::AUTO;
    cfg.anti_beat_pct = 3;

    eng.reset(0, 60.0f);
    eng.updateCpuTemp(70.0f, 100);

    // FAN1 spinning, FAN2 stuck at 0 RPM while PWM >= 25%
    auto out = eng.tick(cfg, 1000, 1900, 0);
    assert(!out.fan1_stall_alarm && !out.fan2_stall_alarm);
    out = eng.tick(cfg, 5900, 1900, 0); // 4.9s elapsed
    assert(!out.fan2_stall_alarm);
    out = eng.tick(cfg, 6000, 1900, 0); // 5.0s elapsed -> alarm!
    assert(!out.fan1_stall_alarm && out.fan2_stall_alarm);

    // Recovery when FAN2 resumes spinning
    out = eng.tick(cfg, 6200, 1900, 1500);
    assert(!out.fan2_stall_alarm);

    // CPU temp watchdog: last update at t=100ms, expires after 30000ms (t > 30100ms)
    out = eng.tick(cfg, 30000, 1900, 1950);
    assert(out.cpu_temp_valid);
    out = eng.tick(cfg, 30200, 1900, 1950);
    assert(!out.cpu_temp_valid);
    assert(approx(out.desired_base_pct, 35.0f)); // Smooth fallback to 35%
    std::printf("[PASS] test_stall_and_temp_watchdog\n");
}

static void test_manual_stepping() {
    assert(ControlEngine::stepManualPct(0, +1, 5) == 15);
    assert(ControlEngine::stepManualPct(0, +2, 5) == 20);
    assert(ControlEngine::stepManualPct(15, -1, 5) == 0);
    assert(ControlEngine::stepManualPct(20, -1, 5) == 15);
    assert(ControlEngine::stepManualPct(98, +1, 5) == 100);
    assert(ControlEngine::stepManualPct(0, -1, 5) == 0);
    std::printf("[PASS] test_manual_stepping\n");
}

static void test_button_gestures() {
    ButtonFSM btn;

    // 1. Short press
    assert(btn.update(true, 100) == ButtonEvent::NONE);
    assert(btn.update(true, 130) == ButtonEvent::NONE);  // debounced press
    assert(btn.update(false, 200) == ButtonEvent::NONE);
    assert(btn.update(false, 230) == ButtonEvent::NONE); // debounced release -> waits double-click window
    assert(btn.update(false, 560) == ButtonEvent::SHORT_PRESS); // >320ms later

    // 2. Double click
    assert(btn.update(true, 1000) == ButtonEvent::NONE);
    assert(btn.update(true, 1030) == ButtonEvent::NONE);
    assert(btn.update(false, 1100) == ButtonEvent::NONE);
    assert(btn.update(false, 1130) == ButtonEvent::NONE);
    assert(btn.update(true, 1250) == ButtonEvent::NONE);
    assert(btn.update(true, 1280) == ButtonEvent::NONE);
    assert(btn.update(false, 1350) == ButtonEvent::NONE);
    assert(btn.update(false, 1380) == ButtonEvent::DOUBLE_CLICK);

    // 3. Long press (1.5s..4.99s -> fires on release)
    assert(btn.update(true, 2000) == ButtonEvent::NONE);
    assert(btn.update(true, 2030) == ButtonEvent::NONE);
    assert(btn.update(true, 3600) == ButtonEvent::NONE); // held 1.57s, still held
    assert(btn.update(false, 3700) == ButtonEvent::NONE);
    assert(btn.update(false, 3730) == ButtonEvent::LONG_PRESS);

    // 4. Super-long press (>=5.0s -> fires immediately while held, no duplicate on release)
    assert(btn.update(true, 5000) == ButtonEvent::NONE);
    assert(btn.update(true, 5030) == ButtonEvent::NONE);
    assert(btn.update(true, 9990) == ButtonEvent::NONE);
    assert(btn.update(true, 10030) == ButtonEvent::SUPER_LONG_PRESS);
    assert(btn.update(false, 10500) == ButtonEvent::NONE);
    assert(btn.update(false, 10530) == ButtonEvent::NONE);

    std::printf("[PASS] test_button_gestures\n");
}

int main() {
    test_curve_interpolation();
    test_hysteresis_and_slew_rate();
    test_anti_beat_alignment();
    test_kickstart_pulse();
    test_stall_and_temp_watchdog();
    test_manual_stepping();
    test_button_gestures();
    std::printf("ALL 7 CORE ENGINE & GESTURE UNIT TESTS PASSED!\n");
    return 0;
}
