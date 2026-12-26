#!/usr/bin/env bash
# One dump per day, kept for 30 days. Copy ./backups to another machine: a backup on the same disk does not help when the disk fails.
set -uo pipefail
while true; do
  file="/backups/reportintel-$(date +%F).dump"
  if [ ! -s "$file" ]; then
    if pg_dump --format=custom --file="$file.part" && pg_restore --list "$file.part" >/dev/null; then
      mv "$file.part" "$file"; echo "backup written: $file"
      find /backups -name 'reportintel-*.dump' -mtime +30 -delete
    else
      echo "BACKUP FAILED" >&2; sleep 600; continue
    fi
  fi
  sleep 1800
done
