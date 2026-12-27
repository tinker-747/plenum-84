#include "sht40_hal.h"
#include "config.h"
#include <Arduino.h>
#include <Wire.h>

namespace {
static constexpr uint8_t  SHT40_CMD_MEASURE_HIGH = 0xFD;
static constexpr uint32_t SHT40_MEASURE_WAIT_MS  = 12;
static constexpr uint32_t SHT40_POLL_OK_MS       = 2000;
static constexpr uint32_t SHT40_POLL_ABSENT_MS   = 10000;
} // namespace

uint8_t Sht40HAL::crc8(const uint8_t* data, uint8_t len) {
    uint8_t crc = 0xFF;
    for (uint8_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (uint8_t b = 0; b < 8; ++b) {
            crc = (crc & 0x80) ? static_cast<uint8_t>((crc << 1) ^ 0x31) : static_cast<uint8_t>(crc << 1);
        }
    }
    return crc;
}

void Sht40HAL::begin() {
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, I2C_CLOCK_HZ);
    Wire.setTimeOut(20); // Strict 20ms timeout so absent/unplugged sensor never stalls loop

    // Single quick non-blocking probe
    Wire.beginTransmission(SHT40_I2C_ADDR);
    if (Wire.endTransmission() == 0) {
        present_     = true;
        fail_streak_ = 0;
    } else {
        present_     = false;
        fail_streak_ = 3;
    }
    state_           = State::IDLE;
    last_trigger_ms_ = 0;
}

void Sht40HAL::update(uint32_t now_ms) {
    if (state_ == State::IDLE) {
        const uint32_t interval = present_ ? SHT40_POLL_OK_MS : SHT40_POLL_ABSENT_MS;
        if (last_trigger_ms_ != 0 && (now_ms - last_trigger_ms_) < interval) {
            return;
        }
        last_trigger_ms_ = now_ms;

        Wire.beginTransmission(SHT40_I2C_ADDR);
        Wire.write(SHT40_CMD_MEASURE_HIGH);
        if (Wire.endTransmission() == 0) {
            state_ = State::MEASURING;
        } else {
            if (fail_streak_ < 3) {
                fail_streak_++;
            }
            if (fail_streak_ >= 2) {
                present_ = false;
            }
        }
        return;
    }

    // State::MEASURING
    if ((now_ms - last_trigger_ms_) < SHT40_MEASURE_WAIT_MS) {
        return;
    }
    state_ = State::IDLE;

    uint8_t buf[6] = {0};
    const uint8_t got = Wire.requestFrom(static_cast<uint16_t>(SHT40_I2C_ADDR), static_cast<uint8_t>(6), true);
    if (got != 6) {
        if (++fail_streak_ >= 2) {
            present_ = false;
        }
        return;
    }
    for (uint8_t i = 0; i < 6; ++i) {
        buf[i] = Wire.read();
    }

    if (crc8(buf, 2) != buf[2] || crc8(buf + 3, 2) != buf[5]) {
        if (++fail_streak_ >= 2) {
            present_ = false;
        }
        return;
    }

    const uint16_t raw_t  = (static_cast<uint16_t>(buf[0]) << 8) | buf[1];
    const uint16_t raw_rh = (static_cast<uint16_t>(buf[3]) << 8) | buf[4];

    temp_c_ = -45.0f + 175.0f * (static_cast<float>(raw_t) / 65535.0f);
    rh_pct_ = -6.0f + 125.0f * (static_cast<float>(raw_rh) / 65535.0f);
    if (rh_pct_ < 0.0f) rh_pct_ = 0.0f;
    if (rh_pct_ > 100.0f) rh_pct_ = 100.0f;

    fail_streak_ = 0;
    present_     = true;
}
