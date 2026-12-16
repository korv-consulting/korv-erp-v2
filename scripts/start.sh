#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  umask 077
  printf 'DB_USER=odoo\nDB_PASSWORD=%s\nODOO_PORT=8072\n' "$(openssl rand -hex 24)" > .env
fi
docker compose up -d --wait db
docker compose up -d odoo
docker compose ps
printf '\nOuvrir http://127.0.0.1:8072/web/database/manager pour créer la base de test.\n'
