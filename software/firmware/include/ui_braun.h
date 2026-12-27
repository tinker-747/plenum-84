#pragma once

#include <stdint.h>
#include <lvgl.h>
#include "cooler_types.h"
#include "st7735s_hal.h"

// Dieter Rams / Braun Swiss Grid LVGL Dashboard (160x128 landscape)
// Visual reference: renders/02_console_closeup.png & lvgl_ui_preview.png
class UiBraun {
public:
    enum class Page : uint8_t {
        MAIN     = 0,
        HUD      = 1, // 1.5s giant manual percentage overlay
        SETTINGS = 2, // Minimalist secondary settings menu
        NET_INFO = 3  // Read-only Network / BLE / Dual-RPM detail sub-card
    };

    enum class SettingItem : uint8_t {
        RGB_MODE   = 0,
        RGB_BRIGHT = 1,
        TFT_BRIGHT = 2,
        ANTI_BEAT  = 3,
        NET_INFO   = 4,
        EXIT       = 5,
        COUNT      = 6
    };

    void begin(St7735sHAL* display);

    // Update all UI elements from live config & telemetry
    void update(const CoolerConfig& cfg, const CoolerTelemetry& tel,
                uint32_t now_ms, uint32_t btn_hold_ms);

    // Show 1.5s Manual percentage HUD overlay
    void showManualHud(uint8_t target_pct, uint8_t anti_beat_pct, uint32_t now_ms);

    // Toggle secondary Settings page (long-press 1.5s)
    void enterSettings();
    void exitSettings();

    // Handle EC11 rotation & short-press while inside SETTINGS / NET_INFO
    // Returns true if config changed (caller should mark NVS dirty & apply HAL)
    bool handleSettingsRotate(int detents, CoolerConfig& cfg);
    bool handleSettingsPress(CoolerConfig& cfg);

    Page currentPage() const { return page_; }
    bool isInSettings() const { return page_ == Page::SETTINGS || page_ == Page::NET_INFO; }

private:
    static constexpr uint8_t SEG_COUNT = 16;

    St7735sHAL* display_ = nullptr;
    Page        page_    = Page::MAIN;

    uint32_t hud_expire_ms_ = 0;
    uint8_t  hud_pct_       = 0;
    uint8_t  hud_beat_      = 0;

    uint8_t  set_cursor_    = 0;
    bool     set_editing_   = false;

    // LVGL display driver & partial frame buffer (160x32 = 10KB SRAM)
    lv_disp_draw_buf_t draw_buf_;
    lv_color_t         buf1_[TFT_WIDTH * 32];
    lv_disp_drv_t      disp_drv_;

    // Root containers
    lv_obj_t* scr_root_        = nullptr;
    lv_obj_t* cont_main_       = nullptr;
    lv_obj_t* cont_hud_        = nullptr;
    lv_obj_t* cont_settings_   = nullptr;
    lv_obj_t* cont_net_info_   = nullptr;

    // Hold-feedback hairline bar (y=0, h=2)
    lv_obj_t* obj_hold_bar_    = nullptr;

    // Main dashboard widgets
    lv_obj_t* obj_status_dot_  = nullptr;
    lv_obj_t* lbl_mode_        = nullptr;
    lv_obj_t* lbl_model_       = nullptr;
    lv_obj_t* dot_wifi_        = nullptr;
    lv_obj_t* dot_ble_         = nullptr;

    lv_obj_t* arc_fan_         = nullptr;
    lv_obj_t* lbl_pct_val_     = nullptr;
    lv_obj_t* lbl_pct_sym_     = nullptr;
    lv_obj_t* lbl_rpm_         = nullptr;

    lv_obj_t* lbl_cpu_title_   = nullptr;
    lv_obj_t* lbl_cpu_val_     = nullptr;
    lv_obj_t* lbl_in_title_    = nullptr;
    lv_obj_t* lbl_in_val_      = nullptr;

    lv_obj_t* seg_bars_[SEG_COUNT] = {nullptr};

    // HUD widgets
    lv_obj_t* lbl_hud_pct_     = nullptr;
    lv_obj_t* lbl_hud_lr_      = nullptr;
    lv_obj_t* hud_segs_[SEG_COUNT] = {nullptr};

    // Settings widgets (5 visible rows)
    static constexpr uint8_t VISIBLE_ROWS = 5;
    lv_obj_t* set_row_bg_[VISIBLE_ROWS]   = {nullptr};
    lv_obj_t* set_row_bar_[VISIBLE_ROWS]  = {nullptr};
    lv_obj_t* set_row_key_[VISIBLE_ROWS]  = {nullptr};
    lv_obj_t* set_row_val_[VISIBLE_ROWS]  = {nullptr};

    // Net / Fan info page widgets
    lv_obj_t* lbl_info_lines_[5] = {nullptr};

    static void flushCb(lv_disp_drv_t* drv, const lv_area_t* area, lv_color_t* color_p);
    void buildMainPage();
    void buildHudPage();
    void buildSettingsPage();
    void buildNetInfoPage();
    void applyPageVisibility();
    void refreshMain(const CoolerConfig& cfg, const CoolerTelemetry& tel);
    void refreshSettings(const CoolerConfig& cfg);
    void refreshNetInfo(const CoolerTelemetry& tel);
};
