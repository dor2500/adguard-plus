# AdGuard Home Plus

**A modern dark/light theme, AI assistant, self-repair, and full Hebrew (RTL) translation for the AdGuard Home web interface.**

[עברית](README.he.md) · [Install](#install) · [Features](#features) · [AI providers](#ai-assistant-providers) · [Development](#development)

![Dashboard (Hebrew, dark)](docs/screenshots/dashboard-he.png)

AdGuard Home Plus sits transparently in front of the stock AdGuard Home web interface via a lightweight zero-dependency Python reverse proxy. Nothing about how AdGuard Home filters DNS changes, your login stays the same, and AdGuard Home auto-updates never overwrite it.

## Features

- 🎨 **Modern theme**: dark and light modes, Heebo typography, glassmorphic header, rounded cards, gradient stat tiles, and a mobile-friendly layout.
- 🌐 **Hebrew or English**: full right-to-left (RTL) Hebrew translation of the AdGuard Home interface, switchable in one click.
- 🤖 **AI assistant**: ask *"why doesn't this site load?"*, *"which device is most active today?"*, or *"anything suspicious today?"*. Inspects live AdGuard Home stats, query log, and filter lists before answering.
- 🩺 **Diagnostics & self-repair**: monitors AdGuard Home status, DNS resolution, filter list freshness, disk space, and memory, and safely restarts stopped services or refreshes stale filter lists.
- 🔍 **Why is it blocked?**: queries AdGuard Home's native `/control/filtering/check_host` endpoint, identifies the category (Ads & tracking, Malware, Smart-TV telemetry, Social, etc.) and exact filter/rule, and lets you allow or block in one click.
- 📱 **Home devices**: lists all configured & auto-discovered clients with vendor info, one-click cut-off (via AdGuard Home access list), and homework/focus status.
- 🛡️ **Security score (0–100)**: evaluates protection status, DNSSEC, active filter lists, rate limiting, and encrypted upstream DNS (DoH/DoT).
- 💾 **Automatic backups**: backs up `AdGuardHome.yaml` and all AdGuard Plus configs to `/var/backups/adguard-plus`.
- ⌨️ **Quick search (`Ctrl+K`)**: jump to any tool, check a domain, or ask the AI from one command palette.
- ⏻ **Power menu**: refresh filter lists, restart AdGuard Home, trigger AdGuard Home updates, or reboot the server.

| AI assistant | Server health & self-repair | Why is it blocked? |
|---|---|---|
| ![AI assistant](docs/screenshots/ai-en.png) | ![Server health](docs/screenshots/health-en.png) | ![Domain check](docs/screenshots/check-en.png) |

| Home devices | Settings | Command palette (`Ctrl+K`) |
|---|---|---|
| ![Devices](docs/screenshots/devices-en.png) | ![Settings](docs/screenshots/settings-en.png) | ![Palette](docs/screenshots/palette-en.png) |

| Light theme (English) | Hebrew (dark) — AI | Mobile (Hebrew) |
|---|---|---|
| ![Dashboard light](docs/screenshots/dashboard-en-light.png) | ![AI Hebrew](docs/screenshots/ai-he.png) | ![Mobile](docs/screenshots/mobile-dashboard-he.png) |

*All screenshots use demo data.*

## Install

Requirements: **AdGuard Home** on Linux with systemd, `python3` (3.8+), and `curl`.

```bash
curl -fsSL https://raw.githubusercontent.com/dor2500/adguard-plus/main/install.sh | sudo bash
```

Or from a local clone:

```bash
git clone https://github.com/dor2500/adguard-plus.git
cd adguard-plus && sudo ./install.sh
```

Then open `http://<your-server>:8088/` and log in with your AdGuard Home credentials.

Installer options:

| Option | Effect |
|---|---|
| `--port PORT` | Port for AdGuard Home Plus proxy (default: `8088`) |
| `--upstream URL` | AdGuard Home HTTP URL (auto-detected from `AdGuardHome.yaml` if omitted) |
| `--no-fonts` | Skip downloading Heebo web fonts |

**Uninstall:**

```bash
sudo /opt/adguard-plus/uninstall.sh          # keeps settings in /etc/adguard-plus
sudo /opt/adguard-plus/uninstall.sh --purge  # removes settings and AI keys too
```

## AI assistant providers

Works right after install with **keyless** providers (`LLM7`, `Pollinations`), or add a free API key for **Google Gemini**, **Groq**, **Cerebras**, **Mistral**, **OpenRouter**, **GitHub Models**, **SambaNova**, **Cohere**, **Hugging Face**, **NVIDIA NIM**, or any **Custom OpenAI-compatible** endpoint (e.g. Ollama / LM Studio).

## Development

The `demo/` folder includes a self-contained demo server and screenshot generator:

```bash
python demo/demo_server.py       # http://127.0.0.1:8799/
python demo/screenshots.py       # generates docs/screenshots/*.png via headless Chrome
```

## License

MIT. Independent project, not affiliated with AdGuard Software Limited.

## תנאי שימוש ופרטיות | Terms and Privacy

[תנאי שימוש | Terms of Use](TERMS.md) · [מדיניות פרטיות | Privacy Policy](PRIVACY.md)
