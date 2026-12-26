#!/usr/bin/env bash
# Installs ReportIntel on a fresh Ubuntu or Debian server, or in Ubuntu on Windows (WSL) with Docker Desktop. Asks for your values, starts everything and checks it.
#   curl -fsSL <address of this file> -o install.sh && bash install.sh
# Running it again updates the program and keeps configuration, database and wallets.
set -euo pipefail
repo="${RI_REPO:-https://github.com/Newapexai/apex-ai}"; branch="${RI_BRANCH:-claude/jolly-fermat-o2501g}"; dir="${RI_DIR:-/opt/reportintel}"
say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
[ "$(id -u)" = 0 ] || { echo "Please run this as root:  sudo bash install.sh"; exit 1; }
command -v apt-get >/dev/null || { echo "This script knows only Ubuntu and Debian."; exit 1; }

say "1/5 Programs"
apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl python3 ca-certificates >/dev/null
if ! docker compose version >/dev/null 2>&1 && grep -qi microsoft /proc/version; then
  echo "This is Windows. Start Docker Desktop, switch on Settings > Resources > WSL integration > Ubuntu, and run this script again."; exit 1
fi
if ! docker compose version >/dev/null 2>&1; then curl -fsSL https://get.docker.com -o /tmp/get-docker.sh && sh /tmp/get-docker.sh >/dev/null; fi
if [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 3500 ] && [ -z "$(swapon --noheadings)" ]; then
  echo "Little memory: adding a 4 GB swap file."; fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q /swapfile /etc/fstab || echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

say "2/5 ReportIntel"
if [ -d "$dir/.git" ]; then git -C "$dir" pull --ff-only -q; else git clone -q --depth 1 -b "$branch" "$repo" "$dir"; fi
cd "$dir/reportintel"

say "3/5 Your values"
if [ -f .env ]; then echo "The configuration exists and stays as it is."; else python3 scripts/setup.py; fi

domain="$(sed -n 's/^RI_DOMAIN=//p' .env)"
while [ "$domain" != http://localhost ]; do
  mine=" $(hostname -I) $(curl -4 -fsS -m 10 https://checkip.amazonaws.com 2>/dev/null || true) "
  points="$(getent ahostsv4 "$domain" | awk '{print $1; exit}' || true)"
  if [ -n "$points" ] && [[ "$mine" == *" $points "* ]]; then echo "$domain points to this server."; break; fi
  echo "$domain points to ${points:-nothing}, but this server is$(echo "$mine" | tr -s ' ' | cut -d' ' -f1-2). Correct that first, otherwise there is no https."
  read -r -p "Enter checks again, s skips: " answer; [ "$answer" != s ] || break
done

say "4/5 Building and starting (about five to ten minutes the first time)"
docker compose up -d --build --wait --wait-timeout 180

say "5/5 Checking the outside services"
docker compose exec -T api python -m reportintel check || echo "Some checks failed, see above. A refused request to a free service is no reason to worry; a failed swap is."

say "ReportIntel runs: $(sed -n 's/^RI_PUBLIC_URL=//p' .env)"
echo "Now, before anybody uses it: copy the master key to a safe place that is not this server. Without it the trading wallets are lost for ever."
echo "  grep MASTER $dir/reportintel/.env.signer"
echo "Then open your bot in Telegram and send /start."
