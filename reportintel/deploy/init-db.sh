#!/usr/bin/env bash
# Runs once, when the database is created. The platform gets an ordinary account, not the administrator's.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -v pw="$RI_DB_PASSWORD" -U postgres <<'SQL'
CREATE ROLE reportintel LOGIN PASSWORD :'pw';
CREATE DATABASE reportintel OWNER reportintel;
SQL
