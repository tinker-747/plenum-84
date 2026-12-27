#!/usr/bin/env python3
"""Unit tests for r9000p_temp_agent.py (runs cleanly on macOS/Linux/Windows)."""

import http.server
import json
import threading
import unittest

from r9000p_temp_agent import (
    EmaFilter,
    acpi_deci_kelvin_to_celsius,
    extract_cpu_temp_from_lhm_tree,
    parse_lhm_value,
    push_http,
)

SAMPLE_LHM_TREE = {
    "Text": "R9000P-2023",
    "Children": [
        {
            "Text": "AMD Ryzen 7 7745HX",
            "ImageURL": "images_icon/cpu.png",
            "Children": [
                {
                    "Text": "Temperatures",
                    "Children": [
                        {"Text": "Core #0", "Value": "58.2 °C", "Children": []},
                        {"Text": "Core (Tctl/Tdie)", "Value": "67.4 °C", "Children": []},
                        {"Text": "CCD1 (Tdie)", "Value": "63.0 °C", "Children": []},
                    ],
                }
            ],
        },
        {
            "Text": "NVIDIA GeForce RTX 4060 Laptop GPU",
            "ImageURL": "images_icon/nvidia.png",
            "Children": [
                {
                    "Text": "Temperatures",
                    "Children": [{"Text": "GPU Core", "Value": "71.0 °C", "Children": []}],
                }
            ],
        },
    ],
}


class TestPcAgent(unittest.TestCase):
    def test_parse_lhm_value(self):
        self.assertAlmostEqual(parse_lhm_value("64.5 °C"), 64.5)
        self.assertAlmostEqual(parse_lhm_value("71,2 °C"), 71.2)
        self.assertIsNone(parse_lhm_value("N/A"))
        self.assertIsNone(parse_lhm_value("999.0 °C"))

    def test_extract_ryzen_tctl_tdie_over_gpu_and_cores(self):
        temp = extract_cpu_temp_from_lhm_tree(SAMPLE_LHM_TREE)
        self.assertAlmostEqual(temp, 67.4)

    def test_acpi_conversion(self):
        # 3382 deci-Kelvin = 338.2 K = 65.05 °C -> 65.0 / 65.1
        self.assertAlmostEqual(acpi_deci_kelvin_to_celsius(3382), 65.1, places=1)
        self.assertIsNone(acpi_deci_kelvin_to_celsius(0))

    def test_ema_filter(self):
        f = EmaFilter(alpha=0.5)
        self.assertAlmostEqual(f.update(60.0), 60.0)
        self.assertAlmostEqual(f.update(70.0), 65.0)
        self.assertAlmostEqual(f.update(70.0), 67.5)

    def test_http_push_end_to_end(self):
        received = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                received["path"] = self.path
                received["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"ok":true}')

            def log_message(self, *args):
                pass

        srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            ok = push_http(f"http://127.0.0.1:{port}/api/temp", 64.5, timeout=2.0)
            self.assertTrue(ok)
            self.assertEqual(received["path"], "/api/temp")
            self.assertAlmostEqual(received["body"]["cpu_temp"], 64.5)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
