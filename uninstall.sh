#!/usr/bin/env bash
# AdGuard Home Plus uninstaller.
# Usage:  sudo /opt/adguard-plus/uninstall.sh [--purge]
set -euo pipefail

PURGE=0
for a in "$@"; do
  [ "$a" = "--purge" ] && PURGE=1
done

[ "$(id -u)" -eq 0 ] || { echo "error: run as root (sudo)" >&2; exit 1; }

echo "==> stopping adguard-plus service"
systemctl disable --now adguard-plus.service >/dev/null 2>&1 || true
rm -f /etc/systemd/system/adguard-plus.service
systemctl daemon-reload >/dev/null 2>&1 || true

echo "==> removing /opt/adguard-plus"
rm -rf /opt/adguard-plus

if [ "$PURGE" = 1 ]; then
  echo "==> purging /etc/adguard-plus and /var/backups/adguard-plus"
  rm -rf /etc/adguard-plus /var/backups/adguard-plus
else
  echo "    settings kept in /etc/adguard-plus (use --purge to remove)"
fi

echo "==> done! AdGuard Home continues running untouched."
