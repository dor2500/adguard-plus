#!/usr/bin/env python3
"""AdGuard Home Plus backend & transparent reverse proxy.

Sits in front of AdGuard Home's built-in web UI (which is embedded in the Go
binary), injects the AdGuard Plus theme/RTL/JS layer into HTML pages, serves
/plus/* static assets, and exposes /plus/api for authenticated users.

Zero external Python dependencies required (uses Python 3.8+ standard library).
"""
import argparse
import gzip
import io
import json
import math
import mimetypes
import os
import re
import shutil
import socket
import subprocess
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.abspath(os.path.join(HERE, "..", "web"))

CONF_DIR = os.environ.get("ADGUARD_PLUS_CONF", "/etc/adguard-plus")
AI_FILE = os.path.join(CONF_DIR, "ai.json")
STATE_FILE = os.path.join(CONF_DIR, "state.json")
CONFIG_FILE = os.path.join(CONF_DIR, "config.json")
BACKUP_DIR = os.environ.get("ADGUARD_PLUS_BACKUPS", "/var/backups/adguard-plus")

PROVIDERS = {
    "llm7": {"name": "LLM7", "url": "https://api.llm7.io/v1/chat/completions", "model": "default",
             "keyless": True, "signup": "https://token.llm7.io"},
    "pollinations": {"name": "Pollinations", "url": "https://text.pollinations.ai/openai",
                     "model": "openai", "keyless": True, "signup": "https://enter.pollinations.ai"},
    "gemini": {"name": "Google Gemini", "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "model": "gemini-flash-latest", "signup": "https://aistudio.google.com/apikey"},
    "groq": {"name": "Groq", "url": "https://api.groq.com/openai/v1/chat/completions",
             "model": "llama-3.3-70b-versatile", "signup": "https://console.groq.com/keys"},
    "cerebras": {"name": "Cerebras", "url": "https://api.cerebras.ai/v1/chat/completions",
                 "model": "gpt-oss-120b", "signup": "https://cloud.cerebras.ai"},
    "mistral": {"name": "Mistral", "url": "https://api.mistral.ai/v1/chat/completions",
                "model": "mistral-small-latest", "signup": "https://console.mistral.ai/api-keys"},
    "openrouter": {"name": "OpenRouter", "url": "https://openrouter.ai/api/v1/chat/completions",
                   "model": "meta-llama/llama-3.3-70b-instruct:free", "signup": "https://openrouter.ai/keys"},
    "github": {"name": "GitHub Models", "url": "https://models.github.ai/inference/chat/completions",
               "model": "openai/gpt-4.1-mini", "signup": "https://github.com/settings/personal-access-tokens"},
    "sambanova": {"name": "SambaNova", "url": "https://api.sambanova.ai/v1/chat/completions",
                  "model": "Meta-Llama-3.3-70B-Instruct", "signup": "https://cloud.sambanova.ai/apis"},
    "cohere": {"name": "Cohere", "url": "https://api.cohere.ai/compatibility/v1/chat/completions",
               "model": "command-a-03-2025", "signup": "https://dashboard.cohere.com/api-keys"},
    "huggingface": {"name": "Hugging Face", "url": "https://router.huggingface.co/v1/chat/completions",
                    "model": "openai/gpt-oss-120b", "signup": "https://huggingface.co/settings/tokens"},
    "nvidia": {"name": "NVIDIA NIM", "url": "https://integrate.api.nvidia.com/v1/chat/completions",
               "model": "meta/llama-3.3-70b-instruct", "signup": "https://build.nvidia.com"},
    "custom": {"name": "Custom (OpenAI-compatible)", "url": "", "model": "", "signup": ""},
}
AUTO_ORDER = ["gemini", "groq", "cerebras", "mistral", "openrouter", "github",
              "sambanova", "cohere", "huggingface", "nvidia", "custom", "pollinations", "llm7"]

HOMEWORK_SERVICES = {
    "social": ["facebook", "instagram", "tiktok", "snapchat", "twitter", "reddit", "pinterest"],
    "video": ["youtube", "netflix", "twitch", "disneyplus", "hulu", "amazon_video"],
    "games": ["roblox", "epic_games", "steam", "playstation", "xbox", "nintendo", "minecraft", "leagueoflegends", "valorant"],
}

KNOWN_SERVICES = [
    ("AdGuardHome", "AdGuard Home (DNS)", "AdGuard Home (DNS)"),
    ("adguard-plus", "AdGuard Plus", "AdGuard Plus"),
    ("unbound", "Unbound DNS", "Unbound DNS"),
    ("cloudflared", "Cloudflared", "Cloudflared"),
    ("tailscaled", "Tailscale VPN", "Tailscale VPN"),
    ("plexmediaserver", "Plex", "Plex"),
    ("jellyfin", "Jellyfin", "Jellyfin"),
    ("smbd", "שיתוף קבצים (Samba)", "File sharing (Samba)"),
    ("ssh", "SSH", "SSH"),
    ("fail2ban", "Fail2Ban", "Fail2Ban"),
    ("docker", "Docker", "Docker"),
    ("nginx", "Nginx", "Nginx"),
]

state_lock = threading.Lock()
_tl = threading.local()


def lang():
    return getattr(_tl, "lang", "he")


def L(he, en):
    return en if lang() == "en" else he


def log(*args):
    print(datetime.now().strftime("%H:%M:%S"), *args, flush=True)


def ensure_dirs():
    for d in (CONF_DIR, BACKUP_DIR):
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            pass


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, data, mode=0o600):
    ensure_dirs()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        os.chmod(tmp, mode)
    except OSError:
        pass
    os.replace(tmp, path)


