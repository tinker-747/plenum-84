#include "st7735s_hal.h"
#include "config.h"
#include <Arduino.h>

namespace {
// ST7735S Command Set
static constexpr uint8_t CMD_SWRESET = 0x01;
static constexpr uint8_t CMD_SLPIN   = 0x10;
static constexpr uint8_t CMD_SLPOUT  = 0x11;
static constexpr uint8_t CMD_NORON   = 0x13;
static constexpr uint8_t CMD_INVOFF  = 0x20;
static constexpr uint8_t CMD_INVON   = 0x21;
static constexpr uint8_t CMD_DISPOFF = 0x28;
static constexpr uint8_t CMD_DISPON  = 0x29;
static constexpr uint8_t CMD_CASET   = 0x2A;
static constexpr uint8_t CMD_RASET   = 0x2B;
static constexpr uint8_t CMD_RAMWR   = 0x2C;
static constexpr uint8_t CMD_MADCTL  = 0x36;
static constexpr uint8_t CMD_COLMOD  = 0x3A;
static constexpr uint8_t CMD_FRMCTR1 = 0xB1;
static constexpr uint8_t CMD_FRMCTR2 = 0xB2;
static constexpr uint8_t CMD_FRMCTR3 = 0xB3;
static constexpr uint8_t CMD_INVCTR  = 0xB4;
static constexpr uint8_t CMD_PWCTR1  = 0xC0;
static constexpr uint8_t CMD_PWCTR2  = 0xC1;
static constexpr uint8_t CMD_PWCTR3  = 0xC2;
static constexpr uint8_t CMD_PWCTR4  = 0xC3;
static constexpr uint8_t CMD_PWCTR5  = 0xC4;
static constexpr uint8_t CMD_VMCTR1  = 0xC5;
static constexpr uint8_t CMD_GMCTRP1 = 0xE0;
static constexpr uint8_t CMD_GMCTRN1 = 0xE1;
} // namespace

void St7735sHAL::writeCmd(uint8_t cmd) {
    digitalWrite(PIN_TFT_DC, LOW);
    spi_.transfer(cmd);
}

void St7735sHAL::writeData(uint8_t data) {
    digitalWrite(PIN_TFT_DC, HIGH);
    spi_.transfer(data);
}

void St7735sHAL::writeDataBuf(const uint8_t* data, size_t len) {
    digitalWrite(PIN_TFT_DC, HIGH);
    spi_.writeBytes(data, len);
}

void St7735sHAL::applyMadctl() {
    uint8_t madctl = TFT_COLOR_ORDER_BGR ? 0x08 : 0x00;
    switch (TFT_ROTATION & 0x03) {
        case 0: madctl |= 0x00; break; // Portrait 0 deg
        case 1: madctl |= 0x60; break; // Landscape 90 deg CW (MX | MV)
        case 2: madctl |= 0xC0; break; // Portrait 180 deg (MY | MX)
        case 3: madctl |= 0xA0; break; // Landscape 270 deg (MY | MV)
    }
    writeCmd(CMD_MADCTL);
    writeData(madctl);
}

