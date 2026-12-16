#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
DB="korv_tests_v5_$(date +%Y%m%d%H%M%S)"
docker compose up -d --wait db
docker compose run --rm -T odoo odoo -d "$DB" -i korv_erp --without-demo=all --test-enable --test-tags /korv_staffing,/korv_pilotage,/korv_business_v5 --stop-after-init --db-filter="^${DB}$" --log-level=test
