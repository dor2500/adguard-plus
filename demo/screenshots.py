#!/usr/bin/env python3
"""Takes README & Release screenshots from demo_server.py using headless Chrome."""
import argparse
import os
import shutil
import subprocess
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "screenshots")
BASE = os.environ.get("DEMO_URL", "http://127.0.0.1:8799/")
ASK_HE = "למה הטלוויזיה מנסה לגשת ל-ads.example-tv.com?"
ASK_EN = "Why does the TV keep calling ads.example-tv.com?"

SHOTS = [
    ("dashboard-he", {"lang": "he", "theme": "dark"}, 1440, 1020, 1),
    ("dashboard-en-light", {"lang": "en", "theme": "light"}, 1440, 1020, 1),
    ("ai-he", {"lang": "he", "theme": "dark", "open": "ai", "ask": ASK_HE}, 1440, 900, 1),
    ("ai-en", {"lang": "en", "theme": "dark", "open": "ai", "ask": ASK_EN}, 1440, 900, 1),
    ("check-he", {"lang": "he", "theme": "dark", "open": "check", "domain": "ads.example-tv.com"}, 1440, 900, 1),
    ("check-en", {"lang": "en", "theme": "dark", "open": "check", "domain": "ads.example-tv.com"}, 1440, 900, 1),
    ("devices-he", {"lang": "he", "theme": "dark", "open": "devices"}, 1440, 900, 1),
    ("devices-en", {"lang": "en", "theme": "dark", "open": "devices"}, 1440, 900, 1),
    ("health-he", {"lang": "he", "theme": "dark", "open": "health"}, 1440, 900, 1),
    ("health-en", {"lang": "en", "theme": "dark", "open": "health"}, 1440, 900, 1),
    ("settings-en", {"lang": "en", "theme": "dark", "open": "settings"}, 1440, 900, 1),
    ("palette-en", {"lang": "en", "theme": "dark", "open": "palette"}, 1440, 900, 1),
    ("mobile-dashboard-he", {"lang": "he", "theme": "dark"}, 500, 920, 1),
    ("mobile-ai-he", {"lang": "he", "theme": "dark", "open": "ai", "ask": ASK_HE}, 500, 920, 1),
]


def find_chrome(given):
    for c in [
        given,
        os.environ.get("CHROME"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "google-chrome",
        "chromium",
    ]:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return c
    raise SystemExit("Chrome not found, pass --chrome")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome")
    args = ap.parse_args()
    chrome = find_chrome(args.chrome)
    os.makedirs(OUT, exist_ok=True)
    for name, q, w, h, scale in SHOTS:
        url = BASE + "?" + urllib.parse.urlencode(q)
        out = os.path.abspath(os.path.join(OUT, name + ".png"))
        with tempfile.TemporaryDirectory() as prof:
            subprocess.run([
                chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                f"--user-data-dir={prof}", f"--window-size={w},{h}", f"--force-device-scale-factor={scale}",
                "--virtual-time-budget=5000", "--run-all-compositor-stages-before-draw",
                f"--screenshot={out}", url,
            ], check=True, capture_output=True, timeout=90)
        print("saved", os.path.relpath(out, os.path.join(HERE, "..")))


if __name__ == "__main__":
    main()