void St7735sHAL::begin(uint8_t initial_brightness_pct) {
    pinMode(PIN_TFT_CS, OUTPUT);
    pinMode(PIN_TFT_DC, OUTPUT);
    pinMode(PIN_TFT_RES, OUTPUT);
    digitalWrite(PIN_TFT_CS, HIGH);
    digitalWrite(PIN_TFT_DC, HIGH);

    // Backlight off during init to avoid power-on garbage flash.
    // V2.8: Active-HIGH to 8-Pin ST7735 onboard S8050 NPN driver -> pre-drive LOW to defeat module's 10k pull-up!
    pinMode(PIN_TFT_BLK, OUTPUT);
    digitalWrite(PIN_TFT_BLK, TFT_BLK_INVERTED ? HIGH : LOW);
    ledcAttach(PIN_TFT_BLK, TFT_BLK_PWM_FREQ_HZ, TFT_BLK_PWM_RES_BITS);
    if (TFT_BLK_INVERTED) {
        ledcOutputInvert(PIN_TFT_BLK, true);
    }
    ledcWrite(PIN_TFT_BLK, 0);

    // Hardware reset pulse on GPIO13
    digitalWrite(PIN_TFT_RES, HIGH);
    delay(5);
    digitalWrite(PIN_TFT_RES, LOW);
    delay(20);
    digitalWrite(PIN_TFT_RES, HIGH);
    delay(120);

    spi_.begin(PIN_TFT_SCK, -1, PIN_TFT_SDA, PIN_TFT_CS);

    spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_TFT_CS, LOW);

    writeCmd(CMD_SWRESET);
    digitalWrite(PIN_TFT_CS, HIGH);
    spi_.endTransaction();
    delay(150);

    spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_TFT_CS, LOW);

    writeCmd(CMD_SLPOUT);
    digitalWrite(PIN_TFT_CS, HIGH);
    spi_.endTransaction();
    delay(120);

    spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_TFT_CS, LOW);

    static const uint8_t frm1[] = {0x01, 0x2C, 0x2D};
    writeCmd(CMD_FRMCTR1); writeDataBuf(frm1, sizeof(frm1));
    writeCmd(CMD_FRMCTR2); writeDataBuf(frm1, sizeof(frm1));
    static const uint8_t frm3[] = {0x01, 0x2C, 0x2D, 0x01, 0x2C, 0x2D};
    writeCmd(CMD_FRMCTR3); writeDataBuf(frm3, sizeof(frm3));

    writeCmd(CMD_INVCTR); writeData(0x07);

    static const uint8_t pw1[] = {0xA2, 0x02, 0x84};
    writeCmd(CMD_PWCTR1); writeDataBuf(pw1, sizeof(pw1));
    writeCmd(CMD_PWCTR2); writeData(0xC5);
    static const uint8_t pw3[] = {0x0A, 0x00};
    writeCmd(CMD_PWCTR3); writeDataBuf(pw3, sizeof(pw3));
    static const uint8_t pw4[] = {0x8A, 0x2A};
    writeCmd(CMD_PWCTR4); writeDataBuf(pw4, sizeof(pw4));
    static const uint8_t pw5[] = {0x8A, 0xEE};
    writeCmd(CMD_PWCTR5); writeDataBuf(pw5, sizeof(pw5));
    writeCmd(CMD_VMCTR1); writeData(0x0E);

    writeCmd(TFT_INVERT_COLORS ? CMD_INVON : CMD_INVOFF);
    applyMadctl();

    writeCmd(CMD_COLMOD); writeData(0x05); // 16-bit RGB565

    static const uint8_t gm_p[] = {
        0x02, 0x1C, 0x07, 0x12, 0x37, 0x32, 0x29, 0x2D,
        0x29, 0x25, 0x2B, 0x39, 0x00, 0x01, 0x03, 0x10
    };
    static const uint8_t gm_n[] = {
        0x03, 0x1D, 0x07, 0x06, 0x2E, 0x2C, 0x29, 0x2D,
        0x2E, 0x2E, 0x37, 0x3F, 0x00, 0x00, 0x02, 0x10
    };
    writeCmd(CMD_GMCTRP1); writeDataBuf(gm_p, sizeof(gm_p));
    writeCmd(CMD_GMCTRN1); writeDataBuf(gm_n, sizeof(gm_n));

    writeCmd(CMD_NORON);
    writeCmd(CMD_DISPON);

    digitalWrite(PIN_TFT_CS, HIGH);
    spi_.endTransaction();
    delay(20);

    // Clear to Braun deep black (#0A0A0A -> RGB565 0x0841 -> swapped 0x4108) before turning backlight on
    fillScreen(0x4108);
    sleeping_ = false;
    setBacklight(initial_brightness_pct);
}

