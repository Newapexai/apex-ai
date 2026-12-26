#!/usr/bin/env bash
# Starts a private PostgreSQL (port 5544) and Redis (port 6390) for development and tests, without Docker.
set -euo pipefail
dir="${RI_DEV_DIR:-$HOME/.reportintel-dev}"; mkdir -p "$dir"
bin="$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | tail -1)"; export PATH="$bin:$PATH"
as() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- env PATH="$PATH" "$@"; else "$@"; fi; }
if [ ! -f "$dir/pg/PG_VERSION" ]; then
  mkdir -p "$dir/pg"; [ "$(id -u)" = 0 ] && chown postgres "$dir" "$dir/pg"
  as initdb -D "$dir/pg" -U postgres --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null
fi
as pg_ctl -D "$dir/pg" status >/dev/null 2>&1 || as pg_ctl -D "$dir/pg" -w -l "$dir/pg.log" \
  -o "-p 5544 -k $dir -c listen_addresses=127.0.0.1 -c max_connections=300 -c fsync=off" start >/dev/null
psql -h 127.0.0.1 -p 5544 -U postgres -tc "select 1 from pg_roles where rolname='reportintel'" | grep -q 1 ||
  psql -h 127.0.0.1 -p 5544 -U postgres -qc "create role reportintel superuser login" -c "create database reportintel owner reportintel"
redis-cli -p 6390 ping >/dev/null 2>&1 || redis-server --port 6390 --bind 127.0.0.1 --save "" --daemonize yes >/dev/null
echo "RI_DATABASE_URL=postgresql+asyncpg://reportintel@127.0.0.1:5544/reportintel"
echo "RI_REDIS_URL=redis://127.0.0.1:6390/0"
