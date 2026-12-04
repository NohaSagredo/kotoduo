#!/usr/bin/env bash
# Respaldo diario de la base de datos de Kotoduo (instalación con Docker) y prueba de restauración.
#
#   scripts/respaldo.sh                 # crea respaldos/kotoduo-AAAAMMDD-HHMM.dump y borra los antiguos
#   scripts/respaldo.sh verificar       # restaura el último respaldo en una base temporal y cuenta las órdenes
#
# Programarlo todos los días (objetivo: perder como máximo 24 h de datos), por ejemplo con cron:
#   0 21 * * * cd /opt/kotoduo && scripts/respaldo.sh >> respaldos/respaldo.log 2>&1
#   0 8 * * 1  cd /opt/kotoduo && scripts/respaldo.sh verificar >> respaldos/respaldo.log 2>&1
#
# Variables opcionales: KOTODUO_RESPALDOS (carpeta, por defecto ./respaldos) y
# KOTODUO_RETENCION_DIAS (por defecto 30). Copie la carpeta fuera del servidor (disco externo o nube):
# los respaldos no van cifrados.
set -euo pipefail

cd "$(dirname "$0")/.."
DESTINO="${KOTODUO_RESPALDOS:-respaldos}"
RETENCION="${KOTODUO_RETENCION_DIAS:-30}"
mkdir -p "$DESTINO"
chmod 700 "$DESTINO"
ahora() { date '+%F %T'; }

respaldar() {
    local archivo="$DESTINO/kotoduo-$(date +%Y%m%d-%H%M).dump"
    docker compose exec -T db pg_dump -U kotoduo -d kotoduo -Fc > "$archivo.tmp"
    # Un respaldo vacío o corrupto no reemplaza a nada: se comprueba antes de darlo por bueno.
    docker compose exec -T db pg_restore --list < "$archivo.tmp" > /dev/null
    mv "$archivo.tmp" "$archivo"
    chmod 600 "$archivo"
    find "$DESTINO" -name 'kotoduo-*.dump' -mtime +"$RETENCION" -delete
    echo "$(ahora) respaldo OK: $archivo ($(du -h "$archivo" | cut -f1))"
}

verificar() {
    local ultimo
    ultimo="$(ls -1t "$DESTINO"/kotoduo-*.dump 2>/dev/null | head -n 1 || true)"
    [ -n "$ultimo" ] || { echo "$(ahora) ERROR: no hay respaldos en $DESTINO"; exit 1; }
    docker compose exec -T db dropdb -U kotoduo --if-exists kotoduo_verificacion
    docker compose exec -T db createdb -U kotoduo kotoduo_verificacion
    docker compose exec -T db pg_restore -U kotoduo -d kotoduo_verificacion --no-owner --exit-on-error < "$ultimo"
    local ordenes
    ordenes="$(docker compose exec -T db psql -U kotoduo -d kotoduo_verificacion -tAc 'SELECT count(*) FROM kotoduo.ordenes_trabajo')"
    docker compose exec -T db dropdb -U kotoduo kotoduo_verificacion
    echo "$(ahora) restauración OK: $ultimo → $ordenes órdenes"
}

case "${1:-respaldar}" in
    respaldar) respaldar ;;
    verificar) verificar ;;
    *) echo "Uso: $0 [respaldar|verificar]"; exit 2 ;;
esac
