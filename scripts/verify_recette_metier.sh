#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose run --rm -T odoo odoo shell -d korv_recette_metier --no-http < scripts/verify_recette_metier.py
