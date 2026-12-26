#!/usr/bin/env bash
# Relance l'ETL et recharge PostgreSQL.
# Pour l'automatiser chaque jour à 6 h, ajouter cette ligne avec "crontab -e" :
#   0 6 * * * /chemin/vers/06-dashboard-kpis-ecommerce/scripts/run_daily.sh
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
.venv/bin/python -m src.db_setup >> logs/etl.log 2>&1
