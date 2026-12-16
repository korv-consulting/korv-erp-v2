#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
DB=${1:-korv_demo}
case "$DB" in korv_demo|korv_recette|korv_recette_metier) ;; *) echo 'Base de recette uniquement'; exit 1;; esac
[ -f .env ] || { echo 'Configurer .env'; exit 1; }
docker compose up -d --wait db
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$1" -Atc "SELECT count(*) FROM ir_module_module"' sh "$DB"
docker compose stop odoo
docker compose run --rm -T odoo odoo -d "$DB" -i korv_erp --without-demo=all --stop-after-init --db-filter="^${DB}$"
docker compose up -d odoo