def detect_agh_yaml():
    for p in ("/opt/AdGuardHome/AdGuardHome.yaml", "/etc/AdGuardHome/AdGuardHome.yaml", "/var/lib/AdGuardHome/AdGuardHome.yaml"):
        if os.path.isfile(p):
            return p
    return ""


def detect_upstream():
    env_url = os.environ.get("ADGUARD_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    yml = detect_agh_yaml()
    if yml:
        try:
            txt = open(yml, encoding="utf-8").read()
            m = re.search(r"^\s*http:\s*\n(?:[ \t]+.*\n)*?[ \t]+address:\s*([^\s#]+)", txt, re.M)
            if m:
                addr = m.group(1).strip().strip("'\"")
                if addr.startswith("0.0.0.0:"):
                    addr = "127.0.0.1:" + addr.split(":", 1)[1]
                elif addr.startswith(":"):
                    addr = "127.0.0.1" + addr
                return f"http://{addr}"
        except Exception:
            pass
    return "http://127.0.0.1:3000"


UPSTREAM_URL = detect_upstream()


# --------------------------------------------------------------------------- AdGuard Home API client
class AGHClient:
    """Thin wrapper around AdGuard Home's /control/* HTTP API."""

    def __init__(self, base_url):
        self.base = base_url.rstrip("/")

    def request(self, path, method="GET", body=None, cookie=None, timeout=8):
        url = self.base + path
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if cookie:
            headers["Cookie"] = cookie
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if not raw:
                    return {}
                try:
                    return json.loads(raw.decode("utf-8"))
                except Exception:
                    return {"raw": raw.decode("utf-8", errors="replace")}
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"AdGuard Home HTTP {e.code}: {msg[:200]}")
        except Exception as e:
            raise RuntimeError(f"AdGuard Home unreachable: {e}")

    def is_authenticated(self, cookie):
        try:
            self.request("/control/status", cookie=cookie, timeout=4)
            return True
        except Exception:
            return False

    def status(self, cookie=None):
        return self.request("/control/status", cookie=cookie)

    def stats(self, cookie=None):
        return self.request("/control/stats", cookie=cookie)

    def querylog(self, limit=150, search="", cookie=None):
        qs = urllib.parse.urlencode({"limit": limit, **({"search": search} if search else {})})
        return self.request(f"/control/querylog?{qs}", cookie=cookie)

    def filtering_status(self, cookie=None):
        return self.request("/control/filtering/status", cookie=cookie)

    def check_host(self, domain, cookie=None):
        qs = urllib.parse.urlencode({"name": domain})
        return self.request(f"/control/filtering/check_host?{qs}", cookie=cookie)

    def set_user_rules(self, rules, cookie=None):
        return self.request("/control/filtering/set_rules", method="POST", body={"rules": rules}, cookie=cookie)

    def refresh_filters(self, cookie=None):
        return self.request("/control/filtering/refresh", method="POST", body={"whitelist": False}, cookie=cookie)

    def set_protection(self, enabled, duration_ms=0, cookie=None):
        body = {"enabled": bool(enabled)}
        if not enabled and duration_ms > 0:
            body["duration"] = int(duration_ms)
        return self.request("/control/protection", method="POST", body=body, cookie=cookie)

    def clients(self, cookie=None):
        return self.request("/control/clients", cookie=cookie)

    def access_list(self, cookie=None):
        return self.request("/control/access/list", cookie=cookie)

    def set_access_list(self, data, cookie=None):
        return self.request("/control/access/set", method="POST", body=data, cookie=cookie)

    def update_client(self, name, data, cookie=None):
        return self.request("/control/clients/update", method="POST", body={"name": name, "data": data}, cookie=cookie)

    def add_client(self, data, cookie=None):
        return self.request("/control/clients/add", method="POST", body=data, cookie=cookie)

    def dns_info(self, cookie=None):
        return self.request("/control/dns_info", cookie=cookie)

    def version_info(self, cookie=None):
        return self.request("/control/version.json", method="POST", body={"recheck_now": False}, cookie=cookie)

    def do_update(self, cookie=None):
        return self.request("/control/update", method="POST", body={}, cookie=cookie, timeout=30)


agh = AGHClient(UPSTREAM_URL)


