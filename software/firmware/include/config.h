#pragma once

#include <stdint.h>

// ============================================================================
// Legion R9000P 2023 Dieter Rams Pressure Cooler — V2.8 Carrier Board Config
// Target MCU: Xinwei ESP32-S3-DevKitC-1 N16R8 (16MB Flash + 8MB Octal PSRAM)
// All GPIO pins verified directly against hardware/Legion_R9000P_Carrier_V2_8.epro
// WARNING: GPIO35, GPIO36, GPIO37 are reserved for Octal PSRAM — NEVER USE!
// V2.6 NOTE: Onboard D_5V (SS34) + R_A1/R_A2 (330R) isolate USB 5V from MINI560/ARGB/12V -> safe in-board USB flashing!
// ============================================================================

#define FIRMWARE_VERSION        "1.0.0"
#define HARDWARE_REVISION       "V2.8"
#define DEVICE_MODEL            "Legion R9000P Pressure Cooler"
#define DEVICE_MANUFACTURER     "DIY Dieter Rams / Braun Edition"
#define DEVICE_HOSTNAME         "legion-cooler"
#define BLE_DEVICE_NAME         "Legion-Cooler-R9000P"
#define AP_SETUP_SSID           "Legion-Cooler-Setup"
#define AP_SETUP_PASS           ""  // Empty = open AP for easy first-time setup

// ----------------------------------------------------------------------------
// 1. Dual 4-Pin PWM Fans (330R + 2N7000 Full-3.3V Vgs Open-Drain Inverting Drive, 25 kHz)
// ----------------------------------------------------------------------------
static constexpr uint8_t  PIN_FAN1_PWM             = 1;   // MCU_PWM1 -> R_P1(330R) -> Q1(2N7000) -> FAN1_PWM
static constexpr uint8_t  PIN_FAN1_FG              = 42;  // FAN1_FG (onboard 10k pull-up to 3.3V)
static constexpr uint8_t  PIN_FAN2_PWM             = 2;   // MCU_PWM2 -> R_P2(330R) -> Q2(2N7000) -> FAN2_PWM
static constexpr uint8_t  PIN_FAN2_FG              = 41;  // FAN2_FG (onboard 10k pull-up to 3.3V)

static constexpr uint32_t FAN_PWM_FREQ_HZ          = 25000;
static constexpr uint8_t  FAN_PWM_RES_BITS         = 10;   // 0..1023 (max 11-bit @ 25kHz on 80MHz APB)
static constexpr bool     FAN_PWM_INVERTED         = true; // MUST stay true for V2.8 2N7000 open-drain inverter!
static constexpr uint8_t  FAN_TACH_PULSES_PER_REV  = 2;    // Standard 4-pin PC fan: RPM = Hz * 30

// ----------------------------------------------------------------------------
// 2. Dual Independent 5V ARGB Channels (SN74AHCT125N DIP-14 Non-Inverting + 330 Ohm In/Out)
// ----------------------------------------------------------------------------
static constexpr uint8_t  PIN_ARGB1                = 40;   // Left fan ARGB (RMT TX ch0)
static constexpr uint8_t  PIN_ARGB2                = 39;   // Right fan ARGB (RMT TX ch1)

// Adjust per your 12cm ARGB fan LED count (commonly 8 or 12 LEDs per fan)
static constexpr uint8_t  ARGB_NUM_LEDS_LEFT       = 8;
static constexpr uint8_t  ARGB_NUM_LEDS_RIGHT      = 8;
static constexpr uint8_t  ARGB_MAX_LEDS_PER_CH     = 32;
static constexpr bool     ARGB_COLOR_ORDER_GRB     = true; // WS2812B / SK6812 standard GRB
static constexpr uint8_t  ARGB_MAX_BRIGHTNESS_PCT  = 75;   // Protects MINI560 5V rail thermal headroom

