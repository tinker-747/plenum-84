#include "net_service.h"
#include "config.h"
#include <Arduino.h>
#include <ArduinoJson.h>
#include <ESPmDNS.h>
#include <ArduinoOTA.h>
#include <math.h>
#include <string.h>

namespace {

static const char INDEX_HTML[] PROGMEM = R"HTML(<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Legion R9000P Cooler V2.8</title>
<style>
:root{--bg:#0a0a0a;--card:#141517;--line:#2c2e32;--txt:#e8e6e1;--mut:#8f9298;--org:#e85a1b;--grn:#34c759;--red:#ff3b30}
*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,monospace}
body{margin:0;background:var(--bg);color:var(--txt);padding:16px;max-width:680px;margin:auto}
h1{font-size:16px;letter-spacing:1px;margin:0 0 12px;display:flex;align-items:center;gap:8px}
.dot{width:8px;height:8px;background:var(--grn);display:inline-block;border-radius:1px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:4px;padding:12px}
.lbl{font-size:11px;color:var(--mut);text-transform:uppercase;letter-spacing:.8px}
.val{font-size:26px;font-weight:600;margin-top:4px}
.org{color:var(--org)}.red{color:var(--red)}
.modes{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
button{background:#1d1f23;color:var(--txt);border:1px solid var(--line);padding:8px 12px;border-radius:3px;cursor:pointer;font-size:12px}
button.act{background:var(--org);border-color:var(--org);color:#0a0a0a;font-weight:700}
label{display:block;font-size:12px;color:var(--mut);margin:10px 0 4px}
input[type=range]{width:100%;accent-color:var(--org)}
input[type=text],input[type=password],input[type=number],select{width:100%;background:#0e0f11;color:var(--txt);border:1px solid var(--line);padding:7px;border-radius:3px;font-size:12px}
.row{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.msg{font-size:12px;color:var(--grn);margin-top:8px;min-height:16px}
a{color:var(--org);text-decoration:none;font-size:12px}
</style>
</head>
<body>
<h1><span class="dot" id="sdot"></span>R9000P PRESSURE COOLER <span style="color:var(--mut);font-size:12px;margin-left:auto" id="fw">V2.8</span></h1>
<div class="grid">
  <div class="card"><div class="lbl">FAN PWM</div><div class="val" id="pwm">--%</div><div class="lbl" id="pwm_lr">L:-- R:--</div></div>
  <div class="card"><div class="lbl">RPM (L / R)</div><div class="val" id="rpm">0</div><div class="lbl" id="rpm_lr">0 / 0</div></div>
  <div class="card"><div class="lbl">R9000P CPU</div><div class="val org" id="cpu">--°C</div><div class="lbl" id="cpu_s">WATCHDOG</div></div>
  <div class="card"><div class="lbl">INTAKE SHT40</div><div class="val" id="sht">--°C</div><div class="lbl" id="rh">--% RH</div></div>
</div>

<div class="card" style="margin-bottom:14px">
  <div class="lbl">MODE</div>
  <div class="modes" id="modes">
    <button onclick="setMode('AUTO')">AUTO</button>
    <button onclick="setMode('SILENT')">SILENT</button>
    <button onclick="setMode('PERF')">PERF</button>
    <button onclick="setMode('TURBO')">TURBO</button>
    <button onclick="setMode('MANUAL')">MANUAL</button>
    <button onclick="toggleStandby()" id="btn_sb">STANDBY</button>
  </div>
  <label>Manual Speed: <b id="v_man">45%</b></label>
  <input type="range" min="0" max="100" step="1" id="r_man" onchange="ctrl({mode:'MANUAL',manual_pct:+this.value})">
  <label>Anti-Beat Offset (FAN2 +Δ%): <b id="v_beat">+3%</b></label>
  <input type="range" min="0" max="8" step="1" id="r_beat" onchange="ctrl({anti_beat:+this.value})">
  <div class="row">
    <div>
      <label>ARGB Preset</label>
      <select id="s_argb" onchange="ctrl({argb_preset:+this.value,argb_enabled:(+this.value!==4)})">
        <option value="0">Braun Amber</option>
        <option value="1">Thermal Sync</option>
        <option value="2">Soft Breath</option>
        <option value="3">Dual Spectrum</option>
        <option value="4">Off</option>
      </select>
    </div>
    <div>
      <label>ARGB Brightness (75% HW Cap): <b id="v_ab">80%</b></label>
      <input type="range" min="0" max="100" step="5" id="r_ab" onchange="ctrl({argb_brightness:+this.value})">
    </div>
  </div>
  <label>TFT Backlight: <b id="v_tb">85%</b></label>
  <input type="range" min="10" max="100" step="5" id="r_tb" onchange="ctrl({tft_brightness:+this.value})">
</div>

<div class="card" style="margin-bottom:14px">
  <div class="lbl">WI-FI &amp; HOME ASSISTANT MQTT SETUP</div>
  <div class="row">
    <div><label>Wi-Fi SSID</label><input type="text" id="w_ssid"></div>
    <div><label>Wi-Fi Password</label><input type="password" id="w_pass" placeholder="Leave blank to keep"></div>
  </div>
  <div class="row">
    <div><label>MQTT Broker Host</label><input type="text" id="m_host" placeholder="192.168.1.10"></div>
    <div><label>MQTT Port</label><input type="number" id="m_port" value="1883"></div>
  </div>
  <div class="row">
    <div><label>MQTT Username</label><input type="text" id="m_user"></div>
    <div><label>MQTT Password</label><input type="password" id="m_pass" placeholder="Leave blank to keep"></div>
  </div>
  <div style="margin-top:10px;display:flex;gap:8px;align-items:center">
    <button class="act" onclick="saveNet()">Save &amp; Apply</button>
    <a href="/update" style="margin-left:auto">OTA Firmware Update →</a>
  </div>
  <div class="msg" id="msg"></div>
</div>

<script>
let lastSb=false;
async function ctrl(obj){
  await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)});
  poll();
}
function setMode(m){ctrl({mode:m,standby:false});}
function toggleStandby(){ctrl({standby:!lastSb});}
async function saveNet(){
  const body={
    wifi_ssid:document.getElementById('w_ssid').value,
    mqtt_host:document.getElementById('m_host').value,
    mqtt_port:+document.getElementById('m_port').value||1883,
    mqtt_user:document.getElementById('m_user').value
  };
  const wp=document.getElementById('w_pass').value; if(wp) body.wifi_pass=wp;
  const mp=document.getElementById('m_pass').value; if(mp) body.mqtt_pass=mp;
  const r=await fetch('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  document.getElementById('msg').textContent=r.ok?'Saved! Reconnecting Wi-Fi/MQTT...':'Save failed';
}
let loadedNet=false;
async function poll(){
  try{
    const d=await (await fetch('/api/status')).json();
    lastSb=!!d.standby;
    document.getElementById('fw').textContent='HW '+(d.hw||'V2.8')+' · FW '+d.fw+' · '+(d.mqtt?'HA OK':d.wifi?'WiFi':'AP');
    document.getElementById('sdot').style.background=(d.stall1||d.stall2)?'var(--red)':'var(--grn)';
    document.getElementById('pwm').textContent=d.pwm+'%';
    document.getElementById('pwm_lr').textContent='L:'+d.pwm1+'%  R:'+d.pwm2+'%';
    document.getElementById('rpm').textContent=Math.round((d.rpm1+d.rpm2)/2);
    document.getElementById('rpm_lr').textContent=(d.stall1?'STALL':d.rpm1)+' / '+(d.stall2?'STALL':d.rpm2);
    const ce=document.getElementById('cpu');
    ce.textContent=d.cpu_temp!==null?(d.cpu_temp.toFixed(1)+'°C'):'--°C';
    ce.className='val '+(d.cpu_temp>=85?'red':'org');
    document.getElementById('cpu_s').textContent=d.cpu_temp!==null?'LIVE':'FALLBACK 35%';
    document.getElementById('sht').textContent=d.sht40?(d.in_temp.toFixed(1)+'°C'):'--°C';
    document.getElementById('rh').textContent=d.sht40?(d.in_rh.toFixed(0)+'% RH'):'NOT INSTALLED';
    document.querySelectorAll('#modes button').forEach(b=>{
      if(b.id==='btn_sb') b.className=d.standby?'act':'';
      else b.className=(!d.standby && b.textContent===d.mode)?'act':'';
    });
    if(document.activeElement.tagName!=='INPUT' && document.activeElement.tagName!=='SELECT'){
      document.getElementById('r_man').value=d.manual_pct;
      document.getElementById('v_man').textContent=d.manual_pct+'%';
      document.getElementById('r_beat').value=d.anti_beat;
      document.getElementById('v_beat').textContent='+'+d.anti_beat+'%';
      document.getElementById('s_argb').value=d.argb_en?d.argb_preset:4;
      document.getElementById('r_ab').value=d.argb_brt;
      document.getElementById('v_ab').textContent=d.argb_brt+'%';
      document.getElementById('r_tb').value=d.tft_brt;
      document.getElementById('v_tb').textContent=d.tft_brt+'%';
    }
    if(!loadedNet && d.net){
      loadedNet=true;
      document.getElementById('w_ssid').value=d.net.wifi_ssid||'';
      document.getElementById('m_host').value=d.net.mqtt_host||'';
      document.getElementById('m_port').value=d.net.mqtt_port||1883;
      document.getElementById('m_user').value=d.net.mqtt_user||'';
    }
  }catch(e){}
}
poll(); setInterval(poll,1500);
</script>
</body>
</html>)HTML";

} // namespace

void NetService::begin(const CoolerConfig* cfg, const CoolerTelemetry* tel,
                       const NetworkConfig* net, NetCallbacks cbs) {
    cfg_ = cfg;
    tel_ = tel;
    net_ = net;
    cbs_ = std::move(cbs);

    const uint64_t mac = ESP.getEfuseMac();
    snprintf(device_id_, sizeof(device_id_), "legion_%06llx",
             static_cast<unsigned long long>(mac & 0xFFFFFFULL));

    mqtt_.setBufferSize(1536); // Critical for full HA MQTT Auto-Discovery JSON payloads
    mqtt_.setCallback([this](char* topic, uint8_t* payload, unsigned int length) {
        this->onMqttMessage(topic, payload, length);
    });

    setupHttpRoutes();
    ota_updater_.setup(&http_, "/update");
    http_.begin();

    startWifi(millis());
}

void NetService::startAp() {
    if (ap_active_) return;
    WiFi.mode(net_ && net_->wifi_ssid[0] ? WIFI_AP_STA : WIFI_AP);
    if (strlen(AP_SETUP_PASS) >= 8) {
        WiFi.softAP(AP_SETUP_SSID, AP_SETUP_PASS);
    } else {
        WiFi.softAP(AP_SETUP_SSID);
    }
    dns_.start(53, "*", WiFi.softAPIP());
    ap_active_ = true;
}

void NetService::stopAp() {
    if (!ap_active_) return;
    dns_.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_STA);
    ap_active_ = false;
}

void NetService::startWifi(uint32_t now_ms) {
    wifi_start_ms_      = now_ms;
    last_wifi_retry_ms_ = now_ms;
    wifi_connected_     = false;
    mqtt_connected_     = false;
    discovery_published_ = false;

    WiFi.setHostname(DEVICE_HOSTNAME);
    if (net_ && net_->wifi_ssid[0] != '\0') {
        WiFi.mode(WIFI_STA);
        WiFi.begin(net_->wifi_ssid, net_->wifi_pass);
    } else {
        startAp();
    }
}

void NetService::applyNetworkConfig(uint32_t now_ms) {
    if (mqtt_.connected()) {
        mqtt_.disconnect();
    }
    mqtt_connected_      = false;
    discovery_published_ = false;
    stopAp();
    WiFi.disconnect(false, false);
    startWifi(now_ms);
}

void NetService::notifyStateChanged() {
    state_dirty_ = true;
}

void NetService::copyIpString(char* dst, size_t len) const {
    if (!dst || len == 0) return;
    String ip = wifi_connected_ ? WiFi.localIP().toString()
                                : (ap_active_ ? WiFi.softAPIP().toString() : String("0.0.0.0"));
    strncpy(dst, ip.c_str(), len - 1);
    dst[len - 1] = '\0';
}

void NetService::sendCorsHeaders() {
    http_.sendHeader("Access-Control-Allow-Origin", "*");
    http_.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    http_.sendHeader("Access-Control-Allow-Headers", "Content-Type");
}

std::string NetService::buildStatusJson() const {
    JsonDocument doc;
    if (cfg_ && tel_) {
        doc["mode"]        = coolerModeToString(cfg_->mode);
        doc["standby"]     = cfg_->standby;
        doc["pwm"]         = static_cast<int>(lroundf(tel_->ctrl.smoothed_base_pct));
        doc["pwm1"]        = static_cast<int>(lroundf(tel_->ctrl.fan1_pwm_pct));
        doc["pwm2"]        = static_cast<int>(lroundf(tel_->ctrl.fan2_pwm_pct));
        doc["manual_pct"]  = cfg_->manual_pct;
        doc["anti_beat"]   = cfg_->anti_beat_pct;
        doc["rpm1"]        = tel_->fan1_rpm;
        doc["rpm2"]        = tel_->fan2_rpm;
        doc["stall1"]      = tel_->ctrl.fan1_stall_alarm;
        doc["stall2"]      = tel_->ctrl.fan2_stall_alarm;
        if (tel_->ctrl.cpu_temp_valid) {
            doc["cpu_temp"] = roundf(tel_->ctrl.cpu_temp_raw_c * 10.0f) / 10.0f;
        } else {
            doc["cpu_temp"] = nullptr;
        }
        doc["sht40"] = tel_->sht40_present;
        if (tel_->sht40_present) {
            doc["in_temp"] = roundf(tel_->intake_temp_c * 10.0f) / 10.0f;
            doc["in_rh"]   = roundf(tel_->intake_rh_pct * 10.0f) / 10.0f;
        } else {
            doc["in_temp"] = nullptr;
            doc["in_rh"]   = nullptr;
        }
        doc["argb_en"]     = cfg_->argb_enabled;
        doc["argb_preset"] = static_cast<uint8_t>(cfg_->argb_preset);
        doc["argb_name"]   = argbPresetToString(cfg_->argb_preset);
        doc["argb_brt"]    = cfg_->argb_brightness;
        doc["tft_brt"]     = cfg_->tft_brightness;
        doc["wifi"]        = wifi_connected_;
        doc["ap"]          = ap_active_;
        doc["mqtt"]        = mqtt_connected_;
        doc["ble"]         = tel_->ble_connected;
        doc["rssi"]        = tel_->wifi_rssi;
        doc["ip"]          = tel_->ip_addr;
        doc["uptime_s"]    = tel_->uptime_sec;
        doc["fw"]          = FIRMWARE_VERSION;
        doc["hw"]          = HARDWARE_REVISION;

        if (net_) {
            JsonObject n = doc["net"].to<JsonObject>();
            n["wifi_ssid"]      = net_->wifi_ssid;
            n["mqtt_host"]      = net_->mqtt_host;
            n["mqtt_port"]      = net_->mqtt_port;
            n["mqtt_user"]      = net_->mqtt_user;
            n["mqtt_prefix"]    = net_->mqtt_prefix;
            n["ha_disc_prefix"] = net_->ha_disc_prefix;
        }
    }
    std::string out;
    serializeJson(doc, out);
    return out;
}

void NetService::setupHttpRoutes() {
    http_.on("/", HTTP_GET, [this]() {
        http_.send_P(200, "text/html; charset=utf-8", INDEX_HTML);
    });

    http_.on("/api/status", HTTP_OPTIONS, [this]() { sendCorsHeaders(); http_.send(204); });
    http_.on("/api/status", HTTP_GET, [this]() {
        sendCorsHeaders();
        std::string json = buildStatusJson();
        http_.send(200, "application/json", json.c_str());
    });

    // Offline / Direct PC CPU temperature push endpoint
    http_.on("/api/temp", HTTP_OPTIONS, [this]() { sendCorsHeaders(); http_.send(204); });
    http_.on("/api/temp", HTTP_POST, [this]() {
        sendCorsHeaders();
        String body = http_.arg("plain");
        float temp = NAN;

        JsonDocument doc;
        if (deserializeJson(doc, body) == DeserializationError::Ok) {
            if (doc["cpu_temp"].is<float>() || doc["cpu_temp"].is<int>()) {
                temp = doc["cpu_temp"].as<float>();
            } else if (doc["temp"].is<float>() || doc["temp"].is<int>()) {
                temp = doc["temp"].as<float>();
            }
        } else {
            // Also accept plain numeric body e.g. "64.5"
            body.trim();
            if (body.length() > 0) {
                char* endp = nullptr;
                float v = strtof(body.c_str(), &endp);
                if (endp && endp != body.c_str()) temp = v;
            }
        }

        if (isnan(temp) || temp < -20.0f || temp > 130.0f) {
            http_.send(400, "application/json", "{\"ok\":false,\"err\":\"invalid temp\"}");
            return;
        }
        if (cbs_.onCpuTemp) {
            cbs_.onCpuTemp(temp);
        }
        state_dirty_ = true;
        http_.send(200, "application/json", "{\"ok\":true}");
    });

    http_.on("/api/control", HTTP_OPTIONS, [this]() { sendCorsHeaders(); http_.send(204); });
    http_.on("/api/control", HTTP_POST, [this]() {
        sendCorsHeaders();
        String body = http_.arg("plain");
        bool ok = cbs_.onControlJson ? cbs_.onControlJson(body.c_str()) : false;
        if (ok) state_dirty_ = true;
        http_.send(ok ? 200 : 400, "application/json", ok ? "{\"ok\":true}" : "{\"ok\":false}");
    });

    http_.on("/api/config", HTTP_OPTIONS, [this]() { sendCorsHeaders(); http_.send(204); });
    http_.on("/api/config", HTTP_POST, [this]() {
        sendCorsHeaders();
        String body = http_.arg("plain");
        bool wifi_changed = false;
        bool ok = cbs_.onConfigJson ? cbs_.onConfigJson(body.c_str(), wifi_changed) : false;
        http_.send(ok ? 200 : 400, "application/json", ok ? "{\"ok\":true}" : "{\"ok\":false}");
        if (ok && wifi_changed) {
            delay(150);
            applyNetworkConfig(millis());
        }
    });

    http_.on("/api/reboot", HTTP_POST, [this]() {
        sendCorsHeaders();
        http_.send(200, "application/json", "{\"ok\":true,\"rebooting\":true}");
        delay(200);
        ESP.restart();
    });

    // Captive portal redirect for unknown hosts/paths when in AP setup mode
    http_.onNotFound([this]() {
        if (ap_active_) {
            http_.sendHeader("Location", "http://192.168.4.1/", true);
            http_.send(302, "text/plain", "");
        } else {
            http_.send(404, "application/json", "{\"err\":\"not found\"}");
        }
    });
}

void NetService::handleWifiState(uint32_t now_ms) {
    const bool now_conn = (WiFi.status() == WL_CONNECTED);

    if (now_conn && !wifi_connected_) {
        wifi_connected_ = true;
        stopAp();

        if (!mdns_started_) {
            mdns_started_ = MDNS.begin(DEVICE_HOSTNAME);
            if (mdns_started_) {
                MDNS.addService("http", "tcp", 80);
            }
        }
        if (!ota_started_) {
            ArduinoOTA.setHostname(DEVICE_HOSTNAME);
            ArduinoOTA.begin();
            ota_started_ = true;
        }
    } else if (!now_conn && wifi_connected_) {
        wifi_connected_      = false;
        mqtt_connected_      = false;
        discovery_published_ = false;
    }

    // If STA configured but failed to connect after 20s, enable fallback AP so user can reconfigure
    if (!wifi_connected_ && net_ && net_->wifi_ssid[0] != '\0') {
        if (!ap_active_ && (now_ms - wifi_start_ms_) >= 20000) {
            startAp();
        }
        if ((now_ms - last_wifi_retry_ms_) >= 15000) {
            last_wifi_retry_ms_ = now_ms;
            WiFi.begin(net_->wifi_ssid, net_->wifi_pass);
        }
    }
}

void NetService::publishSingleDiscovery(const char* component, const char* obj_id, const std::string& payload) {
    char topic[160];
    snprintf(topic, sizeof(topic), "%s/%s/%s/%s/config",
             net_->ha_disc_prefix, component, device_id_, obj_id);
    mqtt_.publish(topic, reinterpret_cast<const uint8_t*>(payload.data()), payload.size(), true);
}

void NetService::publishHaDiscovery() {
    if (!net_ || !mqtt_.connected()) return;

    const char* pfx = net_->mqtt_prefix;
    char state_t[80], avail_t[80], cfg_url[40];
    snprintf(state_t, sizeof(state_t), "%s/state", pfx);
    snprintf(avail_t, sizeof(avail_t), "%s/availability", pfx);
    snprintf(cfg_url, sizeof(cfg_url), "http://%s/", WiFi.localIP().toString().c_str());

    auto fillCommon = [&](JsonDocument& d, const char* obj_id, const char* name) {
        char uid[64];
        snprintf(uid, sizeof(uid), "%s_%s", device_id_, obj_id);
        d["uniq_id"] = uid;
        d["name"]    = name;
        d["avty_t"]  = avail_t;
        JsonObject dev = d["dev"].to<JsonObject>();
        JsonArray ids  = dev["ids"].to<JsonArray>();
        ids.add(device_id_);
        dev["name"] = "Legion R9000P Cooler";
        dev["mdl"]  = DEVICE_MODEL;
        dev["mf"]   = DEVICE_MANUFACTURER;
        dev["sw"]   = FIRMWARE_VERSION;
        dev["hw"]   = HARDWARE_REVISION;
        dev["cu"]   = cfg_url;
    };

    auto sendDoc = [&](const char* comp, const char* obj_id, JsonDocument& d) {
        std::string s;
        serializeJson(d, s);
        publishSingleDiscovery(comp, obj_id, s);
    };

    // 1. Primary Fan entity (power + percentage + preset modes)
    {
        JsonDocument d;
        fillCommon(d, "fan", "Pressure Fans");
        char cmd_pwr[80], cmd_pct[80], cmd_pre[80];
        snprintf(cmd_pwr, sizeof(cmd_pwr), "%s/cmd/standby", pfx);
        snprintf(cmd_pct, sizeof(cmd_pct), "%s/cmd/manual_pct", pfx);
        snprintf(cmd_pre, sizeof(cmd_pre), "%s/cmd/mode", pfx);
        d["stat_t"]       = state_t;
        d["stat_val_tpl"] = "{{ 'OFF' if value_json.standby else 'ON' }}";
        d["cmd_t"]        = cmd_pwr;
        d["pl_on"]        = "OFF"; // standby=OFF -> fan ON
        d["pl_off"]       = "ON";  // standby=ON  -> fan OFF
        d["pct_stat_t"]   = state_t;
        d["pct_val_tpl"]  = "{{ value_json.pwm }}";
        d["pct_cmd_t"]    = cmd_pct;
        d["pr_mode_stat_t"]  = state_t;
        d["pr_mode_val_tpl"] = "{{ value_json.mode }}";
        d["pr_mode_cmd_t"]   = cmd_pre;
        JsonArray prs = d["pr_modes"].to<JsonArray>();
        prs.add("AUTO"); prs.add("SILENT"); prs.add("PERF"); prs.add("TURBO"); prs.add("MANUAL");
        sendDoc("fan", "fan", d);
    }

    // 2. Mode Select
    {
        JsonDocument d;
        fillCommon(d, "mode", "Cooling Mode");
        char cmd[80]; snprintf(cmd, sizeof(cmd), "%s/cmd/mode", pfx);
        d["stat_t"]  = state_t;
        d["val_tpl"] = "{{ value_json.mode }}";
        d["cmd_t"]   = cmd;
        JsonArray opts = d["options"].to<JsonArray>();
        opts.add("AUTO"); opts.add("SILENT"); opts.add("PERF"); opts.add("TURBO"); opts.add("MANUAL");
        sendDoc("select", "mode", d);
    }

    // 3. ARGB Light (JSON schema with brightness + 5 Braun presets)
    {
        JsonDocument d;
        fillCommon(d, "argb", "ARGB Ambient Light");
        char cmd[80], st_l[80];
        snprintf(cmd, sizeof(cmd), "%s/cmd/argb", pfx);
        snprintf(st_l, sizeof(st_l), "%s/argb_state", pfx);
        d["schema"]     = "json";
        d["stat_t"]     = st_l;
        d["cmd_t"]      = cmd;
        d["brightness"] = true;
        d["effect"]     = true;
        JsonArray fx = d["fx_list"].to<JsonArray>();
        fx.add("Braun Amber"); fx.add("Thermal Sync"); fx.add("Soft Breath");
        fx.add("Dual Spectrum"); fx.add("Off");
        sendDoc("light", "argb", d);
    }

    // 4. Number controls: Anti-Beat Offset, TFT Brightness
    {
        JsonDocument d;
        fillCommon(d, "anti_beat", "Anti-Beat Fan2 Offset");
        char cmd[80]; snprintf(cmd, sizeof(cmd), "%s/cmd/anti_beat", pfx);
        d["stat_t"]  = state_t;
        d["val_tpl"] = "{{ value_json.anti_beat }}";
        d["cmd_t"]   = cmd;
        d["min"]     = 0;
        d["max"]     = MAX_ANTI_BEAT_PCT;
        d["step"]    = 1;
        d["unit_of_meas"] = "%";
        sendDoc("number", "anti_beat", d);
    }
    {
        JsonDocument d;
        fillCommon(d, "tft_brt", "Display Brightness");
        char cmd[80]; snprintf(cmd, sizeof(cmd), "%s/cmd/tft_brt", pfx);
        d["stat_t"]  = state_t;
        d["val_tpl"] = "{{ value_json.tft_brt }}";
        d["cmd_t"]   = cmd;
        d["min"]     = 10;
        d["max"]     = 100;
        d["step"]    = 5;
        d["unit_of_meas"] = "%";
        sendDoc("number", "tft_brt", d);
    }

    // 5. Standby Switch
    {
        JsonDocument d;
        fillCommon(d, "standby", "Standby Sleep");
        char cmd[80]; snprintf(cmd, sizeof(cmd), "%s/cmd/standby", pfx);
        d["stat_t"]  = state_t;
        d["val_tpl"] = "{{ 'ON' if value_json.standby else 'OFF' }}";
        d["cmd_t"]   = cmd;
        sendDoc("switch", "standby", d);
    }

    // 6. Telemetry Sensors
    auto addSensor = [&](const char* id, const char* name, const char* tpl,
                         const char* unit, const char* dev_cla) {
        JsonDocument d;
        fillCommon(d, id, name);
        d["stat_t"]  = state_t;
        d["val_tpl"] = tpl;
        if (unit && unit[0]) d["unit_of_meas"] = unit;
        if (dev_cla && dev_cla[0]) d["dev_cla"] = dev_cla;
        d["stat_cla"] = "measurement";
        sendDoc("sensor", id, d);
    };

    addSensor("cpu_temp",  "R9000P CPU Temperature", "{{ value_json.cpu_temp }}", "°C", "temperature");
    addSensor("in_temp",   "Intake Temperature",     "{{ value_json.in_temp }}",  "°C", "temperature");
    addSensor("in_rh",     "Intake Humidity",        "{{ value_json.in_rh }}",    "%",  "humidity");
    addSensor("fan1_rpm",  "Left Fan RPM",           "{{ value_json.rpm1 }}",     "RPM", "");
    addSensor("fan2_rpm",  "Right Fan RPM",          "{{ value_json.rpm2 }}",     "RPM", "");
    addSensor("fan1_pwm",  "Left Fan PWM",           "{{ value_json.pwm1 }}",     "%",   "");
    addSensor("fan2_pwm",  "Right Fan PWM",          "{{ value_json.pwm2 }}",     "%",   "");

    // 7. Diagnostic Binary Sensors (Stall Alarms + Watchdog + SHT40 Present)
    auto addBinSensor = [&](const char* id, const char* name, const char* tpl, const char* dev_cla) {
        JsonDocument d;
        fillCommon(d, id, name);
        d["stat_t"]  = state_t;
        d["val_tpl"] = tpl;
        d["dev_cla"] = dev_cla;
        sendDoc("binary_sensor", id, d);
    };

    addBinSensor("stall1",     "Left Fan Stall Alarm",  "{{ 'ON' if value_json.stall1 else 'OFF' }}", "problem");
    addBinSensor("stall2",     "Right Fan Stall Alarm", "{{ 'ON' if value_json.stall2 else 'OFF' }}", "problem");
    addBinSensor("cpu_online", "CPU Temp Source",       "{{ 'ON' if value_json.cpu_temp is not none else 'OFF' }}", "connectivity");
    addBinSensor("sht40_ok",   "SHT40 Sensor Present",  "{{ 'ON' if value_json.sht40 else 'OFF' }}",  "connectivity");

    discovery_published_ = true;
}

void NetService::publishMqttState() {
    if (!net_ || !cfg_ || !tel_ || !mqtt_.connected()) return;
    char topic[80];
    snprintf(topic, sizeof(topic), "%s/state", net_->mqtt_prefix);
    std::string status = buildStatusJson();
    mqtt_.publish(topic, status.c_str(), true);

    // Dedicated HA JSON Light state topic
    JsonDocument ld;
    ld["state"]      = (cfg_->argb_enabled && cfg_->argb_preset != ArgbPreset::OFF && !cfg_->standby) ? "ON" : "OFF";
    ld["brightness"] = static_cast<int>(lroundf(cfg_->argb_brightness * 2.55f));
    ld["effect"]     = argbPresetToString(cfg_->argb_preset);
    std::string lstr;
    serializeJson(ld, lstr);
    snprintf(topic, sizeof(topic), "%s/argb_state", net_->mqtt_prefix);
    mqtt_.publish(topic, lstr.c_str(), true);
}

void NetService::onMqttMessage(char* topic, uint8_t* payload, unsigned int length) {
    if (!net_) return;
    std::string msg(reinterpret_cast<const char*>(payload), length);
    std::string t(topic);
    std::string pfx(net_->mqtt_prefix);

    // 1. CPU temperature feed from Home Assistant automation / HASS.Agent / PC Agent
    if (t == pfx + "/input/cpu_temp") {
        float temp = NAN;
        JsonDocument doc;
        if (deserializeJson(doc, msg) == DeserializationError::Ok) {
            if (doc["cpu_temp"].is<float>() || doc["cpu_temp"].is<int>()) temp = doc["cpu_temp"].as<float>();
            else if (doc["temp"].is<float>() || doc["temp"].is<int>())    temp = doc["temp"].as<float>();
        } else {
            char* endp = nullptr;
            float v = strtof(msg.c_str(), &endp);
            if (endp && endp != msg.c_str()) temp = v;
        }
        if (!isnan(temp) && cbs_.onCpuTemp) {
            cbs_.onCpuTemp(temp);
            state_dirty_ = true;
        }
        return;
    }

    // 2. HA command topics -> translate to unified control JSON
    JsonDocument cmd;
    bool valid = false;

    if (t == pfx + "/cmd/mode") {
        cmd["mode"] = msg;
        cmd["standby"] = false;
        valid = true;
    } else if (t == pfx + "/cmd/manual_pct") {
        cmd["mode"] = "MANUAL";
        cmd["manual_pct"] = atoi(msg.c_str());
        cmd["standby"] = false;
        valid = true;
    } else if (t == pfx + "/cmd/anti_beat") {
        cmd["anti_beat"] = atoi(msg.c_str());
        valid = true;
    } else if (t == pfx + "/cmd/tft_brt") {
        cmd["tft_brightness"] = atoi(msg.c_str());
        valid = true;
    } else if (t == pfx + "/cmd/standby") {
        cmd["standby"] = (msg == "ON" || msg == "1" || msg == "true");
        valid = true;
    } else if (t == pfx + "/cmd/argb") {
        JsonDocument in;
        if (deserializeJson(in, msg) == DeserializationError::Ok) {
            if (in["state"].is<const char*>()) {
                cmd["argb_enabled"] = (strcmp(in["state"].as<const char*>(), "ON") == 0);
            }
            if (in["brightness"].is<int>()) {
                int brt = static_cast<int>(lroundf(in["brightness"].as<int>() * 100.0f / 255.0f));
                cmd["argb_brightness"] = brt;
            }
            if (in["effect"].is<const char*>()) {
                cmd["argb_name"] = in["effect"].as<const char*>();
            }
            valid = true;
        }
    }

    if (valid && cbs_.onControlJson) {
        std::string out;
        serializeJson(cmd, out);
        cbs_.onControlJson(out);
        state_dirty_ = true;
    }
}

void NetService::handleMqtt(uint32_t now_ms) {
    if (!wifi_connected_ || !net_ || net_->mqtt_host[0] == '\0') {
        mqtt_connected_ = false;
        return;
    }

    if (!mqtt_.connected()) {
        mqtt_connected_ = false;
        if ((now_ms - last_mqtt_retry_ms_) < 5000) {
            return;
        }
        last_mqtt_retry_ms_ = now_ms;

        mqtt_.setServer(net_->mqtt_host, net_->mqtt_port);
        char avail_t[80];
        snprintf(avail_t, sizeof(avail_t), "%s/availability", net_->mqtt_prefix);

        bool ok = false;
        if (net_->mqtt_user[0] != '\0') {
            ok = mqtt_.connect(device_id_, net_->mqtt_user, net_->mqtt_pass, avail_t, 1, true, "offline");
        } else {
            ok = mqtt_.connect(device_id_, avail_t, 1, true, "offline");
        }

        if (ok) {
            mqtt_connected_ = true;
            mqtt_.publish(avail_t, "online", true);

            char sub[96];
            snprintf(sub, sizeof(sub), "%s/cmd/#", net_->mqtt_prefix);
            mqtt_.subscribe(sub);
            snprintf(sub, sizeof(sub), "%s/input/cpu_temp", net_->mqtt_prefix);
            mqtt_.subscribe(sub);

            if (!discovery_published_) {
                publishHaDiscovery();
            }
            state_dirty_ = true;
        }
        return;
    }

    mqtt_.loop();
    if (state_dirty_ || (now_ms - last_mqtt_pub_ms_) >= 2000) {
        state_dirty_      = false;
        last_mqtt_pub_ms_ = now_ms;
        publishMqttState();
    }
}

void NetService::loop(uint32_t now_ms) {
    handleWifiState(now_ms);
    if (ap_active_) {
        dns_.processNextRequest();
    }
    http_.handleClient();
    if (ota_started_ && wifi_connected_) {
        ArduinoOTA.handle();
    }
    handleMqtt(now_ms);
}