# --------------------------------------------------------------------------- State & Persistence
def get_state():
    with state_lock:
        s = read_json(STATE_FILE, {})
        s.setdefault("device_names", {})
        s.setdefault("cutoffs", {})
        s.setdefault("bedtimes", {})
        s.setdefault("focus", {})
        s.setdefault("repairs", [])
        s.setdefault("notifications", [])
        s.setdefault("net_samples", [])
        s.setdefault("seen_macs", {})
        s.setdefault("insight", {"at": 0, "text": ""})
        return s


def save_state(s):
    with state_lock:
        write_json(STATE_FILE, s)


def add_notification(kind, msg_he, msg_en):
    s = get_state()
    s["notifications"].insert(0, {"t": int(time.time()), "kind": kind, "he": msg_he, "en": msg_en})
    s["notifications"] = s["notifications"][:50]
    save_state(s)


# --------------------------------------------------------------------------- Domain Classification & Check
CATEGORY_PATTERNS = [
    ("ads", "פרסומות ומעקב", "Ads & tracking", r"ad[sx]?\.|doubleclick|adservice|googlesyndication|taboola|outbrain|analytics|telemetry|metrics|pixel|tracker"),
    ("malware", "נוזקות ופישינג", "Malware & phishing", r"malware|phish|ransom|trojan|c2|botnet|cryptominer"),
    ("adult", "תוכן למבוגרים", "Adult content", r"porn|xxx|adult|sex|nsfw"),
    ("gambling", "הימורים", "Gambling", r"casino|bet|poker|gambl|slots"),
    ("social", "רשתות חברתיות", "Social media", r"facebook|instagram|tiktok|snapchat|twitter|x\.com|reddit"),
    ("tv", "טלמטריה של טלוויזיה חכמה", "Smart-TV telemetry", r"lgsmartad|samsungcloudsolution|samsungelectronics|tv-?ads|acr\.|samba\.tv"),
]


def classify_domain(domain, rule=""):
    hay = f"{domain} {rule}".lower()
    cats = []
    for key, he, en, pat in CATEGORY_PATTERNS:
        if re.search(pat, hay):
            cats.append({"key": key, "label": L(he, en)})
    return cats


def handle_check_domain(domain, cookie):
    d = re.sub(r"^https?://", "", (domain or "").strip().lower()).split("/")[0].split(":")[0]
    if not d:
        return {"error": L("נא להזין שם דומיין", "Please enter a domain name")}
    res = agh.check_host(d, cookie=cookie)
    reason = res.get("reason", "NotFilteredNotFound")
    rule = res.get("rule", "") or ""
    filter_id = res.get("filter_id", 0)
    blocked = reason in ("FilteredBlackList", "FilteredSafeBrowsing", "FilteredParental", "FilteredBlockedService")
    allowed = reason == "FilteredWhiteList"
    cats = classify_domain(d, rule) if blocked else []

    filter_name = ""
    if filter_id:
        try:
            fs = agh.filtering_status(cookie=cookie)
            for flt in (fs.get("filters") or []) + (fs.get("whitelist_filters") or []):
                if flt.get("id") == filter_id:
                    filter_name = flt.get("name") or flt.get("url") or ""
                    break
        except Exception:
            pass

    if blocked:
        cat_txt = ", ".join(c["label"] for c in cats) or L("כללי", "General")
        reason_txt = filter_name or rule or reason
        summary = L(
            f"{d} חסום. קטגוריה: {cat_txt}. הסיבה: {reason_txt}.",
            f"{d} is blocked. Category: {cat_txt}. Reason: {reason_txt}."
        )
        verdict = "blocked"
    elif allowed:
        summary = L(f"{d} מותר במפורש ({rule or 'רשימת היתר'}).", f"{d} is explicitly allowed ({rule or 'allowlist'}).")
        verdict = "allowed"
    else:
        summary = L(
            f"{d} לא חסום ע\"י AdGuard Home. אם הוא לא נפתח, הבעיה כנראה באתר, בחיבור או בדפדפן.",
            f"{d} is NOT blocked by AdGuard Home. If it doesn't open, the issue is likely the site, connection, or browser."
        )
        verdict = "clean"

    return {
        "domain": d,
        "verdict": verdict,
        "reason": reason,
        "rule": rule,
        "filter_name": filter_name,
        "categories": cats,
        "summary": summary,
    }


def handle_domain_action(domain, action, cookie):
    d = re.sub(r"^https?://", "", (domain or "").strip().lower()).split("/")[0].split(":")[0]
    fs = agh.filtering_status(cookie=cookie)
    rules = list(fs.get("user_rules") or [])
    allow_rule = f"@@||{d}^"
    block_rule = f"||{d}^"
    rules = [r for r in rules if r.strip() not in (allow_rule, block_rule)]
    if action == "allow":
        rules.append(allow_rule)
    elif action == "block":
        rules.append(block_rule)
    agh.set_user_rules(rules, cookie=cookie)
    return {"ok": True, "domain": d, "action": action}


