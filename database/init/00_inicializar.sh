#!/bin/bash
# Se ejecuta una sola vez, cuando el contenedor de PostgreSQL inicializa un volumen vacío.
# Aplica las migraciones en orden y habilita la cuenta de la aplicación.
set -euo pipefail

: "${APP_DB_PASSWORD:?Definir APP_DB_PASSWORD en .env}"

for archivo in /migraciones/*.sql; do
    echo "Aplicando ${archivo}"
    psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "$archivo"
done

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
     -v pass="$APP_DB_PASSWORD" <<'SQL'
ALTER ROLE kotoduo_app WITH LOGIN PASSWORD :'pass';
SQL
echo "Cuenta kotoduo_app habilitada"