void St7735sHAL::setAddrWindow(uint16_t x1, uint16_t y1, uint16_t x2, uint16_t y2) {
    const uint16_t xs = x1 + TFT_X_OFFSET;
    const uint16_t xe = x2 + TFT_X_OFFSET;
    const uint16_t ys = y1 + TFT_Y_OFFSET;
    const uint16_t ye = y2 + TFT_Y_OFFSET;

    const uint8_t caset[4] = {
        static_cast<uint8_t>(xs >> 8), static_cast<uint8_t>(xs & 0xFF),
        static_cast<uint8_t>(xe >> 8), static_cast<uint8_t>(xe & 0xFF)
    };
    const uint8_t raset[4] = {
        static_cast<uint8_t>(ys >> 8), static_cast<uint8_t>(ys & 0xFF),
        static_cast<uint8_t>(ye >> 8), static_cast<uint8_t>(ye & 0xFF)
    };

    writeCmd(CMD_CASET); writeDataBuf(caset, 4);
    writeCmd(CMD_RASET); writeDataBuf(raset, 4);
    writeCmd(CMD_RAMWR);
}

void St7735sHAL::pushPixels(uint16_t x1, uint16_t y1, uint16_t x2, uint16_t y2,
                            const uint16_t* rgb565_swapped) {
    if (sleeping_ || !rgb565_swapped) {
        return;
    }
    const size_t pixels = static_cast<size_t>(x2 - x1 + 1) * static_cast<size_t>(y2 - y1 + 1);
    spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_TFT_CS, LOW);
    setAddrWindow(x1, y1, x2, y2);
    writeDataBuf(reinterpret_cast<const uint8_t*>(rgb565_swapped), pixels * 2);
    digitalWrite(PIN_TFT_CS, HIGH);
    spi_.endTransaction();
}

void St7735sHAL::fillScreen(uint16_t rgb565_swapped) {
    uint16_t line[TFT_WIDTH];
    for (uint16_t i = 0; i < TFT_WIDTH; ++i) {
        line[i] = rgb565_swapped;
    }
    spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_TFT_CS, LOW);
    setAddrWindow(0, 0, TFT_WIDTH - 1, TFT_HEIGHT - 1);
    digitalWrite(PIN_TFT_DC, HIGH);
    for (uint16_t y = 0; y < TFT_HEIGHT; ++y) {
        spi_.writeBytes(reinterpret_cast<const uint8_t*>(line), sizeof(line));
    }
    digitalWrite(PIN_TFT_CS, HIGH);
    spi_.endTransaction();
}

void St7735sHAL::setBacklight(uint8_t pct) {
    if (pct > 100) pct = 100;
    last_bright_ = pct;
    if (sleeping_) {
        ledcWrite(PIN_TFT_BLK, 0);
        return;
    }
    // Gentle perceptual gamma (~1.8) for smooth low-end dimming
    uint32_t duty = 0;
    if (pct > 0) {
        const float norm = static_cast<float>(pct) / 100.0f;
        duty = static_cast<uint32_t>(norm * norm * 245.0f + 10.0f);
        if (duty > 255) duty = 255;
    }
    ledcWrite(PIN_TFT_BLK, duty);
}

void St7735sHAL::setSleep(bool sleep) {
    if (sleep == sleeping_) {
        return;
    }
    sleeping_ = sleep;
    if (sleep) {
        ledcWrite(PIN_TFT_BLK, 0);
        spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
        digitalWrite(PIN_TFT_CS, LOW);
        writeCmd(CMD_DISPOFF);
        writeCmd(CMD_SLPIN);
        digitalWrite(PIN_TFT_CS, HIGH);
        spi_.endTransaction();
    } else {
        spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
        digitalWrite(PIN_TFT_CS, LOW);
        writeCmd(CMD_SLPOUT);
        digitalWrite(PIN_TFT_CS, HIGH);
        spi_.endTransaction();
        delay(120);
        spi_.beginTransaction(SPISettings(TFT_SPI_FREQ_HZ, MSBFIRST, SPI_MODE0));
        digitalWrite(PIN_TFT_CS, LOW);
        writeCmd(CMD_DISPON);
        digitalWrite(PIN_TFT_CS, HIGH);
        spi_.endTransaction();
        setBacklight(last_bright_);
    }
}
