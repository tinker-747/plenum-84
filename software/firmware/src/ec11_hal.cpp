#include "ec11_hal.h"
#include "config.h"
#include <Arduino.h>

namespace {

portMUX_TYPE g_ec11_mux = portMUX_INITIALIZER_UNLOCKED;
volatile int32_t g_quarter_steps = 0;
volatile uint8_t g_prev_ab       = 0;

// 16-entry Gray-code quadrature transition table: rejects invalid simultaneous edges
static const int8_t QDEC_TABLE[16] = {
     0, -1, +1,  0,
    +1,  0,  0, -1,
    -1,  0,  0, +1,
     0, +1, -1,  0
};

void IRAM_ATTR onEncoderEdge() {
    const uint8_t a   = static_cast<uint8_t>(digitalRead(PIN_EC11_A));
    const uint8_t b   = static_cast<uint8_t>(digitalRead(PIN_EC11_B));
    const uint8_t cur = static_cast<uint8_t>((a << 1) | b);
    portENTER_CRITICAL_ISR(&g_ec11_mux);
    const uint8_t idx = static_cast<uint8_t>((g_prev_ab << 2) | cur);
    g_prev_ab = cur;
    const int8_t delta = QDEC_TABLE[idx];
    if (delta != 0) {
        g_quarter_steps = g_quarter_steps + delta;
    }
    portEXIT_CRITICAL_ISR(&g_ec11_mux);
}

} // namespace

void Ec11HAL::begin() {
    pinMode(PIN_EC11_A, INPUT_PULLUP);
    pinMode(PIN_EC11_B, INPUT_PULLUP);
    pinMode(PIN_EC11_SW, INPUT_PULLUP);

    g_prev_ab = static_cast<uint8_t>((digitalRead(PIN_EC11_A) << 1) | digitalRead(PIN_EC11_B));
    g_quarter_steps = 0;

    attachInterrupt(digitalPinToInterrupt(PIN_EC11_A), onEncoderEdge, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_EC11_B), onEncoderEdge, CHANGE);
}

int Ec11HAL::consumeDetents() {
    int32_t steps = 0;
    portENTER_CRITICAL(&g_ec11_mux);
    steps = g_quarter_steps;
    const int32_t detents = steps / static_cast<int32_t>(EC11_EDGES_PER_DETENT);
    g_quarter_steps = steps - detents * static_cast<int32_t>(EC11_EDGES_PER_DETENT);
    portEXIT_CRITICAL(&g_ec11_mux);

    return EC11_INVERT_DIR ? static_cast<int>(-detents) : static_cast<int>(detents);
}

bool Ec11HAL::readButtonRaw() const {
    return digitalRead(PIN_EC11_SW) == LOW;
}