// ----------------------------------------------------------------------------
// 3. 1.8" ST7735 Color TFT (SPI2 / FSPI, 160x128 Landscape)
//    J_TFT Pinout: 1=GND 2=3V3 3=SCK 4=SDA 5=RES 6=DC 7=CS 8=BL (Direct to module onboard S8050 + 1k/10k driver)
// ----------------------------------------------------------------------------
static constexpr uint8_t  PIN_TFT_SCK              = 12;   // SPI2 CLK
static constexpr uint8_t  PIN_TFT_SDA              = 11;   // SPI2 MOSI
static constexpr uint8_t  PIN_TFT_RES              = 13;   // V2.3 verified GPIO13 (NOT IO9)
static constexpr uint8_t  PIN_TFT_DC               = 9;    // V2.3 verified GPIO9
static constexpr uint8_t  PIN_TFT_CS               = 10;   // V2.3 verified GPIO10
static constexpr uint8_t  PIN_TFT_BLK              = 14;   // Active-HIGH PWM to screen onboard S8050 NPN driver (2.6mA)

static constexpr uint16_t TFT_WIDTH                = 160;
static constexpr uint16_t TFT_HEIGHT               = 128;
static constexpr uint32_t TFT_SPI_FREQ_HZ          = 27000000; // 27MHz reliable over XH2.54 cable
static constexpr uint32_t TFT_BLK_PWM_FREQ_HZ      = 5000;
static constexpr uint8_t  TFT_BLK_PWM_RES_BITS     = 8;
static constexpr bool     TFT_BLK_INVERTED         = false; // V2.8: Active-HIGH for 8-Pin ST7735 onboard S8050 NPN driver (HIGH=ON, LOW=OFF)

// Screen calibration tunables (adjust if your 1.8" ST7735 batch differs)
static constexpr uint8_t  TFT_ROTATION             = 1;     // 1 = Landscape 90deg, 3 = Landscape 270deg (flip 1<->3 if upside down)
static constexpr bool     TFT_COLOR_ORDER_BGR      = true;  // true = BGR (most ST7735S), false = RGB (flip if orange looks blue)
static constexpr bool     TFT_INVERT_COLORS        = false; // flip to true if black background looks white
static constexpr uint8_t  TFT_X_OFFSET             = 0;     // 0, 1, or 2 if edge pixel garbage appears
static constexpr uint8_t  TFT_Y_OFFSET             = 0;     // 0, 1, or 2 if edge pixel garbage appears

// When SHT40 is absent: false -> show "IN --°C" (exact Braun mockup); true -> show "L/R" RPM
static constexpr bool     UI_FALLBACK_SHOW_LR_RPM  = false;

// ----------------------------------------------------------------------------
// 4. Bare EC11 Rotary Encoder (100nF hardware debounce caps on A/B)
//    J_EC11 Pinout: 1=A 2=B 3=SW 4=GND
// ----------------------------------------------------------------------------
static constexpr uint8_t  PIN_EC11_A               = 4;    // INPUT_PULLUP
static constexpr uint8_t  PIN_EC11_B               = 5;    // INPUT_PULLUP
static constexpr uint8_t  PIN_EC11_SW              = 6;    // INPUT_PULLUP, active LOW

static constexpr bool     EC11_INVERT_DIR          = false; // Flip to true if CW decreases speed
static constexpr uint8_t  EC11_EDGES_PER_DETENT    = 4;     // Standard full-step EC11 = 4 (half-step = 2)
static constexpr uint8_t  EC11_MANUAL_STEP_PCT     = 5;     // % change per physical detent

// Button gesture timings (ms)
static constexpr uint32_t BTN_DEBOUNCE_MS          = 25;
static constexpr uint32_t BTN_DOUBLE_CLICK_MS      = 320;
static constexpr uint32_t BTN_LONG_PRESS_MS        = 1500;
static constexpr uint32_t BTN_SUPER_LONG_PRESS_MS  = 5000;

