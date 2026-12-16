#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[ "${1:-}" = '--copie-restauree' ] || { echo 'Réservé à une copie restaurée V4 dans la pile V5 distincte ; voir README.'; exit 1; }
docker compose stop odoo
docker compose run --rm -T odoo odoo -d korv_demo -u korv_erp,korv_pilotage,korv_staffing,korv_invoice_improvements,om_missions -i korv_business_v5 --without-demo=all --stop-after-init --db-filter='^korv_demo$'
docker compose up -d odoo
