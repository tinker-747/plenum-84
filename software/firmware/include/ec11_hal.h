#pragma once

#include <stdint.h>

// Interrupt-driven Gray-code quadrature decoder for bare EC11 encoder
// (GPIO4=A, GPIO5=B, GPIO6=SW; INPUT_PULLUP + onboard 100nF hardware debounce caps).
class Ec11HAL {
public:
    void begin();

    // Atomically consume accumulated signed physical detents (+CW / -CCW)
    int consumeDetents();

    // Raw active-low switch reading (true = pressed)
    bool readButtonRaw() const;
};
