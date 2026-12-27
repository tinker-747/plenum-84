#include "button_fsm.h"

void ButtonFSM::reset() {
    raw_last_         = false;
    raw_changed_ms_   = 0;
    stable_pressed_   = false;
    press_start_ms_   = 0;
    super_long_fired_ = false;
    suppressed_       = false;
    waiting_second_   = false;
    first_release_ms_ = 0;
}

void ButtonFSM::suppressCurrentPress() {
    suppressed_     = true;
    waiting_second_ = false;
}

uint32_t ButtonFSM::holdDurationMs(uint32_t now_ms) const {
    if (!stable_pressed_ || suppressed_) {
        return 0;
    }
    return now_ms - press_start_ms_;
}

ButtonEvent ButtonFSM::update(bool raw_pressed, uint32_t now_ms) {
    // 1. Hardware debounce filter
    if (raw_pressed != raw_last_) {
        raw_last_       = raw_pressed;
        raw_changed_ms_ = now_ms;
    }

    bool prev_stable = stable_pressed_;
    if ((now_ms - raw_changed_ms_) >= BTN_DEBOUNCE_MS) {
        stable_pressed_ = raw_last_;
    }

    // 2. Rising edge (button just pressed)
    if (stable_pressed_ && !prev_stable) {
        press_start_ms_   = now_ms;
        super_long_fired_ = false;
        suppressed_       = false;
        return ButtonEvent::NONE;
    }

    // 3. Held state — check 5s super-long-press immediately
    if (stable_pressed_) {
        if (!suppressed_ && !super_long_fired_ &&
            (now_ms - press_start_ms_) >= BTN_SUPER_LONG_PRESS_MS) {
            super_long_fired_ = true;
            waiting_second_   = false;
            return ButtonEvent::SUPER_LONG_PRESS;
        }
        return ButtonEvent::NONE;
    }

    // 4. Falling edge (button just released)
    if (!stable_pressed_ && prev_stable) {
        if (suppressed_ || super_long_fired_) {
            suppressed_       = false;
            super_long_fired_ = false;
            return ButtonEvent::NONE;
        }

        const uint32_t held_ms = now_ms - press_start_ms_;
        if (held_ms >= BTN_LONG_PRESS_MS) {
            waiting_second_ = false;
            return ButtonEvent::LONG_PRESS;
        }

        // Short release: either completes a double-click or starts the double-click window
        if (waiting_second_ && (now_ms - first_release_ms_) <= BTN_DOUBLE_CLICK_MS) {
            waiting_second_ = false;
            return ButtonEvent::DOUBLE_CLICK;
        } else {
            waiting_second_   = true;
            first_release_ms_ = now_ms;
            return ButtonEvent::NONE;
        }
    }

    // 5. Idle state — flush pending single short press once double-click window expires
    if (waiting_second_ && (now_ms - first_release_ms_) > BTN_DOUBLE_CLICK_MS) {
        waiting_second_ = false;
        return ButtonEvent::SHORT_PRESS;
    }

    return ButtonEvent::NONE;
}