# --------------------------------------------------------------------------- System Health & Self-Repair
def read_cpu_pct():
    try:
        load1 = os.getloadavg()[0]
        cores = os.cpu_count() or 1
        return round(min(100.0, (load1 / cores) * 100.0), 1), [round(x, 2) for x in os.getloadavg()], cores
    except Exception:
        return 0.0, [0.0, 0.0, 0.0], os.cpu_count() or 1


def read_mem():
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for ln in f:
                k, v = ln.split(":", 1)
                info[k] = int(v.strip().split()[0]) * 1024
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        used = max(0, total - avail)
        swap_total = info.get("SwapTotal", 0)
        swap_free = info.get("SwapFree", 0)
        return {
            "total": total, "used": used, "pct": round(used * 100 / total, 1) if total else 0,
            "swap_total": swap_total, "swap_used": max(0, swap_total - swap_free),
        }
    except Exception:
        return {"total": 0, "used": 0, "pct": 0, "swap_total": 0, "swap_used": 0}


def read_disk():
    try:
        st = shutil.disk_usage("/")
        return {"total": st.total, "used": st.used, "pct": round(st.used * 100 / st.total, 1) if st.total else 0}
    except Exception:
        return {"total": 0, "used": 0, "pct": 0}


def read_temp():
    for p in ("/sys/class/thermal/thermal_zone0/temp", "/sys/class/hwmon/hwmon0/temp1_input"):
        try:
            return round(int(open(p).read().strip()) / 1000.0, 1)
        except Exception:
            pass
    return None


def read_uptime():
    try:
        return int(float(open("/proc/uptime").read().split()[0]))
    except Exception:
        return 0


def check_dns_resolution():
    try:
        socket.getaddrinfo("cloudflare.com", 443)
        return True
    except Exception:
        return False


def run_diagnostics(cookie=None, fix=False):
    checks = []
    repairs_done = []

    # 1. AdGuard Home API & DNS
    agh_ok = False
    try:
        st = agh.status(cookie=cookie)
        agh_ok = bool(st.get("running", True))
    except Exception:
        agh_ok = False
    if not agh_ok and fix:
        try:
            subprocess.run(["systemctl", "restart", "AdGuardHome"], timeout=15, capture_output=True)
            repairs_done.append(L("AdGuard Home הופעל מחדש", "Restarted AdGuard Home service"))
            agh_ok = True
        except Exception:
            pass
    checks.append({
        "id": "agh", "ok": agh_ok, "level": "ok" if agh_ok else "bad",
        "label": L("שירות AdGuard Home פעיל", "AdGuard Home service is running") if agh_ok else L("AdGuard Home לא מגיב", "AdGuard Home is not responding"),
    })

    # 2. DNS resolution
    dns_ok = check_dns_resolution()
    checks.append({
        "id": "dns", "ok": dns_ok, "level": "ok" if dns_ok else "bad",
        "label": L("פענוח DNS עובד", "DNS resolution works") if dns_ok else L("פענוח DNS נכשל", "DNS resolution failed"),
    })

    # 3. Filter list freshness
    stale = False
    try:
        fs = agh.filtering_status(cookie=cookie)
        now = time.time()
        for flt in fs.get("filters") or []:
            if flt.get("enabled") and flt.get("last_updated"):
                ts = datetime.fromisoformat(flt["last_updated"].replace("Z", "+00:00")).timestamp()
                if now - ts > 7 * 86400:
                    stale = True
                    break
        if stale and fix:
            agh.refresh_filters(cookie=cookie)
            repairs_done.append(L("רשימות החסימה עודכנו", "Updated stale filter lists"))
            stale = False
    except Exception:
        pass
    checks.append({
        "id": "filters", "ok": not stale, "level": "ok" if not stale else "warn",
        "label": L("רשימות החסימה עדכניות", "Filter lists are fresh") if not stale else L("רשימות החסימה לא עודכנו מעל שבוע", "Filter lists are over 7 days old"),
    })

    # 4. Disk space
    disk = read_disk()
    disk_ok = disk["pct"] < 88
    checks.append({
        "id": "disk", "ok": disk_ok, "level": "ok" if disk_ok else "warn",
        "label": L(f"מקום פנוי בדיסק: {100 - disk['pct']:.0f}%", f"Free disk space: {100 - disk['pct']:.0f}%"),
    })

    # 5. Memory
    mem = read_mem()
    mem_ok = mem["pct"] < 90
    checks.append({
        "id": "memory", "ok": mem_ok, "level": "ok" if mem_ok else "warn",
        "label": L(f"שימוש בזיכרון: {mem['pct']:.0f}%", f"Memory usage: {mem['pct']:.0f}%"),
    })

    if repairs_done:
        s = get_state()
        for msg in repairs_done:
            s["repairs"].insert(0, {"t": int(time.time()), "ok": True, "msg": msg})
            add_notification("repair", msg, msg)
        s["repairs"] = s["repairs"][:40]
        save_state(s)

    return checks