// ----------------------------------------------------------------------------
// 5. Optional SHT40 Intake Temp/Humidity Sensor (I2C 0x44, Graceful Fallback)
//    J_SHT40 Pinout: 1=3V3 2=GND 3=SDA 4=SCL
// ----------------------------------------------------------------------------
static constexpr uint8_t  PIN_I2C_SDA              = 8;     // V2.3 verified GPIO8
static constexpr uint8_t  PIN_I2C_SCL              = 7;     // V2.3 verified GPIO7
static constexpr uint8_t  SHT40_I2C_ADDR           = 0x44;
static constexpr uint32_t I2C_CLOCK_HZ             = 100000;

// ----------------------------------------------------------------------------
// 6. Thermal Control, Anti-Beat-Frequency, Watchdog & NVS Defaults
// ----------------------------------------------------------------------------
static constexpr uint8_t  DEFAULT_SILENT_PCT       = 30;
static constexpr uint8_t  DEFAULT_PERF_PCT         = 75;
static constexpr uint8_t  DEFAULT_TURBO_PCT        = 100;
static constexpr uint8_t  DEFAULT_MANUAL_PCT       = 45;
static constexpr uint8_t  MANUAL_MIN_NONZERO_PCT   = 15;

static constexpr uint8_t  DEFAULT_ANTI_BEAT_PCT    = 3;     // FAN2 = FAN1 + 3% (aligned at 0% & 100%)
static constexpr uint8_t  MAX_ANTI_BEAT_PCT        = 8;

static constexpr float    AUTO_TEMP_HYSTERESIS_C   = 2.0f;  // +/- 2 degC deadband
static constexpr float    AUTO_SLEW_RATE_PCT_S     = 6.0f;  // <= 6%/s smooth acoustic ramp
static constexpr float    MANUAL_SLEW_RATE_PCT_S   = 25.0f; // Crisp yet smooth knob response

static constexpr float    KICKSTART_THRESHOLD_PCT  = 25.0f; // Trigger when starting from 0% to <25%
static constexpr float    KICKSTART_DUTY_PCT       = 40.0f; // 40% breakaway pulse
static constexpr uint32_t KICKSTART_DURATION_MS    = 500;   // 500ms pulse duration

static constexpr float    STALL_MIN_PWM_PCT        = 25.0f; // Monitor stall when PWM >= 25%
static constexpr uint32_t STALL_DETECT_MS          = 5000;  // 5s of 0 RPM -> stall alarm

static constexpr uint32_t CPU_TEMP_WATCHDOG_MS     = 30000; // 30s without PC temp -> fallback
static constexpr float    CPU_TEMP_FALLBACK_PCT    = 35.0f; // Gentle 35% fallback in AUTO

static constexpr uint32_t NVS_SAVE_DEBOUNCE_MS     = 3000;  // Delay NVS write 3s after last edit
static constexpr uint32_t UI_HUD_TIMEOUT_MS        = 1500;  // 1.5s manual percentage HUD

// Default 6-point AUTO thermal curve (editable at runtime or here)
static constexpr uint8_t  CURVE_POINTS_COUNT       = 6;
static constexpr float    DEFAULT_CURVE_TEMPS[CURVE_POINTS_COUNT] = {
    45.0f, 55.0f, 65.0f, 75.0f, 85.0f, 90.0f
};
static constexpr uint8_t  DEFAULT_CURVE_PWMS[CURVE_POINTS_COUNT] = {
    25, 38, 55, 75, 92, 100
};

// ----------------------------------------------------------------------------
// 7. Optional Compile-Time Wi-Fi / MQTT Defaults (Leave empty to configure via AP/BLE)
// ----------------------------------------------------------------------------
#define DEFAULT_WIFI_SSID           ""
#define DEFAULT_WIFI_PASS           ""
#define DEFAULT_MQTT_HOST           ""
#define DEFAULT_MQTT_PORT           1883
#define DEFAULT_MQTT_USER           ""
#define DEFAULT_MQTT_PASS           ""
#define DEFAULT_MQTT_PREFIX         "legion_cooler"
#define DEFAULT_HA_DISC_PREFIX      "homeassistant"
