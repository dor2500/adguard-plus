#!/usr/bin/env bash
# AdGuard Home Plus installer — Hebrew RTL UI, modern theme, AI assistant & self-repair for AdGuard Home.
#
#   curl -fsSL https://raw.githubusercontent.com/dor2500/adguard-plus/main/install.sh | sudo bash
#
# Options:  --port PORT    port for AdGuard Home Plus proxy (default: 8088)
#           --upstream URL AdGuard Home HTTP URL (auto-detected if omitted)
#           --no-fonts     don't download the Heebo web font
set -euo pipefail

REPO="dor2500/adguard-plus"
BRANCH="main"
DEST="/opt/adguard-plus"
PORT="8088"
UPSTREAM=""
FONTS=1

while [ $# -gt 0 ]; do
  case "$1" in
    --port) PORT="${2:?missing port}"; shift 2 ;;
    --upstream) UPSTREAM="${2:?missing url}"; shift 2 ;;
    --no-fonts) FONTS=0; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) shift ;;
  esac
done

c_ok=$'\e[32m'; c_err=$'\e[31m'; c_dim=$'\e[2m'; c_off=$'\e[0m'
say() { echo "${c_ok}==>${c_off} $*"; }
die() { echo "${c_err}error:${c_off} $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run as root (sudo)"
command -v python3 >/dev/null || die "python3 is required (apt install python3)"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || die "python3 3.8 or newer is required"
command -v curl >/dev/null || die "curl is required (apt install curl)"
command -v systemctl >/dev/null || die "systemd is required"

# Detect AdGuard Home installation
AGH_YAML=""
for p in /opt/AdGuardHome/AdGuardHome.yaml /etc/AdGuardHome/AdGuardHome.yaml /var/lib/AdGuardHome/AdGuardHome.yaml; do
  if [ -f "$p" ]; then AGH_YAML="$p"; break; fi
done
if [ -z "$AGH_YAML" ] && [ -z "$UPSTREAM" ]; then
  echo "${c_dim}  note: AdGuardHome.yaml not found in standard paths; defaulting upstream to http://127.0.0.1:3000${c_off}"
fi

# Optional: python3-cryptography for passkey signature verification
python3 -c 'import cryptography' 2>/dev/null || { command -v apt-get >/dev/null && apt-get install -y -qq python3-cryptography >/dev/null 2>&1; } \
  || echo "${c_dim}  note: python3-cryptography not installed; biometric login will be unavailable${c_off}"

# ---- Get source
SRC_DIR=""
SELF="${BASH_SOURCE[0]:-}"
if [ -n "$SELF" ] && [ -f "$(dirname "$SELF")/backend/adguard_plus.py" ]; then
  SRC_DIR="$(cd "$(dirname "$SELF")" && pwd)"
else
  TMP=$(mktemp -d)
  trap 'rm -rf "$TMP"' EXIT
  say "downloading $REPO ($BRANCH)"
  curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" | tar xz -C "$TMP"
  SRC_DIR=$(find "$TMP" -maxdepth 1 -mindepth 1 -type d | head -1)
fi
[ -f "$SRC_DIR/backend/adguard_plus.py" ] || die "source files not found"

# ---- Copy files
say "installing to $DEST"
mkdir -p "$DEST" /etc/adguard-plus /var/backups/adguard-plus
chmod 750 /etc/adguard-plus
[ -d "$DEST/web/fonts" ] && cp -a "$DEST/web/fonts" /tmp/adguard-plus-fonts.$$ || true
rm -rf "$DEST/backend" "$DEST/web" "$DEST/systemd"
cp -a "$SRC_DIR/backend" "$SRC_DIR/web" "$SRC_DIR/systemd" "$DEST/"
cp -a "$SRC_DIR/install.sh" "$SRC_DIR/uninstall.sh" "$DEST/"
[ -d /tmp/adguard-plus-fonts.$$ ] && { mkdir -p "$DEST/web/fonts"; cp -a /tmp/adguard-plus-fonts.$$/. "$DEST/web/fonts/"; rm -rf /tmp/adguard-plus-fonts.$$; }
chown -R root:root "$DEST"
chmod 755 "$DEST/install.sh" "$DEST/uninstall.sh" "$DEST/backend/adguard_plus.py"

if [ "$FONTS" = 1 ] && [ ! -s "$DEST/web/fonts/heebo-hebrew.woff2" ]; then
  say "downloading the Heebo font"
  mkdir -p "$DEST/web/fonts"
  for f in hebrew latin; do
    curl -fsSL -o "$DEST/web/fonts/heebo-$f.woff2" \
      "https://cdn.jsdelivr.net/npm/@fontsource-variable/heebo@5.2.5/files/heebo-$f-wght-normal.woff2" \
      || echo "${c_dim}  font download failed, the system font will be used${c_off}"
  done
fi

# ---- Configure systemd service
say "installing systemd service (port $PORT)"
sed "s/ADGUARD_PLUS_PORT=8088/ADGUARD_PLUS_PORT=$PORT/" "$DEST/systemd/adguard-plus.service" > /etc/systemd/system/adguard-plus.service
if [ -n "$UPSTREAM" ]; then
  sed -i "/^Environment=ADGUARD_PLUS_PORT=/a Environment=ADGUARD_URL=$UPSTREAM" /etc/systemd/system/adguard-plus.service
fi
systemctl daemon-reload
systemctl enable --now adguard-plus.service >/dev/null
systemctl restart adguard-plus.service

sleep 1
systemctl is-active --quiet adguard-plus.service || die "adguard-plus service did not start: journalctl -u adguard-plus"
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
echo
say "done! open http://${IP:-localhost}:$PORT/ and log in with your AdGuard Home credentials."
echo "    The AI assistant works right away with keyless providers; add a free key in"
echo "    'AdGuard Plus settings' for faster answers. Uninstall: sudo $DEST/uninstall.sh"