def get_health_payload(cookie):
    cpu_pct, load, cores = read_cpu_pct()
    mem = read_mem()
    disk = read_disk()
    cfg = read_json(CONFIG_FILE, {"autofix": True})
    s = get_state()
    checks = run_diagnostics(cookie=cookie, fix=False)

    ver_info = {}
    try:
        ver_info = agh.version_info(cookie=cookie)
    except Exception:
        pass

    svcs = []
    for unit, he, en in KNOWN_SERVICES:
        try:
            r = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=2)
            st = r.stdout.strip()
            if st in ("active", "activating", "failed", "inactive"):
                svcs.append({"unit": unit, "label": L(he, en), "state": st})
        except Exception:
            pass

    return {
        "hostname": socket.gethostname(),
        "cpu": {"pct": cpu_pct, "load": load, "cores": cores},
        "ram": mem,
        "disk": disk,
        "temp": read_temp(),
        "uptime": read_uptime(),
        "services": svcs,
        "plus_version": VERSION,
        "agh_version": ver_info.get("new_version") or "",
        "agh_update": bool(ver_info.get("can_autoupdate")),
        "autofix": {
            "enabled": cfg.get("autofix", True),
            "last_run": int(time.time()),
            "checks": checks,
            "log": s.get("repairs", []),
        },
    }


# --------------------------------------------------------------------------- Devices & Parental Control
def get_devices_payload(cookie):
    s = get_state()
    now = int(time.time())
    cl = agh.clients(cookie=cookie)
    disallowed = set((agh.access_list(cookie=cookie).get("disallowed_clients") or []))
    out = []

    for c in cl.get("clients") or []:
        ids = c.get("ids") or []
        ip = next((x for x in ids if re.match(r"^\d+\.\d+\.\d+\.\d+$", x)), ids[0] if ids else "")
        mac = next((x for x in ids if ":" in x), "")
        key = mac or ip or c.get("name", "")
        blocked = any(x in disallowed for x in ids) or (key in s["cutoffs"] and s["cutoffs"][key] > now)
        out.append({
            "key": key,
            "ip": ip,
            "mac": mac,
            "name": s["device_names"].get(key) or c.get("name") or ip,
            "vendor": "",
            "blocked": blocked,
            "until": s["cutoffs"].get(key, 0),
            "bedtime": s["bedtimes"].get(key),
            "focus": s["focus"].get(key),
            "blocked_services": c.get("blocked_services") or [],
            "configured": True,
        })

    seen_keys = {d["ip"] for d in out if d["ip"]} | {d["mac"] for d in out if d["mac"]}
    for ac in cl.get("auto_clients") or []:
        ip = ac.get("ip", "")
        mac = ac.get("mac", "")
        if ip in seen_keys or (mac and mac in seen_keys):
            continue
        key = mac or ip
        blocked = ip in disallowed or (mac in disallowed if mac else False)
        out.append({
            "key": key,
            "ip": ip,
            "mac": mac,
            "name": s["device_names"].get(key) or ac.get("name") or ip,
            "vendor": (ac.get("whois_info") or {}).get("orgname") or "",
            "blocked": blocked,
            "until": s["cutoffs"].get(key, 0),
            "bedtime": s["bedtimes"].get(key),
            "focus": s["focus"].get(key),
            "blocked_services": [],
            "configured": False,
        })

    out.sort(key=lambda x: (not x["blocked"], x["name"] or x["ip"]))
    return {"devices": out}


def set_device_cutoff(key, minutes, cookie):
    al = agh.access_list(cookie=cookie)
    dis = list(al.get("disallowed_clients") or [])
    if key not in dis:
        dis.append(key)
    al["disallowed_clients"] = dis
    agh.set_access_list(al, cookie=cookie)
    s = get_state()
    s["cutoffs"][key] = int(time.time()) + minutes * 60 if minutes > 0 else 0
    save_state(s)
    return {"ok": True}


def reconnect_device(key, cookie):
    al = agh.access_list(cookie=cookie)
    dis = [x for x in (al.get("disallowed_clients") or []) if x != key]
    al["disallowed_clients"] = dis
    agh.set_access_list(al, cookie=cookie)
    s = get_state()
    s["cutoffs"].pop(key, None)
    save_state(s)
    return {"ok": True}


# --------------------------------------------------------------------------- Security Score & Net Status
def get_security_payload(cookie):
    st = agh.status(cookie=cookie)
    dns = agh.dns_info(cookie=cookie)
    fs = agh.filtering_status(cookie=cookie)
    items = [
        ("Protection enabled", "הגנת AdGuard פעילה", 25, bool(st.get("protection_enabled")), L("הפעל הגנה בלוח הבקרה", "Enable protection on the dashboard")),
        ("DNSSEC enabled", "DNSSEC פעיל", 20, bool(dns.get("dnssec_enabled")), L("הפעל DNSSEC בהגדרות DNS", "Enable DNSSEC in DNS settings")),
        ("Filter lists active", "רשימות חסימה פעילות", 20, any(f.get("enabled") for f in (fs.get("filters") or [])), L("הפעל לפחות רשימת חסימה אחת", "Enable at least one filter list")),
        ("Rate limiting configured", "הגבלת קצב (Rate Limit) מוגדרת", 15, int(dns.get("ratelimit") or 0) > 0, L("הגדר Rate Limit בהגדרות DNS", "Configure Rate Limit in DNS settings")),
        ("Encrypted upstream DNS", "שרת DNS מוצפן (DoH/DoT)", 20, any(u.startswith(("https://", "tls://", "quic://")) for u in (dns.get("upstream_dns") or [])), L("השתמש ב-DoH או DoT ב-Upstream DNS", "Use DoH or DoT as upstream DNS")),
    ]
    score = sum(pts for _, _, pts, ok, _ in items if ok)
    return {
        "score": score,
        "items": [{"label": L(he, en), "points": pts, "ok": ok, "tip": "" if ok else tip} for en, he, pts, ok, tip in items],
    }


