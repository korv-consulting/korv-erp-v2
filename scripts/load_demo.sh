#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
run() { docker compose run --rm -T odoo odoo shell -d korv_demo --no-http < "$1"; }
run scripts/configure_demo.py
if [ -z "${KORV_DEMO_PASSWORD:-}" ]; then
  read -r -s -p "Choisissez le mot de passe des 7 comptes de test (12 caractères min.) : " KORV_DEMO_PASSWORD
  printf '\n'
fi
[ "${#KORV_DEMO_PASSWORD}" -ge 12 ] || { echo 'Mot de passe DEMO trop court'; exit 1; }
export KORV_DEMO_PASSWORD
docker compose run --rm -T -e KORV_DEMO_PASSWORD odoo odoo shell -d korv_demo --no-http < scripts/setup_demo_users.py
unset KORV_DEMO_PASSWORD
if [ "$(docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d korv_demo -Atc "SELECT count(*) FROM ir_config_parameter WHERE key LIKE '\''korv.demo.seed.v1.%'\'' AND value = '\''1'\''"')" = 0 ]; then
  run scripts/seed_demo_korv.py
fi
run scripts/seed_demo_v5.py
run scripts/seed_demo_v51.py
