#!/usr/bin/env python3
"""Self-contained demo server for AdGuard Home Plus.

Serves a realistic AdGuard Home dashboard UI with fake data + injects web/plus.*
so you can preview the UI and generate README/Release screenshots without a live
AdGuard Home instance.

    python demo/demo_server.py [--port 8799]
"""
import argparse
import json
import mimetypes
import os
import re
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.abspath(os.path.join(HERE, "..", "web"))

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AdGuard Home</title>
  <style>
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; }
    .agh-nav { display: flex; gap: 20px; padding: 12px 24px; border-bottom: 1px solid rgba(128,128,128,.2); font-weight: 600; font-size: 14px; }
    .agh-nav a { color: inherit; text-decoration: none; opacity: .85; }
    .agh-nav a.active { color: #10b981; opacity: 1; }
    .page-main { max-width: 1280px; margin: 0 auto; padding: 20px 24px 48px; }
    .kpi-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 18px; }
    .kpi-tile { padding: 18px; border-radius: 16px; color: #fff; box-shadow: 0 10px 26px rgba(0,0,0,.22); }
    .kpi-tile small { display: block; opacity: .9; font-weight: 600; margin-bottom: 6px; }
    .kpi-tile b { font-size: 28px; font-weight: 800; }
    .t-cyan { background: linear-gradient(135deg, #0ea5e9, #6366f1); }
    .t-rose { background: linear-gradient(135deg, #f43f5e, #a855f7); }
    .t-amber { background: linear-gradient(135deg, #f59e0b, #ef4444); }
    .t-green { background: linear-gradient(135deg, #10b981, #0ea5e9); }
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }
    @media (max-width: 820px) { .grid-2 { grid-template-columns: 1fr; } }
    .card { padding: 16px 18px; }
    .card h3 { margin: 0 0 12px; font-size: 15px; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: start; padding: 8px 6px; border-bottom: 1px solid rgba(128,128,128,.16); }
  </style>
  <link rel="stylesheet" href="/plus/plus.css" />
  <script src="/plus/i18n-he.js"></script>
  <script defer src="/plus/plus.js"></script>
</head>
<body>
  <nav class="agh-nav">
    <a href="#" class="active">Dashboard</a>
    <a href="#">Settings</a>
    <a href="#">Filters</a>
    <a href="#">Query Log</a>
    <a href="#">Setup Guide</a>
  </nav>
  <main class="page-main">
    <div class="kpi-row">
      <div class="kpi-tile t-cyan"><small>DNS Queries</small><b>42,819</b></div>
      <div class="kpi-tile t-rose"><small>Blocked by Filters</small><b>9,642 (22.5%)</b></div>
      <div class="kpi-tile t-amber"><small>Blocked Malware/Phishing</small><b>148</b></div>
      <div class="kpi-tile t-green"><small>Average processing time</small><b>11.4 ms</b></div>
    </div>
    <div class="card">
      <h3>General statistics — for the last 24 hours</h3>
      <svg viewBox="0 0 900 180" style="width:100%;height:170px;display:block">
        <defs>
          <linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#10b981" stop-opacity=".45"/><stop offset="100%" stop-color="#10b981" stop-opacity="0"/></linearGradient>
          <linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f43f5e" stop-opacity=".4"/><stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/></linearGradient>
        </defs>
        <path d="M0,140 Q90,90 180,110 T360,65 T540,85 T720,45 T900,70 L900,180 L0,180 Z" fill="url(#g1)"/>
        <path d="M0,140 Q90,90 180,110 T360,65 T540,85 T720,45 T900,70" fill="none" stroke="#10b981" stroke-width="3"/>
        <path d="M0,165 Q90,145 180,152 T360,130 T540,140 T720,118 T900,135 L900,180 L0,180 Z" fill="url(#g2)"/>
        <path d="M0,165 Q90,145 180,152 T360,130 T540,140 T720,118 T900,135" fill="none" stroke="#f43f5e" stroke-width="2.5"/>
      </svg>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3>Top blocked domains</h3>
        <table>
          <thead><tr><th>Domain</th><th>Requests count</th></tr></thead>
          <tbody>
            <tr><td>ads.example-tv.com</td><td>1,842</td></tr>
            <tr><td>telemetry.example-os.net</td><td>1,210</td></tr>
            <tr><td>pixel.adtracker.io</td><td>984</td></tr>
            <tr><td>metrics.mobile-sdk.com</td><td>615</td></tr>
          </tbody>
        </table>
      </div>
      <div class="card">
        <h3>Top clients</h3>
        <table>
          <thead><tr><th>Client</th><th>Requests count</th></tr></thead>
          <tbody>
            <tr><td>192.168.1.14 (Living room TV)</td><td>14,220</td></tr>
            <tr><td>192.168.1.21 (Mom's iPhone)</td><td>8,910</td></tr>
            <tr><td>192.168.1.33 (Work Laptop)</td><td>7,450</td></tr>
            <tr><td>192.168.1.45 (Kids Tablet)</td><td>5,120</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </main>
</body>
</html>
"""


def demo_api(ep, body, he):
    now = int(time.time())
    if ep == "ping":
        return {"ok": True, "version": "1.0.0-demo"}
    if ep == "ai_insight":
        return {"at": now, "text": (
            "🟢 AdGuard Home פעיל ויציב: זמן תגובה ממוצע 11.4ms.\n"
            "🛡️ נחסמו היום 9,642 בקשות (22.5%), רובן מהטלוויזיה בסלון.\n"
            "📱 הטאבלט של הילדים מנותק זמנית ויחזור אוטומטית בעוד 30 דקות.\n"
            "🔒 ציון האבטחה של הרשת: 90/100."
        ) if he else (
            "🟢 AdGuard Home is healthy: average DNS latency 11.4ms.\n"
            "🛡️ 9,642 requests blocked today (22.5%), mostly from the Living Room TV.\n"
            "📱 Kids Tablet is temporarily cut off and reconnects automatically in 30m.\n"
            "🔒 Network security score: 90/100."
        )}
    if ep == "ai_chat":
        return {
            "provider": "Google Gemini",
            "reply": (
                "בדקתי את **ads.example-tv.com**:\n"
                "• הוא חסום ברשימת **AdGuard DNS filter** (פרסומות ומעקב).\n"
                "• הטלוויזיה בסלון (`192.168.1.14`) ניסתה לגשת אליו 1,842 פעמים ב-24 השעות האחרונות.\n\n"
                "זה דומיין פרסומות — מומלץ להשאיר חסום."
            ) if he else (
                "I checked **ads.example-tv.com**:\n"
                "• It is blocked by **AdGuard DNS filter** (Ads & tracking).\n"
                "• The Living Room TV (`192.168.1.14`) queried it 1,842 times in the last 24 hours.\n\n"
                "It is an ad domain, so keeping it blocked is recommended."
            ),
        }
    if ep == "check_domain":
        d = (body.get("domain") or "ads.example-tv.com").lower()
        blocked = bool(re.search(r"ad|track|metric|telemetry", d))
        return {
            "domain": d,
            "verdict": "blocked" if blocked else "clean",
            "categories": [{"key": "ads", "label": "פרסומות ומעקב" if he else "Ads & tracking"}] if blocked else [],
            "summary": (
                f"{d} חסום. קטגוריה: פרסומות ומעקב. הסיבה: AdGuard DNS filter (||ads.example-tv.com^)." if (blocked and he)
                else f"{d} is blocked. Category: Ads & tracking. Reason: AdGuard DNS filter (||ads.example-tv.com^)." if blocked
                else f"{d} לא חסום ע\"י AdGuard Home." if he else f"{d} is NOT blocked by AdGuard Home."
            ),
        }
    if ep == "devices":
        return {"devices": [
            {"key": "192.168.1.45", "ip": "192.168.1.45", "name": "הטאבלט של הילדים" if he else "Kids Tablet", "vendor": "Samsung Electronics", "blocked": True},
            {"key": "192.168.1.14", "ip": "192.168.1.14", "name": "טלוויזיה בסלון" if he else "Living Room TV", "vendor": "LG Electronics", "blocked": False},
            {"key": "192.168.1.21", "ip": "192.168.1.21", "name": "האייפון של אמא" if he else "Mom's iPhone", "vendor": "Apple, Inc.", "blocked": False},
            {"key": "192.168.1.33", "ip": "192.168.1.33", "name": "מחשב עבודה" if he else "Work Laptop", "vendor": "Intel Corporate", "blocked": False},
            {"key": "192.168.1.52", "ip": "192.168.1.52", "name": "פלייסטיישן" if he else "PlayStation 5", "vendor": "Sony Interactive", "blocked": False, "focus": {"cats": ["games"]}},
        ]}
    if ep == "health":
        return {
            "cpu": {"pct": 12}, "ram": {"pct": 38}, "disk": {"pct": 19},
            "autofix": {
                "enabled": True,
                "checks": [
                    {"ok": True, "label": "שירות AdGuard Home פעיל" if he else "AdGuard Home service is running"},
                    {"ok": True, "label": "פענוח DNS עובד (DoH)" if he else "DNS resolution works (DoH)"},
                    {"ok": True, "label": "רשימות החסימה עדכניות" if he else "Filter lists are fresh"},
                    {"ok": True, "label": "מקום פנוי בדיסק: 81%" if he else "Free disk space: 81%"},
                ],
            },
        }
    if ep == "security":
        return {"score": 90}
    if ep == "backups":
        return {"backups": [
            {"name": "adguard-plus-20261128-daily.tar.gz", "reason": "daily"},
            {"name": "adguard-plus-20261127-daily.tar.gz", "reason": "daily"},
        ]}
    if ep == "ai_config":
        return {
            "mode": "auto",
            "providers": {
                "gemini": {"name": "Google Gemini", "has_key": True, "key_hint": "…x9K2"},
                "groq": {"name": "Groq", "has_key": False, "key_hint": ""},
                "llm7": {"name": "LLM7 (Free)", "has_key": False, "key_hint": ""},
            },
        }
    return {"ok": True}


class DemoHandler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        p = urllib.parse.urlsplit(self.path)
        if p.path.startswith("/plus/api"):
            self._api(p)
        elif p.path.startswith("/plus/"):
            rel = p.path[len("/plus/"):]
            full = os.path.join(WEB_DIR, rel)
            if os.path.isfile(full):
                ctype, _ = mimetypes.guess_type(full)
                data = open(full, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", ctype or "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_error(404)
        else:
            data = DASHBOARD_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def do_POST(self):
        p = urllib.parse.urlsplit(self.path)
        self._api(p)

    def _api(self, p):
        qs = urllib.parse.parse_qs(p.query)
        ep = (qs.get("ep") or [""])[0]
        he = (qs.get("lang") or ["he"])[0] == "he"
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        res = json.dumps(demo_api(ep, body, he), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(res)))
        self.end_headers()
        self.wfile.write(res)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    args = ap.parse_args()
    print(f"AdGuard Home Plus demo server on http://127.0.0.1:{args.port}/")
    ThreadingHTTPServer(("127.0.0.1", args.port), DemoHandler).serve_forever()
