#!/usr/bin/env python3
"""
Legion R9000P 2023 Pressure Cooler — Windows CPU Temperature Push Agent
=======================================================================
Lightweight background script that reads R9000P CPU temperature (AMD Ryzen
7745HX / 7945HX Tctl/Tdie or Intel CPU Package) and pushes it to the ESP32-S3
cooler every few seconds so AUTO mode runs smoothly even WITHOUT Home Assistant.

Supported temperature sources (auto-discovered in priority order):
  1. LibreHardwareMonitor built-in HTTP JSON server (http://127.0.0.1:8085/data.json)
     -> Recommended! Zero pip dependencies, works without Python running elevated.
  2. LibreHardwareMonitor WMI (root\\LibreHardwareMonitor) via `wmi` or PowerShell CIM
  3. OpenHardwareMonitor WMI (root\\OpenHardwareMonitor)
  4. Windows ACPI Thermal Zone (root\\WMI MSAcpi_ThermalZoneTemperature, coarse fallback)

Supported push transports:
  - http   (default, offline/direct): POST http://legion-cooler.local/api/temp
  - mqtt   (via Home Assistant broker): publish to <prefix>/input/cpu_temp
  - serial (USB-UART debug/direct): write "TEMP:<val>\\n" at 115200 baud
           V2.8 NOTE: Onboard D_5V (SS34) + R_A1/R_A2 isolate USB 5V -> safe with 12V OFF or ON.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

LOG = logging.getLogger("r9000p_temp_agent")

# Priority-ordered sensor name patterns for AMD Ryzen 7000HX (R9000P 2023) & Intel
CPU_TEMP_PATTERNS = (
    re.compile(r"core\s*\(tctl/tdie\)", re.I),
    re.compile(r"cpu\s*\(tctl/tdie\)", re.I),
    re.compile(r"tctl/tdie", re.I),
    re.compile(r"cpu\s*package", re.I),
    re.compile(r"package", re.I),
    re.compile(r"core\s*max", re.I),
    re.compile(r"core\s*average", re.I),
)


@dataclass
class AgentConfig:
    cooler_url: str = "http://legion-cooler.local/api/temp"
    transport: str = "http"  # "http" | "mqtt" | "serial"
    source: str = "auto"     # "auto" | "lhm_http" | "lhm_wmi" | "ohm_wmi" | "acpi" | "mock"
    lhm_http_url: str = "http://127.0.0.1:8085/data.json"
    interval_sec: float = 3.0
    http_timeout_sec: float = 2.5
    ema_alpha: float = 0.5   # 1.0 = no smoothing; 0.5 = mild spike damping
    # Optional MQTT transport settings
    mqtt_host: str = ""
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_pass: str = ""
    mqtt_topic: str = "legion_cooler/input/cpu_temp"
    # Optional Serial transport settings
    serial_port: str = ""
    serial_baud: int = 115200
    # Testing override
    mock_temp: Optional[float] = None
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str) -> "AgentConfig":
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cfg = cls()
        for k, v in raw.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)
            else:
                cfg.extra[k] = v
        return cfg


def parse_lhm_value(val_str: str) -> Optional[float]:
    """Parse LibreHardwareMonitor strings like '64.5 °C' or '64,5 °C'."""
    if not val_str:
        return None
    m = re.search(r"(-?\d+(?:[.,]\d+)?)", str(val_str))
    if not m:
        return None
    try:
        v = float(m.group(1).replace(",", "."))
        return v if (0.0 <= v <= 125.0) else None
    except ValueError:
        return None


def extract_cpu_temp_from_lhm_tree(node: dict[str, Any]) -> Optional[float]:
    """
    Walk LibreHardwareMonitor /data.json tree and pick the highest-priority
    CPU temperature sensor (AMD Ryzen Tctl/Tdie preferred over generic core temps).
    """
    candidates: list[tuple[int, float]] = []

    def walk(cur: dict[str, Any], in_cpu: bool, in_temp_group: bool) -> None:
        text = str(cur.get("Text", ""))
        img = str(cur.get("ImageURL", "")).lower()
        node_type = str(cur.get("Type", "")).lower()

        is_cpu = in_cpu or ("cpu" in img) or bool(re.search(r"\b(ryzen|intel|amd|core\s+i\d)\b", text, re.I))
        is_temp = in_temp_group or (text.lower() == "temperatures") or (node_type == "temperature")

        val = parse_lhm_value(cur.get("Value", ""))
        if is_cpu and is_temp and val is not None and not cur.get("Children"):
            prio = len(CPU_TEMP_PATTERNS) + 1
            for idx, pat in enumerate(CPU_TEMP_PATTERNS):
                if pat.search(text):
                    prio = idx
                    break
            candidates.append((prio, val))

        for child in cur.get("Children", []) or []:
            if isinstance(child, dict):
                walk(child, is_cpu, is_temp)

    walk(node, False, False)
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    return candidates[0][1]


def acpi_deci_kelvin_to_celsius(raw_val: float) -> Optional[float]:
    """Convert MSAcpi_ThermalZoneTemperature (tenths of Kelvin) to Celsius."""
    c = (raw_val / 10.0) - 273.15
    return round(c, 1) if (5.0 <= c <= 125.0) else None


class EmaFilter:
    def __init__(self, alpha: float = 0.5) -> None:
        self.alpha = max(0.05, min(1.0, alpha))
        self._value: Optional[float] = None

    def update(self, sample: float) -> float:
        if not math.isfinite(sample):
            return self._value if self._value is not None else 0.0
        if self._value is None:
            self._value = sample
        else:
            self._value = self.alpha * sample + (1.0 - self.alpha) * self._value
        return round(self._value, 1)


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def read_lhm_http(url: str, timeout: float = 1.5) -> Optional[float]:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with _DIRECT_OPENER.open(req, timeout=timeout) as resp:
            tree = json.loads(resp.read().decode("utf-8", errors="ignore"))
        return extract_cpu_temp_from_lhm_tree(tree)
    except Exception:
        return None


def _query_wmi_namespace_ps(namespace: str) -> Optional[float]:
    """Query LibreHardwareMonitor / OpenHardwareMonitor WMI via PowerShell CIM (zero pip deps)."""
    if sys.platform != "win32":
        return None
    ps_cmd = (
        f"Get-CimInstance -Namespace {namespace} -ClassName Sensor "
        f"-Filter \"SensorType='Temperature'\" -ErrorAction SilentlyContinue | "
        f"Select-Object Name,Value | ConvertTo-Json -Compress"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
            timeout=3.0,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if not out:
            return None
        rows = json.loads(out)
        if isinstance(rows, dict):
            rows = [rows]
        best: Optional[tuple[int, float]] = None
        for row in rows:
            name = str(row.get("Name", ""))
            try:
                val = float(row.get("Value"))
            except (TypeError, ValueError):
                continue
            if not (5.0 <= val <= 125.0):
                continue
            for idx, pat in enumerate(CPU_TEMP_PATTERNS):
                if pat.search(name):
                    if best is None or idx < best[0]:
                        best = (idx, val)
                    break
        return best[1] if best else None
    except Exception:
        return None


def read_lhm_wmi() -> Optional[float]:
    return _query_wmi_namespace_ps("root\\LibreHardwareMonitor")


def read_ohm_wmi() -> Optional[float]:
    return _query_wmi_namespace_ps("root\\OpenHardwareMonitor")


def read_acpi_wmi() -> Optional[float]:
    if sys.platform != "win32":
        return None
    ps_cmd = (
        "Get-CimInstance -Namespace root\\WMI -ClassName MSAcpi_ThermalZoneTemperature "
        "-ErrorAction SilentlyContinue | Select-Object -ExpandProperty CurrentTemperature | "
        "ConvertTo-Json -Compress"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
            timeout=3.0,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if not out:
            return None
        vals = json.loads(out)
        if not isinstance(vals, list):
            vals = [vals]
        temps = [acpi_deci_kelvin_to_celsius(float(v)) for v in vals]
        valid = [t for t in temps if t is not None]
        return max(valid) if valid else None
    except Exception:
        return None


def read_cpu_temperature(cfg: AgentConfig) -> tuple[Optional[float], str]:
    if cfg.mock_temp is not None or cfg.source == "mock":
        return (cfg.mock_temp if cfg.mock_temp is not None else 60.0), "mock"

    order = (
        [cfg.source]
        if cfg.source != "auto"
        else ["lhm_http", "lhm_wmi", "ohm_wmi", "acpi"]
    )
    for src in order:
        val: Optional[float] = None
        if src == "lhm_http":
            val = read_lhm_http(cfg.lhm_http_url)
        elif src == "lhm_wmi":
            val = read_lhm_wmi()
        elif src == "ohm_wmi":
            val = read_ohm_wmi()
        elif src == "acpi":
            val = read_acpi_wmi()
        if val is not None:
            return val, src
    return None, "none"


def push_http(url: str, temp_c: float, timeout: float) -> bool:
    body = json.dumps({"cpu_temp": round(temp_c, 1)}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _DIRECT_OPENER.open(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except urllib.error.URLError as exc:
        LOG.warning("HTTP push failed (%s): %s", url, exc.reason)
        return False
    except Exception as exc:
        LOG.warning("HTTP push error (%s): %s", url, exc)
        return False


class MqttPusher:
    def __init__(self, cfg: AgentConfig) -> None:
        self.cfg = cfg
        self._client = None

    def push(self, temp_c: float) -> bool:
        try:
            import paho.mqtt.client as mqtt  # type: ignore
        except ImportError:
            LOG.error("MQTT transport requires paho-mqtt: pip install paho-mqtt")
            return False

        if self._client is None:
            if hasattr(mqtt, "CallbackAPIVersion"):
                self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            else:
                self._client = mqtt.Client()
            if self.cfg.mqtt_user:
                self._client.username_pw_set(self.cfg.mqtt_user, self.cfg.mqtt_pass)
            self._client.connect(self.cfg.mqtt_host, int(self.cfg.mqtt_port), keepalive=30)
            self._client.loop_start()

        info = self._client.publish(self.cfg.mqtt_topic, f"{temp_c:.1f}", qos=0)
        return info.rc == 0


class SerialPusher:
    def __init__(self, cfg: AgentConfig) -> None:
        self.cfg = cfg
        self._ser = None

    def push(self, temp_c: float) -> bool:
        try:
            import serial  # type: ignore
        except ImportError:
            LOG.error("Serial transport requires pyserial: pip install pyserial")
            return False
        try:
            if self._ser is None or not self._ser.is_open:
                self._ser = serial.Serial(self.cfg.serial_port, self.cfg.serial_baud, timeout=1)
            self._ser.write(f"TEMP:{temp_c:.1f}\n".encode("ascii"))
            return True
        except Exception as exc:
            LOG.warning("Serial push failed: %s", exc)
            self._ser = None
            return False


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Legion R9000P CPU Temperature Push Agent")
    p.add_argument("--config", "-c", help="Path to JSON config file")
    p.add_argument("--url", help="Cooler HTTP endpoint (default http://legion-cooler.local/api/temp)")
    p.add_argument("--transport", choices=["http", "mqtt", "serial"], help="Push transport")
    p.add_argument("--source", choices=["auto", "lhm_http", "lhm_wmi", "ohm_wmi", "acpi", "mock"])
    p.add_argument("--interval", type=float, help="Push interval in seconds (default 3.0)")
    p.add_argument("--mock-temp", type=float, help="Override CPU temp for testing")
    p.add_argument("--once", action="store_true", help="Send a single sample and exit")
    p.add_argument("--verbose", "-v", action="store_true")
    return p


def main(argv: Optional[list[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    cfg = AgentConfig()
    default_cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    cfg_path = args.config or (default_cfg if os.path.exists(default_cfg) else None)
    if cfg_path:
        cfg = AgentConfig.from_file(cfg_path)
        LOG.info("Loaded config from %s", cfg_path)

    if args.url:
        cfg.cooler_url = args.url
    if args.transport:
        cfg.transport = args.transport
    if args.source:
        cfg.source = args.source
    if args.interval:
        cfg.interval_sec = max(1.0, args.interval)
    if args.mock_temp is not None:
        cfg.mock_temp = args.mock_temp

    ema = EmaFilter(cfg.ema_alpha)
    mqtt_pusher = MqttPusher(cfg) if cfg.transport == "mqtt" else None
    ser_pusher = SerialPusher(cfg) if cfg.transport == "serial" else None

    LOG.info(
        "Started R9000P Temp Agent: transport=%s target=%s source=%s interval=%.1fs",
        cfg.transport,
        cfg.cooler_url if cfg.transport == "http" else (cfg.mqtt_host if cfg.transport == "mqtt" else cfg.serial_port),
        cfg.source,
        cfg.interval_sec,
    )

    while True:
        raw_temp, src = read_cpu_temperature(cfg)
        if raw_temp is None:
            LOG.warning(
                "No CPU temp sensor detected. Start LibreHardwareMonitor (Options -> Remote Web Server on port 8085) "
                "or run as Administrator for WMI."
            )
        else:
            filtered = ema.update(raw_temp)
            if cfg.transport == "http":
                ok = push_http(cfg.cooler_url, filtered, cfg.http_timeout_sec)
            elif cfg.transport == "mqtt" and mqtt_pusher:
                ok = mqtt_pusher.push(filtered)
            elif cfg.transport == "serial" and ser_pusher:
                ok = ser_pusher.push(filtered)
            else:
                ok = False

            if ok:
                LOG.info("CPU %.1f°C (raw %.1f°C via %s) -> pushed OK", filtered, raw_temp, src)

        if args.once:
            return 0
        time.sleep(cfg.interval_sec)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        LOG.info("Stopped by user.")
        sys.exit(0)