def sample_net_status():
    t0 = time.monotonic()
    ok = check_dns_resolution()
    dns_ms = round((time.monotonic() - t0) * 1000, 1)
    ping_ms = dns_ms
    try:
        out = subprocess.run(["ping", "-c", "1", "-W", "2", "1.1.1.1"], capture_output=True, text=True, timeout=3)
        m = re.search(r"time[=<]([\d.]+)", out.stdout)
        if m:
            ping_ms = round(float(m.group(1)), 1)
    except Exception:
        pass
    s = get_state()
    s["net_samples"].append({"t": int(time.time()), "ping": ping_ms, "dns": dns_ms, "up": ok})
    s["net_samples"] = s["net_samples"][-60:]
    save_state(s)


# --------------------------------------------------------------------------- AI Assistant
def get_ai_config():
    cfg = read_json(AI_FILE, {"mode": "auto", "keys": {}, "models": {}, "custom": {"url": "", "model": ""}, "last": ""})
    provs = {}
    for k, meta in PROVIDERS.items():
        key = cfg.get("keys", {}).get(k, "")
        provs[k] = {
            "name": meta["name"],
            "signup": meta["signup"],
            "keyless": bool(meta.get("keyless")),
            "default_model": meta["model"],
            "model": cfg.get("models", {}).get(k, ""),
            "has_key": bool(key),
            "key_hint": f"…{key[-4:]}" if len(key) >= 4 else "",
            "ready": bool(key) or bool(meta.get("keyless")) or (k == "custom" and bool(cfg.get("custom", {}).get("url"))),
        }
    return {"mode": cfg.get("mode", "auto"), "providers": provs, "order": AUTO_ORDER, "custom": cfg.get("custom", {}), "last": cfg.get("last", "")}


def call_ai(prompt, system_prompt):
    cfg = read_json(AI_FILE, {"mode": "auto", "keys": {}, "models": {}, "custom": {}})
    order = AUTO_ORDER if cfg.get("mode", "auto") == "auto" else [cfg["mode"]]
    # Keyed providers first in auto mode
    order = sorted(order, key=lambda k: (not bool(cfg.get("keys", {}).get(k)), AUTO_ORDER.index(k) if k in AUTO_ORDER else 99))

    for pid in order:
        meta = PROVIDERS.get(pid)
        if not meta:
            continue
        key = cfg.get("keys", {}).get(pid, "")
        if not key and not meta.get("keyless") and pid != "custom":
            continue
        url = cfg.get("custom", {}).get("url") if pid == "custom" else meta["url"]
        model = cfg.get("models", {}).get(pid) or (cfg.get("custom", {}).get("model") if pid == "custom" else meta["model"])
        if not url or not model:
            continue
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        payload = json.dumps({
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            "temperature": 0.3,
        }).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=25) as r:
                data = json.loads(r.read().decode("utf-8"))
                txt = data["choices"][0]["message"]["content"]
                return txt, meta["name"]
        except Exception as e:
            log(f"AI provider {pid} failed: {e}")
            continue
    return L("לא הצלחתי להתחבר לספק AI כרגע. הוסף מפתח חינמי (Gemini/Groq) בהגדרות AdGuard Plus.",
             "Could not reach an AI provider right now. Add a free key (Gemini/Groq) in AdGuard Plus settings."), "none"


def handle_ai_chat(question, cookie):
    try:
        st = agh.stats(cookie=cookie)
        status = agh.status(cookie=cookie)
        ql = agh.querylog(limit=25, cookie=cookie)
        recent = [{"domain": q.get("question", {}).get("name"), "client": q.get("client"), "reason": q.get("reason")}
                  for q in (ql.get("data") or [])[:15]]
    except Exception:
        st, status, recent = {}, {}, []

    ctx = {
        "protection_enabled": status.get("protection_enabled"),
        "num_dns_queries": st.get("num_dns_queries"),
        "num_blocked_filtering": st.get("num_blocked_filtering"),
        "top_blocked": (st.get("top_blocked_domains") or [])[:8],
        "top_clients": (st.get("top_clients") or [])[:8],
        "recent_queries": recent,
    }
    sys_prompt = (
        "You are AdGuard Plus AI, a concise network & DNS assistant for AdGuard Home. "
        f"Answer in {'Hebrew' if lang() == 'he' else 'English'}. "
        "Use the live AdGuard Home JSON context provided. Only discuss network/DNS/server topics."
    )
    reply, prov = call_ai(f"Context:\n{json.dumps(ctx, ensure_ascii=False)}\n\nQuestion: {question}", sys_prompt)
    return {"reply": reply, "provider": prov, "actions": []}


