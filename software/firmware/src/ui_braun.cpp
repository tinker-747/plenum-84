#include "ui_braun.h"
#include "config.h"
#include <stdio.h>
#include <math.h>

namespace {
// Braun / Dieter Rams Color Palette
inline lv_color_t colBg()       { return lv_color_hex(0x0A0A0A); }
inline lv_color_t colCard()     { return lv_color_hex(0x131416); }
inline lv_color_t colRowSel()   { return lv_color_hex(0x1D1F23); }
inline lv_color_t colWhite()    { return lv_color_hex(0xE8E6E1); }
inline lv_color_t colMuted()    { return lv_color_hex(0x96989C); }
inline lv_color_t colDim()      { return lv_color_hex(0x55575C); }
inline lv_color_t colTrack()    { return lv_color_hex(0x282A2E); }
inline lv_color_t colGrid()     { return lv_color_hex(0x333538); }
inline lv_color_t colOrange()   { return lv_color_hex(0xE85A1B); }
inline lv_color_t colGreen()    { return lv_color_hex(0x34C759); }
inline lv_color_t colRed()      { return lv_color_hex(0xFF3B30); }
inline lv_color_t colBlue()     { return lv_color_hex(0x3B82F6); }

lv_obj_t* makeCleanBox(lv_obj_t* parent, lv_coord_t x, lv_coord_t y,
                       lv_coord_t w, lv_coord_t h, lv_color_t bg, lv_coord_t radius = 0) {
    lv_obj_t* o = lv_obj_create(parent);
    lv_obj_remove_style_all(o);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_size(o, w, h);
    lv_obj_set_style_bg_color(o, bg, 0);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(o, radius, 0);
    lv_obj_clear_flag(o, LV_OBJ_FLAG_SCROLLABLE);
    return o;
}

const char* shortArgbName(ArgbPreset p) {
    switch (p) {
        case ArgbPreset::BRAUN_AMBER:   return "Amber";
        case ArgbPreset::THERMAL_SYNC:  return "Thermal";
        case ArgbPreset::SOFT_BREATH:   return "Breath";
        case ArgbPreset::DUAL_SPECTRUM: return "Spectrum";
        case ArgbPreset::OFF:           return "Off";
        default:                        return "Amber";
    }
}
} // namespace

void UiBraun::flushCb(lv_disp_drv_t* drv, const lv_area_t* area, lv_color_t* color_p) {
    auto* self = static_cast<UiBraun*>(drv->user_data);
    if (self && self->display_) {
        self->display_->pushPixels(
            static_cast<uint16_t>(area->x1),
            static_cast<uint16_t>(area->y1),
            static_cast<uint16_t>(area->x2),
            static_cast<uint16_t>(area->y2),
            reinterpret_cast<const uint16_t*>(color_p)
        );
    }
    lv_disp_flush_ready(drv);
}

void UiBraun::begin(St7735sHAL* display) {
    display_ = display;
    lv_init();

    lv_disp_draw_buf_init(&draw_buf_, buf1_, nullptr, TFT_WIDTH * 32);
    lv_disp_drv_init(&disp_drv_);
    disp_drv_.hor_res   = TFT_WIDTH;
    disp_drv_.ver_res   = TFT_HEIGHT;
    disp_drv_.flush_cb  = UiBraun::flushCb;
    disp_drv_.draw_buf  = &draw_buf_;
    disp_drv_.user_data = this;
    lv_disp_drv_register(&disp_drv_);

    scr_root_ = lv_scr_act();
    lv_obj_remove_style_all(scr_root_);
    lv_obj_set_style_bg_color(scr_root_, colBg(), 0);
    lv_obj_set_style_bg_opa(scr_root_, LV_OPA_COVER, 0);
    lv_obj_clear_flag(scr_root_, LV_OBJ_FLAG_SCROLLABLE);

    buildMainPage();
    buildHudPage();
    buildSettingsPage();
    buildNetInfoPage();

    // Subtle top hold-progress hairline (hidden when idle)
    obj_hold_bar_ = makeCleanBox(scr_root_, 0, 0, 0, 2, colOrange(), 0);
    lv_obj_add_flag(obj_hold_bar_, LV_OBJ_FLAG_HIDDEN);

    page_ = Page::MAIN;
    applyPageVisibility();
}

