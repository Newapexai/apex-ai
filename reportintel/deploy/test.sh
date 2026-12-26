#!/usr/bin/env bash
# Tests the real deployment on this machine: the built images, docker-compose.yml, Caddy with https and production settings, against
# invented outside services. Uses the ports 80, 443 and 8899, and a directory and volumes of its own that it removes at the end.
# Before: docker compose build (or docker build for both images), and the development packages in backend/.venv.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"; dir="$(mktemp -d)"; py="$root/backend/.venv/bin/python"; up=""
export COMPOSE_PROJECT_NAME=reportintel-test COMPOSE_FILE="$dir/docker-compose.yml:$dir/override.yml"
finish() { code=$?; [ $code = 0 ] || docker compose --project-directory "$dir" logs --no-color --tail 40 > "${LOGS:-/tmp}/reportintel-test.log" 2>&1 || true
  docker compose --project-directory "$dir" down -v --timeout 3 >/dev/null 2>&1 || true; [ -z "$up" ] || kill "$up" 2>/dev/null || true; rm -rf "$dir"; exit $code; }
trap finish EXIT
cp -r "$root/deploy" "$root/scripts" "$root/docker-compose.yml" "$root/.env.example" "$root/.env.signer.example" "$dir/"
mkdir "$dir/backend" "$dir/web"
"$py" "$dir/scripts/setup.py" --domain localhost >/dev/null
# LOCAL=1 tests the installation for one's own computer (http://localhost), otherwise the one for a server.
url=http://localhost; [ -n "${LOCAL:-}" ] || { "$py" "$dir/scripts/setup.py" --change-domain example.test >/dev/null; sed -i 's|=example.test$|=localhost|; s|https://example.test|https://localhost|' "$dir/.env"; url=https://localhost; }
host="$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')"; u="http://$host:8899"
set_() { sed -i "s|^$2=.*|$2=$3|" "$dir/$1"; grep -q "^$2=" "$dir/$1" || echo "$2=$3" >> "$dir/$1"; }
for kv in RI_TELEGRAM_TOKEN=1:e2e RI_TELEGRAM_BOT_USERNAME=ReportIntelBot RI_TELEGRAM_ADMIN_IDS=999 RI_JUPITER_API_KEY=test RI_STRIPE_SECRET_KEY=sk_test_x RI_STRIPE_WEBHOOK_SECRET=whsec_test \
  "RI_RPC_URLS=$u/rpc/" "RI_JUPITER_URL=$u/jupiter" "RI_DEXSCREENER_URL=$u/dex" "RI_GECKO_URL=$u/gecko" "RI_STRIPE_URL=$u/stripe" "RI_TELEGRAM_URL=$u/telegram" RI_SCAN_INTERVAL_S=6 RI_POSITION_INTERVAL_S=2 \
  RI_GLOBAL_MAX_TRADE_SOL=5; do set_ .env "${kv%%=*}" "${kv#*=}"; done
set_ .env.signer RI_SIGNER_RPC_URLS "$u/rpc/"
printf 'services: {}\n' > "$dir/override.yml"
(cd "$root/backend" && PYTHONPATH=. exec "$py" tests/upstreams.py 8899 "$host") & up=$!
for _ in $(seq 50); do curl -s --noproxy '*' -o /dev/null -X POST "$u/control/state" && break; sleep 0.2; done
"$py" "$root/backend/tests/seed.py" "$u"
docker compose --project-directory "$dir" up -d --no-build --wait --wait-timeout 90
docker compose --project-directory "$dir" ps --format 'table {{.Service}}\t{{.Status}}'
[ "$(curl -sk --noproxy '*' -o /dev/null -w '%{http_code}' $url/metrics)" = 404 ] && echo "metrics are not public"
docker compose --project-directory "$dir" exec -T signer python -c "import socket; socket.gethostbyname('postgres')" 2>/dev/null && { echo "the signer can see the database"; exit 1; } || echo "the signer cannot reach the database"
cd "$root/web" && E2E_CONTROL="$u" E2E_URL="$url" NODE_TLS_REJECT_UNAUTHORIZED=0 node --no-warnings --test --test-reporter=spec --test-timeout=90000 e2e/product.test.mjs

echo "restore on an empty server, as in docs/DEPLOYMENT.md"
dc() { docker compose --project-directory "$dir" "$@"; }
rows() { dc exec -T postgres psql -U postgres -d reportintel -Atc "select (select count(*) from customers), (select count(*) from orders), (select count(*) from audit_log)"; }
dc stop caddy web api bot worker >/dev/null 2>&1; before="$(rows)"
wallets() { dc exec -T signer python -c "import sqlite3; print(sqlite3.connect('/data/signer.db').execute('select count(*) from wallets').fetchone()[0])"; }
keys="$(wallets)"; rm "$dir"/backups/postgres/*; dc restart backup >/dev/null 2>&1
for _ in $(seq 40); do ls "$dir"/backups/postgres/*.dump >/dev/null 2>&1 && break; sleep 0.5; done
dc down -v --timeout 3 >/dev/null 2>&1
dc up -d --no-build --wait postgres >/dev/null 2>&1
dc exec -T postgres pg_restore -U postgres -d reportintel --clean --if-exists --no-owner --role=reportintel < "$(ls "$dir"/backups/postgres/*.dump)"
dc run --rm --no-deps --entrypoint sh signer -c 'rm -f /data/signer.db*; cp /backups/signer-latest.db /data/signer.db' 2>/dev/null
dc up -d --no-build --wait --wait-timeout 60 >/dev/null 2>&1
echo "customers|orders|audit before $before, after $(rows); wallets before $keys, after $(wallets)"
[ "${before%|*}" = "$(rows | sed 's/|[0-9]*$//')" ] && [ "$keys" -gt 0 ] && [ "$keys" = "$(wallets)" ] && curl -sk --noproxy '*' --fail "$url/api/health" && echo " restored"
