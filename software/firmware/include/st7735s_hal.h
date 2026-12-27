#pragma once

#include <stdint.h>
#include <SPI.h>

// Native ESP32-S3 SPI2 (FSPI) driver for 1.77" ST7735S (160x128 landscape)
// with configurable rotation, RGB/BGR order, X/Y offset, color inversion,
// PWM backlight dimming and true SLPIN standby mode.
class St7735sHAL {
public:
    void begin(uint8_t initial_brightness_pct = 85);

    void pushPixels(uint16_t x1, uint16_t y1, uint16_t x2, uint16_t y2, const uint16_t* rgb565_swapped);
    void fillScreen(uint16_t rgb565_swapped);

    void setBacklight(uint8_t pct);
    void setSleep(bool sleep);
    bool isSleeping() const { return sleeping_; }

private:
    SPIClass spi_{FSPI};
    bool     sleeping_       = false;
    uint8_t  last_bright_    = 85;

    void writeCmd(uint8_t cmd);
    void writeData(uint8_t data);
    void writeDataBuf(const uint8_t* data, size_t len);
    void setAddrWindow(uint16_t x1, uint16_t y1, uint16_t x2, uint16_t y2);
    void applyMadctl();
};