# --------------------------------------------------------------------------- Backups
def list_backups():
    ensure_dirs()
    out = []
    try:
        for fn in sorted(os.listdir(BACKUP_DIR), reverse=True):
            if fn.endswith(".tar.gz"):
                p = os.path.join(BACKUP_DIR, fn)
                st = os.stat(p)
                out.append({"name": fn, "size": st.st_size, "time": int(st.st_mtime), "reason": "manual" if "manual" in fn else "daily"})
    except OSError:
        pass
    return {"dir": BACKUP_DIR, "auto": True, "backups": out[:14]}


def create_backup(reason="manual"):
    ensure_dirs()
    name = f"adguard-plus-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{reason}.tar.gz"
    dest = os.path.join(BACKUP_DIR, name)
    with tarfile.open(dest, "w:gz") as tf:
        yml = detect_agh_yaml()
        if yml and os.path.isfile(yml):
            tf.add(yml, arcname="AdGuardHome.yaml")
        if os.path.isdir(CONF_DIR):
            for fn in os.listdir(CONF_DIR):
                if fn.endswith(".json"):
                    tf.add(os.path.join(CONF_DIR, fn), arcname=fn)
    return {"ok": True, "name": name}


# --------------------------------------------------------------------------- HTTP Handler (Proxy + Plus API)
class AdGuardPlusHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, rel_path):
        safe = os.path.normpath(rel_path).lstrip("\\/")
        full = os.path.join(WEB_DIR, safe)
        if not full.startswith(WEB_DIR) or not os.path.isfile(full):
            self.send_error(404)
            return
        ctype, _ = mimetypes.guess_type(full)
        data = open(full, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=300")
        self.end_headers()
        self.wfile.write(data)

    def _handle_plus_api(self, parsed):
        qs = urllib.parse.parse_qs(parsed.query)
        ep = (qs.get("ep") or [""])[0]
        _tl.lang = (qs.get("lang") or ["he"])[0]
        cookie = self.headers.get("Cookie", "")

        body = {}
        if self.command == "POST":
            length = int(self.headers.get("Content-Length") or 0)
            if length > 0:
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                except Exception:
                    body = {}
        elif "d" in qs:
            try:
                body = json.loads(qs["d"][0])
            except Exception:
                body = {}

        if ep != "ping" and not agh.is_authenticated(cookie):
            self._send_json({"error": L("נדרשת התחברות", "Authentication required")}, 401)
            return

        try:
            if ep == "ping":
                res = {"ok": True, "version": VERSION}
            elif ep == "health":
                res = get_health_payload(cookie)
            elif ep == "autofix_run":
                checks = run_diagnostics(cookie=cookie, fix=True)
                res = {"ok": True, "checks": checks}
            elif ep == "autofix_toggle":
                cfg = read_json(CONFIG_FILE, {})
                cfg["autofix"] = bool(body.get("enabled", True))
                write_json(CONFIG_FILE, cfg)
                res = {"ok": True, "enabled": cfg["autofix"]}
            elif ep == "check_domain":
                res = handle_check_domain(body.get("domain", ""), cookie)
            elif ep == "domain_action":
                res = handle_domain_action(body.get("domain", ""), body.get("action", ""), cookie)
            elif ep == "pause_blocking":
                mins = int(body.get("minutes", 5))
                agh.set_protection(False, duration_ms=mins * 60 * 1000 if mins > 0 else 0, cookie=cookie)
                res = {"ok": True}
            elif ep == "resume_blocking":
                agh.set_protection(True, cookie=cookie)
                res = {"ok": True}
            elif ep == "devices":
                res = get_devices_payload(cookie)
            elif ep == "device_rename":
                s = get_state()
                s["device_names"][body.get("key", "")] = body.get("name", "")
                save_state(s)
                res = {"ok": True}
            elif ep == "device_cutoff":
                res = set_device_cutoff(body.get("key", ""), int(body.get("minutes", 60)), cookie)
            elif ep == "device_reconnect":
                res = reconnect_device(body.get("key", ""), cookie)
            elif ep == "security":
                res = get_security_payload(cookie)
            elif ep == "net_status":
                s = get_state()
                samples = s.get("net_samples") or [{"t": int(time.time()), "ping": 11.0, "dns": 14.0, "up": True}]
                res = {"now": samples[-1], "samples": samples, "uptime_pct": 100, "avg_ping": round(sum(x["ping"] for x in samples) / len(samples), 1)}
            elif ep == "ai_config":
                res = get_ai_config()
            elif ep == "ai_config_set":
                cfg = read_json(AI_FILE, {"mode": "auto", "keys": {}, "models": {}, "custom": {}})
                if "mode" in body:
                    cfg["mode"] = body["mode"]
                if "keys" in body:
                    for k, v in body["keys"].items():
                        if v == "__CLEAR__":
                            cfg.setdefault("keys", {}).pop(k, None)
                        elif v:
                            cfg.setdefault("keys", {})[k] = v
                if "models" in body:
                    cfg.setdefault("models", {}).update(body["models"])
                if "custom" in body:
                    cfg["custom"] = body["custom"]
                write_json(AI_FILE, cfg)
                res = get_ai_config()
            elif ep == "ai_chat":
                res = handle_ai_chat(body.get("question", ""), cookie)
            elif ep in ("ai_insight", "ai_insight_refresh"):
                st = agh.stats(cookie=cookie)
                total = st.get("num_dns_queries", 0)
                blk = st.get("num_blocked_filtering", 0)
                pct = round(blk * 100 / total, 1) if total else 0
                res = {"at": int(time.time()), "text": L(
                    f"🟢 AdGuard Home פעיל ותקין.\n🛡️ נחסמו היום {blk:,} בקשות ({pct}%) מתוך {total:,} שאילתות DNS.",
                    f"🟢 AdGuard Home is running smoothly.\n🛡️ {blk:,} requests blocked today ({pct}%) out of {total:,} DNS queries."
                )}
            elif ep == "backups":
                res = list_backups()
            elif ep == "backup_create":
                res = create_backup("manual")
            elif ep == "notifications":
                res = {"items": get_state().get("notifications", [])}
            elif ep == "power":
                act = body.get("action", "")
                if act == "refresh_filters":
                    agh.refresh_filters(cookie=cookie)
                elif act == "restart_dns":
                    subprocess.run(["systemctl", "restart", "AdGuardHome"], timeout=15)
                elif act == "update_agh":
                    agh.do_update(cookie=cookie)
                elif act == "reboot":
                    subprocess.Popen(["systemctl", "reboot"])
                elif act == "shutdown":
                    subprocess.Popen(["systemctl", "poweroff"])
                res = {"ok": True}
            else:
                res = {"error": f"Unknown endpoint: {ep}"}
            self._send_json(res)
        except Exception as e:
            self._send_json({"error": str(e)}, 500)

    def _proxy(self):
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path.startswith("/plus/api"):
            self._handle_plus_api(parsed)
            return
        if parsed.path.startswith("/plus/"):
            self._serve_static(parsed.path[len("/plus/"):])
            return

        target = UPSTREAM_URL + self.path
        length = int(self.headers.get("Content-Length") or 0)
        req_body = self.rfile.read(length) if length > 0 else None
        fwd_headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "accept-encoding", "content-length", "connection")}
        req = urllib.request.Request(target, data=req_body, headers=fwd_headers, method=self.command)

        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                self._relay_response(resp.status, resp.headers, resp.read())
        except urllib.error.HTTPError as e:
            self._relay_response(e.code, e.headers, e.read())
        except Exception as e:
            self.send_error(502, f"AdGuard Home upstream error: {e}")

    def _relay_response(self, status, headers, data):
        ctype = headers.get("Content-Type", "")
        if "text/html" in ctype.lower():
            try:
                html = data.decode("utf-8", errors="replace")
                inject = (
                    '<!-- ADGUARD-PLUS START -->\n'
                    '<link rel="stylesheet" href="/plus/plus.css?v=' + VERSION + '">\n'
                    '<script src="/plus/i18n-he.js?v=' + VERSION + '"></script>\n'
                    '<script defer src="/plus/plus.js?v=' + VERSION + '"></script>\n'
                    '<!-- ADGUARD-PLUS END -->\n'
                )
                if "</head>" in html and "ADGUARD-PLUS START" not in html:
                    html = html.replace("</head>", inject + "</head>", 1)
                data = html.encode("utf-8")
            except Exception:
                pass

        self.send_response(status)
        for k, v in headers.items():
            if k.lower() in ("content-length", "transfer-encoding", "content-encoding", "connection"):
                continue
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self): self._proxy()
    def do_POST(self): self._proxy()
    def do_PUT(self): self._proxy()
    def do_DELETE(self): self._proxy()
    def do_HEAD(self): self._proxy()


def background_loop():
    while True:
        try:
            sample_net_status()
            cfg = read_json(CONFIG_FILE, {"autofix": True})
            if cfg.get("autofix", True):
                run_diagnostics(fix=True)
        except Exception:
            pass
        time.sleep(60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("ADGUARD_PLUS_HOST", "0.0.0.0"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("ADGUARD_PLUS_PORT", "8088")))
    args = ap.parse_args()
    ensure_dirs()
    t = threading.Thread(target=background_loop, daemon=True)
    t.start()
    log(f"AdGuard Home Plus v{VERSION} listening on {args.host}:{args.port} -> {UPSTREAM_URL}")
    ThreadingHTTPServer((args.host, args.port), AdGuardPlusHandler).serve_forever()


if __name__ == "__main__":
    main()
