#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
DB=korv_recette_metier
run() { docker compose run --rm -T odoo odoo shell -d "$DB" --no-http < "$1"; }
run scripts/preflight_metier.py
run scripts/configure_demo.py
if [ -z "${KORV_DEMO_PASSWORD:-}" ]; then
  read -r -s -p "Choisissez le mot de passe des 7 comptes de recette (12 caractères min.) : " KORV_DEMO_PASSWORD
  printf '\n'
fi
[ "${#KORV_DEMO_PASSWORD}" -ge 12 ] || { echo 'Mot de passe trop court'; exit 1; }
export KORV_DEMO_PASSWORD
docker compose run --rm -T -e KORV_DEMO_PASSWORD odoo odoo shell -d "$DB" --no-http < scripts/setup_demo_users.py
unset KORV_DEMO_PASSWORD
docker compose run --rm -T -v "$PWD/fixtures/metier:/mnt/korv-metier:ro" odoo odoo shell -d "$DB" --no-http < scripts/seed_recette_metier.py
run scripts/verify_recette_metier.py
