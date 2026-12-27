#pragma once

#include <stdint.h>
#include "config.h"

enum class ButtonEvent : uint8_t {
    NONE             = 0,
    SHORT_PRESS      = 1,
    DOUBLE_CLICK     = 2,
    LONG_PRESS       = 3, // Released after [1.5s, 5.0s)
    SUPER_LONG_PRESS = 4  // Fires immediately upon holding >= 5.0s
};

// Pure platform-independent EC11 push-button gesture state machine.
class ButtonFSM {
public:
    ButtonFSM() = default;

    void reset();

    // Call periodically (e.g. every 5-10ms) with raw pressed state (true = pressed)
    ButtonEvent update(bool raw_pressed, uint32_t now_ms);

    // Suppress current press cycle (used when waking from standby on press-down)
    void suppressCurrentPress();

    bool     isPressed() const { return stable_pressed_; }
    uint32_t holdDurationMs(uint32_t now_ms) const;

private:
    bool     raw_last_          = false;
    uint32_t raw_changed_ms_    = 0;
    bool     stable_pressed_    = false;

    uint32_t press_start_ms_    = 0;
    bool     super_long_fired_  = false;
    bool     suppressed_        = false;

    bool     waiting_second_    = false;
    uint32_t first_release_ms_  = 0;
};