void UiBraun::buildMainPage() {
    cont_main_ = makeCleanBox(scr_root_, 0, 0, TFT_WIDTH, TFT_HEIGHT, colBg());

    // --- Top bar (Y = 0..23) ---
    obj_status_dot_ = makeCleanBox(cont_main_, 8, 8, 7, 7, colGreen(), 1);

    lbl_mode_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_mode_, 19, 4);
    lv_obj_set_style_text_font(lbl_mode_, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(lbl_mode_, colWhite(), 0);
    lv_label_set_text(lbl_mode_, "AUTO");

    lbl_model_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_model_, 86, 5);
    lv_obj_set_style_text_font(lbl_model_, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(lbl_model_, colMuted(), 0);
    lv_label_set_text(lbl_model_, "R9000P");

    // Micro connectivity indicators to the right of R9000P (Wi-Fi/MQTT + BLE)
    dot_wifi_ = makeCleanBox(cont_main_, 143, 9, 4, 4, colTrack(), 1);
    dot_ble_  = makeCleanBox(cont_main_, 149, 9, 4, 4, colTrack(), 1);

    // Top horizontal hairline
    makeCleanBox(cont_main_, 7, 23, 146, 1, colGrid());

    // --- Left 270-deg Braun Orange Arc Gauge (X = 4..80, Y = 26..103) ---
    arc_fan_ = lv_arc_create(cont_main_);
    lv_obj_set_size(arc_fan_, 68, 68);
    lv_obj_set_pos(arc_fan_, 8, 30);
    lv_arc_set_rotation(arc_fan_, 135);
    lv_arc_set_bg_angles(arc_fan_, 0, 270);
    lv_arc_set_range(arc_fan_, 0, 100);
    lv_arc_set_value(arc_fan_, 35);
    lv_obj_clear_flag(arc_fan_, LV_OBJ_FLAG_CLICKABLE);

    lv_obj_set_style_arc_color(arc_fan_, colTrack(), LV_PART_MAIN);
    lv_obj_set_style_arc_width(arc_fan_, 6, LV_PART_MAIN);
    lv_obj_set_style_arc_rounded(arc_fan_, false, LV_PART_MAIN);

    lv_obj_set_style_arc_color(arc_fan_, colOrange(), LV_PART_INDICATOR);
    lv_obj_set_style_arc_width(arc_fan_, 6, LV_PART_INDICATOR);
    lv_obj_set_style_arc_rounded(arc_fan_, false, LV_PART_INDICATOR);

    lv_obj_set_style_opa(arc_fan_, LV_OPA_TRANSP, LV_PART_KNOB);
    lv_obj_set_style_pad_all(arc_fan_, 0, LV_PART_MAIN);

    // Center big fan percentage + small orange '%'
    lbl_pct_val_ = lv_label_create(cont_main_);
    lv_obj_set_width(lbl_pct_val_, 44);
    lv_obj_set_pos(lbl_pct_val_, 15, 50);
    lv_obj_set_style_text_align(lbl_pct_val_, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_font(lbl_pct_val_, &lv_font_montserrat_22, 0);
    lv_obj_set_style_text_color(lbl_pct_val_, colWhite(), 0);
    lv_label_set_text(lbl_pct_val_, "35");

    lbl_pct_sym_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_pct_sym_, 60, 58);
    lv_obj_set_style_text_font(lbl_pct_sym_, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(lbl_pct_sym_, colOrange(), 0);
    lv_label_set_text(lbl_pct_sym_, "%");

    // Live RPM centered in the bottom gap of the 270-deg arc
    lbl_rpm_ = lv_label_create(cont_main_);
    lv_obj_set_width(lbl_rpm_, 68);
    lv_obj_set_pos(lbl_rpm_, 8, 88);
    lv_obj_set_style_text_align(lbl_rpm_, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_font(lbl_rpm_, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(lbl_rpm_, colMuted(), 0);
    lv_label_set_text(lbl_rpm_, "0");

    // --- Center vertical hairline ---
    makeCleanBox(cont_main_, 82, 29, 1, 72, colGrid());

    // --- Right Telemetry Column (X = 89..156) ---
    lbl_cpu_title_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_cpu_title_, 90, 29);
    lv_obj_set_style_text_font(lbl_cpu_title_, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(lbl_cpu_title_, colMuted(), 0);
    lv_label_set_text(lbl_cpu_title_, "CPU");

    lbl_cpu_val_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_cpu_val_, 90, 41);
    lv_obj_set_style_text_font(lbl_cpu_val_, &lv_font_montserrat_22, 0);
    lv_obj_set_style_text_color(lbl_cpu_val_, colDim(), 0);
    lv_label_set_text(lbl_cpu_val_, "--°C");

    lbl_in_title_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_in_title_, 90, 69);
    lv_obj_set_style_text_font(lbl_in_title_, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(lbl_in_title_, colMuted(), 0);
    lv_label_set_text(lbl_in_title_, "IN");

    lbl_in_val_ = lv_label_create(cont_main_);
    lv_obj_set_pos(lbl_in_val_, 90, 81);
    lv_obj_set_style_text_font(lbl_in_val_, &lv_font_montserrat_20, 0);
    lv_obj_set_style_text_color(lbl_in_val_, colDim(), 0);
    lv_label_set_text(lbl_in_val_, "--°C");

    // --- Bottom 16-segment Braun Energy Bar (Y = 106..124) ---
    makeCleanBox(cont_main_, 7, 106, 146, 1, colGrid());
    for (uint8_t i = 0; i < SEG_COUNT; ++i) {
        seg_bars_[i] = makeCleanBox(cont_main_, static_cast<lv_coord_t>(9 + i * 9), 113, 7, 8, colTrack(), 1);
    }
}

void UiBraun::buildHudPage() {
    cont_hud_ = makeCleanBox(scr_root_, 0, 0, TFT_WIDTH, TFT_HEIGHT, colBg());

    makeCleanBox(cont_hud_, 8, 8, 7, 7, colOrange(), 1);
    lv_obj_t* title = lv_label_create(cont_hud_);
    lv_obj_set_pos(title, 19, 4);
    lv_obj_set_style_text_font(title, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(title, colOrange(), 0);
    lv_label_set_text(title, "MANUAL");

    lv_obj_t* sub = lv_label_create(cont_hud_);
    lv_obj_set_pos(sub, 106, 6);
    lv_obj_set_style_text_font(sub, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(sub, colMuted(), 0);
    lv_label_set_text(sub, "PWM SET");

    makeCleanBox(cont_hud_, 7, 23, 146, 1, colGrid());

    lbl_hud_pct_ = lv_label_create(cont_hud_);
    lv_obj_set_width(lbl_hud_pct_, TFT_WIDTH);
    lv_obj_set_pos(lbl_hud_pct_, 0, 38);
    lv_obj_set_style_text_align(lbl_hud_pct_, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_font(lbl_hud_pct_, &lv_font_montserrat_32, 0);
    lv_obj_set_style_text_color(lbl_hud_pct_, colWhite(), 0);
    lv_label_set_text(lbl_hud_pct_, "50%");

    lbl_hud_lr_ = lv_label_create(cont_hud_);
    lv_obj_set_width(lbl_hud_lr_, TFT_WIDTH);
    lv_obj_set_pos(lbl_hud_lr_, 0, 82);
    lv_obj_set_style_text_align(lbl_hud_lr_, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_font(lbl_hud_lr_, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(lbl_hud_lr_, colMuted(), 0);
    lv_label_set_text(lbl_hud_lr_, "L: 50%   R: 53%");

    makeCleanBox(cont_hud_, 7, 106, 146, 1, colGrid());
    for (uint8_t i = 0; i < SEG_COUNT; ++i) {
        hud_segs_[i] = makeCleanBox(cont_hud_, static_cast<lv_coord_t>(9 + i * 9), 113, 7, 8, colTrack(), 1);
    }
}

void UiBraun::buildSettingsPage() {
    cont_settings_ = makeCleanBox(scr_root_, 0, 0, TFT_WIDTH, TFT_HEIGHT, colBg());

    makeCleanBox(cont_settings_, 8, 7, 6, 6, colOrange(), 1);
    lv_obj_t* hdr = lv_label_create(cont_settings_);
    lv_obj_set_pos(hdr, 18, 4);
    lv_obj_set_style_text_font(hdr, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(hdr, colWhite(), 0);
    lv_label_set_text(hdr, "SETTINGS");

    lv_obj_t* hint = lv_label_create(cont_settings_);
    lv_obj_set_pos(hint, 104, 5);
    lv_obj_set_style_text_font(hint, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(hint, colMuted(), 0);
    lv_label_set_text(hint, "HOLD:BACK");

    makeCleanBox(cont_settings_, 6, 20, 148, 1, colGrid());

    for (uint8_t r = 0; r < VISIBLE_ROWS; ++r) {
        const lv_coord_t ry = static_cast<lv_coord_t>(24 + r * 20);
        set_row_bg_[r]  = makeCleanBox(cont_settings_, 6, ry, 148, 19, colBg(), 2);
        set_row_bar_[r] = makeCleanBox(cont_settings_, 6, ry + 2, 3, 15, colBg(), 1);

        set_row_key_[r] = lv_label_create(cont_settings_);
        lv_obj_set_pos(set_row_key_[r], 13, ry + 3);
        lv_obj_set_style_text_font(set_row_key_[r], &lv_font_montserrat_12, 0);
        lv_obj_set_style_text_color(set_row_key_[r], colMuted(), 0);
        lv_label_set_text(set_row_key_[r], "");

        set_row_val_[r] = lv_label_create(cont_settings_);
        lv_obj_set_width(set_row_val_[r], 74);
        lv_obj_set_pos(set_row_val_[r], 78, ry + 3);
        lv_obj_set_style_text_align(set_row_val_[r], LV_TEXT_ALIGN_RIGHT, 0);
        lv_obj_set_style_text_font(set_row_val_[r], &lv_font_montserrat_12, 0);
        lv_obj_set_style_text_color(set_row_val_[r], colWhite(), 0);
        lv_label_set_text(set_row_val_[r], "");
    }
}

void UiBraun::buildNetInfoPage() {
    cont_net_info_ = makeCleanBox(scr_root_, 0, 0, TFT_WIDTH, TFT_HEIGHT, colBg());

    makeCleanBox(cont_net_info_, 8, 7, 6, 6, colGreen(), 1);
    lv_obj_t* hdr = lv_label_create(cont_net_info_);
    lv_obj_set_pos(hdr, 18, 4);
    lv_obj_set_style_text_font(hdr, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(hdr, colWhite(), 0);
    lv_label_set_text(hdr, "NET & FANS");

    makeCleanBox(cont_net_info_, 6, 20, 148, 1, colGrid());

    for (uint8_t i = 0; i < 5; ++i) {
        lbl_info_lines_[i] = lv_label_create(cont_net_info_);
        lv_obj_set_pos(lbl_info_lines_[i], 8, static_cast<lv_coord_t>(26 + i * 19));
        lv_obj_set_style_text_font(lbl_info_lines_[i], &lv_font_montserrat_12, 0);
        lv_obj_set_style_text_color(lbl_info_lines_[i], (i == 4) ? colOrange() : colWhite(), 0);
        lv_label_set_text(lbl_info_lines_[i], "");
    }
}

void UiBraun::applyPageVisibility() {
    auto showIf = [](lv_obj_t* o, bool show) {
        if (!o) return;
        if (show) lv_obj_clear_flag(o, LV_OBJ_FLAG_HIDDEN);
        else      lv_obj_add_flag(o, LV_OBJ_FLAG_HIDDEN);
    };
    showIf(cont_main_,     page_ == Page::MAIN);
    showIf(cont_hud_,      page_ == Page::HUD);
    showIf(cont_settings_, page_ == Page::SETTINGS);
    showIf(cont_net_info_, page_ == Page::NET_INFO);
}

void UiBraun::showManualHud(uint8_t target_pct, uint8_t anti_beat_pct, uint32_t now_ms) {
    hud_pct_       = target_pct;
    hud_beat_      = anti_beat_pct;
    hud_expire_ms_ = now_ms + UI_HUD_TIMEOUT_MS;
    page_          = Page::HUD;
    applyPageVisibility();

    char buf[24];
    snprintf(buf, sizeof(buf), "%u%%", static_cast<unsigned>(hud_pct_));
    lv_label_set_text(lbl_hud_pct_, buf);

    uint8_t r_pct = hud_pct_;
    if (hud_pct_ > 0 && hud_pct_ < 100) {
        uint16_t sum = static_cast<uint16_t>(hud_pct_) + hud_beat_;
        r_pct = (sum > 100) ? 100 : static_cast<uint8_t>(sum);
    }
    snprintf(buf, sizeof(buf), "L:%u%%   R:%u%%", static_cast<unsigned>(hud_pct_), static_cast<unsigned>(r_pct));
    lv_label_set_text(lbl_hud_lr_, buf);

    const uint8_t lit = static_cast<uint8_t>((static_cast<uint16_t>(hud_pct_) * SEG_COUNT + 50) / 100);
    for (uint8_t i = 0; i < SEG_COUNT; ++i) {
        lv_obj_set_style_bg_color(hud_segs_[i], (i < lit) ? colOrange() : colTrack(), 0);
    }
}

void UiBraun::enterSettings() {
    set_cursor_  = 0;
    set_editing_ = false;
    page_        = Page::SETTINGS;
    applyPageVisibility();
}

void UiBraun::exitSettings() {
    set_editing_ = false;
    page_        = Page::MAIN;
    applyPageVisibility();
}

bool UiBraun::handleSettingsRotate(int detents, CoolerConfig& cfg) {
    if (detents == 0) return false;
    if (page_ == Page::NET_INFO) {
        return false;
    }

    if (!set_editing_) {
        int next = static_cast<int>(set_cursor_) + detents;
        const int count = static_cast<int>(SettingItem::COUNT);
        while (next < 0) next += count;
        set_cursor_ = static_cast<uint8_t>(next % count);
        return false;
    }

    // Editing active setting value
    switch (static_cast<SettingItem>(set_cursor_)) {
        case SettingItem::RGB_MODE: {
            int p = static_cast<int>(cfg.argb_preset) + detents;
            const int cnt = static_cast<int>(ArgbPreset::COUNT);
            while (p < 0) p += cnt;
            cfg.argb_preset  = static_cast<ArgbPreset>(p % cnt);
            cfg.argb_enabled = (cfg.argb_preset != ArgbPreset::OFF);
            if (cfg.argb_enabled) {
                cfg.argb_last_on_preset = cfg.argb_preset;
            }
            return true;
        }
        case SettingItem::RGB_BRIGHT: {
            int v = static_cast<int>(cfg.argb_brightness) + detents * 10;
            if (v < 0) v = 0;
            if (v > 100) v = 100;
            cfg.argb_brightness = static_cast<uint8_t>(v);
            return true;
        }
        case SettingItem::TFT_BRIGHT: {
            int v = static_cast<int>(cfg.tft_brightness) + detents * 10;
            if (v < 10) v = 10;
            if (v > 100) v = 100;
            cfg.tft_brightness = static_cast<uint8_t>(v);
            return true;
        }
        case SettingItem::ANTI_BEAT: {
            int v = static_cast<int>(cfg.anti_beat_pct) + detents;
            if (v < 0) v = 0;
            if (v > MAX_ANTI_BEAT_PCT) v = MAX_ANTI_BEAT_PCT;
            cfg.anti_beat_pct = static_cast<uint8_t>(v);
            return true;
        }
        default:
            return false;
    }
}

bool UiBraun::handleSettingsPress(CoolerConfig& cfg) {
    (void)cfg;
    if (page_ == Page::NET_INFO) {
        page_ = Page::SETTINGS;
        applyPageVisibility();
        return false;
    }

    switch (static_cast<SettingItem>(set_cursor_)) {
        case SettingItem::NET_INFO:
            page_ = Page::NET_INFO;
            applyPageVisibility();
            return false;
        case SettingItem::EXIT:
            exitSettings();
            return false;
        default:
            set_editing_ = !set_editing_;
            return false;
    }
}

void UiBraun::refreshMain(const CoolerConfig& cfg, const CoolerTelemetry& tel) {
    const bool stall   = tel.ctrl.fan1_stall_alarm || tel.ctrl.fan2_stall_alarm;
    const bool hot_cpu = tel.ctrl.cpu_temp_valid && (tel.ctrl.cpu_temp_raw_c >= 85.0f);

    // 1. Top status dot & mode text
    lv_color_t dot_col = colGreen();
    if (stall || hot_cpu) {
        dot_col = colRed();
    } else if (cfg.mode == CoolerMode::TURBO || cfg.mode == CoolerMode::MANUAL) {
        dot_col = colOrange();
    } else if (cfg.mode == CoolerMode::SILENT) {
        dot_col = colMuted();
    } else if (cfg.mode == CoolerMode::PERF) {
        dot_col = colWhite();
    }
    lv_obj_set_style_bg_color(obj_status_dot_, dot_col, 0);
    lv_label_set_text(lbl_mode_, coolerModeToShortString(cfg.mode));

    // Connectivity micro-dots
    if (tel.mqtt_connected) {
        lv_obj_set_style_bg_color(dot_wifi_, colGreen(), 0);
    } else if (tel.wifi_connected) {
        lv_obj_set_style_bg_color(dot_wifi_, colWhite(), 0);
    } else if (tel.ap_mode) {
        lv_obj_set_style_bg_color(dot_wifi_, colOrange(), 0);
    } else {
        lv_obj_set_style_bg_color(dot_wifi_, colTrack(), 0);
    }
    lv_obj_set_style_bg_color(dot_ble_, tel.ble_connected ? colBlue() : colTrack(), 0);

    // 2. Left 270-deg arc gauge & percentage
    const int pct = static_cast<int>(lroundf(tel.ctrl.smoothed_base_pct));
    lv_arc_set_value(arc_fan_, pct);
    lv_obj_set_style_arc_color(arc_fan_, stall ? colRed() : colOrange(), LV_PART_INDICATOR);

    char buf[24];
    snprintf(buf, sizeof(buf), "%d", pct);
    lv_label_set_text(lbl_pct_val_, buf);

    // 3. RPM or STALL warning
    if (stall) {
        lv_obj_set_style_text_color(lbl_rpm_, colRed(), 0);
        if (tel.ctrl.fan1_stall_alarm && tel.ctrl.fan2_stall_alarm) {
            lv_label_set_text(lbl_rpm_, "STALL 1&2");
        } else {
            lv_label_set_text(lbl_rpm_, tel.ctrl.fan1_stall_alarm ? "STALL L" : "STALL R");
        }
    } else {
        lv_obj_set_style_text_color(lbl_rpm_, colMuted(), 0);
        uint32_t avg_rpm = 0;
        if (tel.fan1_rpm > 0 && tel.fan2_rpm > 0) {
            avg_rpm = (static_cast<uint32_t>(tel.fan1_rpm) + tel.fan2_rpm + 1) / 2;
        } else {
            avg_rpm = (tel.fan1_rpm > tel.fan2_rpm) ? tel.fan1_rpm : tel.fan2_rpm;
        }
        snprintf(buf, sizeof(buf), "%lu", static_cast<unsigned long>(avg_rpm));
        lv_label_set_text(lbl_rpm_, buf);
    }

    // 4. Right column: CPU temp
    if (tel.ctrl.cpu_temp_valid) {
        const int c_int = static_cast<int>(lroundf(tel.ctrl.cpu_temp_raw_c));
        snprintf(buf, sizeof(buf), "%d°C", c_int);
        lv_obj_set_style_text_color(lbl_cpu_val_, hot_cpu ? colRed() : colOrange(), 0);
    } else {
        snprintf(buf, sizeof(buf), "--°C");
        lv_obj_set_style_text_color(lbl_cpu_val_, colDim(), 0);
    }
    lv_label_set_text(lbl_cpu_val_, buf);

    // 5. Right column: Intake SHT40 (graceful fallback)
    if (tel.sht40_present) {
        lv_label_set_text(lbl_in_title_, "IN");
        snprintf(buf, sizeof(buf), "%d°C", static_cast<int>(lroundf(tel.intake_temp_c)));
        lv_obj_set_style_text_font(lbl_in_val_, &lv_font_montserrat_20, 0);
        lv_obj_set_style_text_color(lbl_in_val_, colWhite(), 0);
        lv_label_set_text(lbl_in_val_, buf);
    } else if (UI_FALLBACK_SHOW_LR_RPM) {
        lv_label_set_text(lbl_in_title_, "L / R");
        snprintf(buf, sizeof(buf), "%u/%u", static_cast<unsigned>(tel.fan1_rpm), static_cast<unsigned>(tel.fan2_rpm));
        lv_obj_set_style_text_font(lbl_in_val_, &lv_font_montserrat_12, 0);
        lv_obj_set_style_text_color(lbl_in_val_, colMuted(), 0);
        lv_label_set_text(lbl_in_val_, buf);
    } else {
        lv_label_set_text(lbl_in_title_, "IN");
        lv_obj_set_style_text_font(lbl_in_val_, &lv_font_montserrat_20, 0);
        lv_obj_set_style_text_color(lbl_in_val_, colDim(), 0);
        lv_label_set_text(lbl_in_val_, "--°C");
    }

    // 6. Bottom 16-segment horizontal bar
    const uint8_t lit = static_cast<uint8_t>((static_cast<uint16_t>(pct) * SEG_COUNT + 50) / 100);
    const lv_color_t active_col = stall ? colRed() : colOrange();
    for (uint8_t i = 0; i < SEG_COUNT; ++i) {
        lv_obj_set_style_bg_color(seg_bars_[i], (i < lit) ? active_col : colTrack(), 0);
    }
}

void UiBraun::refreshSettings(const CoolerConfig& cfg) {
    // Scroll window of 5 rows over 6 total items
    const uint8_t top = (set_cursor_ >= VISIBLE_ROWS)
                            ? static_cast<uint8_t>(set_cursor_ - VISIBLE_ROWS + 1)
                            : 0;

    static const char* KEYS[static_cast<uint8_t>(SettingItem::COUNT)] = {
        "RGB Mode", "RGB Brt", "TFT Brt", "AntiBeat", "Net/Fans", "Exit"
    };

    char val[24];
    for (uint8_t r = 0; r < VISIBLE_ROWS; ++r) {
        const uint8_t idx = top + r;
        const bool sel    = (idx == set_cursor_);
        const bool edit   = (sel && set_editing_);

        lv_obj_set_style_bg_color(set_row_bg_[r], sel ? colRowSel() : colBg(), 0);
        lv_obj_set_style_bg_color(set_row_bar_[r], sel ? colOrange() : colBg(), 0);
        lv_obj_set_style_text_color(set_row_key_[r], sel ? colWhite() : colMuted(), 0);
        lv_label_set_text(set_row_key_[r], KEYS[idx]);

        switch (static_cast<SettingItem>(idx)) {
            case SettingItem::RGB_MODE:
                snprintf(val, sizeof(val), edit ? "<%s>" : "%s",
                         cfg.argb_enabled ? shortArgbName(cfg.argb_preset) : "Off");
                break;
            case SettingItem::RGB_BRIGHT:
                snprintf(val, sizeof(val), edit ? "<%u%%>" : "%u%%", static_cast<unsigned>(cfg.argb_brightness));
                break;
            case SettingItem::TFT_BRIGHT:
                snprintf(val, sizeof(val), edit ? "<%u%%>" : "%u%%", static_cast<unsigned>(cfg.tft_brightness));
                break;
            case SettingItem::ANTI_BEAT:
                snprintf(val, sizeof(val), edit ? "<+%u%%>" : "+%u%%", static_cast<unsigned>(cfg.anti_beat_pct));
                break;
            case SettingItem::NET_INFO:
                snprintf(val, sizeof(val), "View >");
                break;
            case SettingItem::EXIT:
                snprintf(val, sizeof(val), "Back");
                break;
            default:
                val[0] = '\0';
                break;
        }
        lv_obj_set_style_text_color(set_row_val_[r], edit ? colOrange() : (sel ? colWhite() : colMuted()), 0);
        lv_label_set_text(set_row_val_[r], val);
    }
}

void UiBraun::refreshNetInfo(const CoolerTelemetry& tel) {
    char buf[40];

    if (tel.wifi_connected) {
        snprintf(buf, sizeof(buf), "IP: %s", tel.ip_addr);
    } else if (tel.ap_mode) {
        snprintf(buf, sizeof(buf), "AP: 192.168.4.1");
    } else {
        snprintf(buf, sizeof(buf), "WiFi: Offline");
    }
    lv_label_set_text(lbl_info_lines_[0], buf);

    snprintf(buf, sizeof(buf), "HA:%s  BLE:%s",
             tel.mqtt_connected ? "OK" : "--",
             tel.ble_connected  ? "ON" : "ADV");
    lv_label_set_text(lbl_info_lines_[1], buf);

    snprintf(buf, sizeof(buf), "L:%4u  R:%4u",
             static_cast<unsigned>(tel.fan1_rpm),
             static_cast<unsigned>(tel.fan2_rpm));
    lv_label_set_text(lbl_info_lines_[2], buf);

    if (tel.sht40_present) {
        snprintf(buf, sizeof(buf), "SHT40: %.1fC %.0f%%", tel.intake_temp_c, tel.intake_rh_pct);
    } else {
        snprintf(buf, sizeof(buf), "SHT40: Not Installed");
    }
    lv_label_set_text(lbl_info_lines_[3], buf);

    lv_label_set_text(lbl_info_lines_[4], "Press knob -> Back");
}

void UiBraun::update(const CoolerConfig& cfg, const CoolerTelemetry& tel,
                     uint32_t now_ms, uint32_t btn_hold_ms) {
    // Auto-dismiss 1.5s manual percentage HUD
    if (page_ == Page::HUD && static_cast<int32_t>(now_ms - hud_expire_ms_) >= 0) {
        page_ = Page::MAIN;
        applyPageVisibility();
    }

    // Hold-progress hairline visual feedback (Menu @ 1.5s, Standby @ 5.0s)
    if (btn_hold_ms >= 350 && !cfg.standby) {
        lv_obj_clear_flag(obj_hold_bar_, LV_OBJ_FLAG_HIDDEN);
        if (btn_hold_ms < BTN_LONG_PRESS_MS) {
            const uint32_t w = ((btn_hold_ms - 350) * TFT_WIDTH) / (BTN_LONG_PRESS_MS - 350);
            lv_obj_set_width(obj_hold_bar_, static_cast<lv_coord_t>(w > TFT_WIDTH ? TFT_WIDTH : w));
            lv_obj_set_style_bg_color(obj_hold_bar_, colOrange(), 0);
        } else {
            const uint32_t w = ((btn_hold_ms - BTN_LONG_PRESS_MS) * TFT_WIDTH) /
                               (BTN_SUPER_LONG_PRESS_MS - BTN_LONG_PRESS_MS);
            lv_obj_set_width(obj_hold_bar_, static_cast<lv_coord_t>(w > TFT_WIDTH ? TFT_WIDTH : w));
            lv_obj_set_style_bg_color(obj_hold_bar_, colRed(), 0);
        }
    } else {
        lv_obj_add_flag(obj_hold_bar_, LV_OBJ_FLAG_HIDDEN);
    }

    switch (page_) {
        case Page::MAIN:
            refreshMain(cfg, tel);
            break;
        case Page::HUD:
            break;
        case Page::SETTINGS:
            refreshSettings(cfg);
            break;
        case Page::NET_INFO:
            refreshNetInfo(tel);
            break;
    }
}
