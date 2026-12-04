#!/usr/bin/env bash
# Kotoduo · tareas dentro de la EC2 (las invoca deploy/aws/desplegar.sh por SSM, como root).
#
#   remoto.sh instalar        # .env desde SSM, migraciones pendientes en RDS, contenedores y respaldos
#   remoto.sh demo            # carga la demostración y el historial sintético (solo base vacía)
#   remoto.sh acceso-rapido 1 # 1 = tarjetas de demostración en el ingreso; 0 = apagado
#   remoto.sh respaldo        # pg_dump comprobado y copia a S3
#   remoto.sh verificar       # restaura el último respaldo de S3 en una base temporal y cuenta órdenes
#   remoto.sh estado          # contenedores, salud y últimas líneas del registro
set -euo pipefail

RAIZ=/opt/kotoduo
cd "$RAIZ"
COMPOSE=(docker compose --project-directory "$RAIZ" -f deploy/aws/compose.yaml)
PG_IMAGEN=postgres:16
ahora() { date '+%F %T'; }

token=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
export AWS_DEFAULT_REGION=$(curl -fsS -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/placement/region)

parametro() { aws ssm get-parameter --name "$1" --with-decryption --query Parameter.Value --output text; }

escribir_env() {
    local acceso
    acceso=$(grep -s '^KOTODUO_ACCESO_RAPIDO=' .env | cut -d= -f2 || true)
    umask 077
    cat > .env <<EOF
BD_HOST=$(parametro /kotoduo/bd/host)
POSTGRES_PASSWORD=$(parametro /kotoduo/bd/propietario)
APP_DB_PASSWORD=$(parametro /kotoduo/bd/app)
SITIO=$(parametro /kotoduo/sitio)
BUCKET_RESPALDOS=$(parametro /kotoduo/respaldos/bucket)
KOTODUO_ACCESO_RAPIDO=${acceso:-0}
EOF
}

# psql/pg_dump de la misma versión mayor que RDS, conectado como propietario del esquema y con TLS.
pg() {
    local herramienta=$1; shift
    set -a; . ./.env; set +a
    docker run --rm -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGSSLMODE=require -e PGHOST="$BD_HOST" \
        -e PGUSER=kotoduo -e PGDATABASE="${PGDATABASE:-kotoduo}" -v "$RAIZ/database:/bd:ro" -v /tmp:/tmp \
        "$PG_IMAGEN" "$herramienta" "$@"
}

migrar() {
    # Registro de migraciones aplicadas: cada archivo se aplica una sola vez y en orden.
    pg psql -v ON_ERROR_STOP=1 -q -c "CREATE TABLE IF NOT EXISTS public.migraciones_aplicadas (
        archivo text PRIMARY KEY, aplicada_en timestamptz NOT NULL DEFAULT now())"
    local aplicadas
    aplicadas=$(pg psql -At -c "SELECT archivo FROM public.migraciones_aplicadas")
    for ruta in database/migrations/*.sql; do
        local archivo=${ruta##*/}
        if grep -qx "$archivo" <<<"$aplicadas"; then continue; fi
        echo "$(ahora) aplicando $archivo"
        pg psql -v ON_ERROR_STOP=1 -q -f "/bd/migrations/$archivo"
        pg psql -v ON_ERROR_STOP=1 -q -c "INSERT INTO public.migraciones_aplicadas (archivo) VALUES ('$archivo')"
    done
    set -a; . ./.env; set +a
    # Fechas de compromiso y atrasos con la hora de Chile (RDS usa UTC por defecto).
    pg psql -v ON_ERROR_STOP=1 -q -v pass="$APP_DB_PASSWORD" <<'SQL'
ALTER DATABASE kotoduo SET timezone = 'America/Santiago';
ALTER ROLE kotoduo_app WITH LOGIN PASSWORD :'pass';
SQL
}

programar_respaldos() {
    cat > /etc/cron.d/kotoduo <<EOF
# Kotoduo: respaldo diario a S3 (21:00) y prueba de restauración semanal (lunes 08:00), hora de Chile.
CRON_TZ=America/Santiago
0 21 * * * root $RAIZ/deploy/aws/remoto.sh respaldo >> /var/log/kotoduo-respaldo.log 2>&1
0 8 * * 1 root $RAIZ/deploy/aws/remoto.sh verificar >> /var/log/kotoduo-respaldo.log 2>&1
EOF
    chmod 644 /etc/cron.d/kotoduo
}

salud() {
    for _ in $(seq 60); do
        if "${COMPOSE[@]}" exec -T api python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/api/salud').read().decode())" 2>/dev/null; then
            return 0
        fi
        sleep 3
    done
    echo "ERROR: la API no responde"; "${COMPOSE[@]}" logs --tail 40 api; return 1
}

case "${1:-}" in
    instalar)
        while [ ! -f /var/run/kotoduo-listo ]; do echo "esperando la preparación de la máquina"; sleep 10; done
        escribir_env
        migrar
        "${COMPOSE[@]}" up -d --build --remove-orphans
        docker image prune -f > /dev/null
        programar_respaldos
        salud
        echo "$(ahora) instalación lista en https://$(grep '^SITIO=' .env | cut -d= -f2)"
        ;;
    demo)
        "${COMPOSE[@]}" exec -T api python -m app.cli demo
        pg psql -v ON_ERROR_STOP=1 -q -f /bd/demo/historico.sql
        echo "$(ahora) demostración e historial sintético cargados"
        ;;
    acceso-rapido)
        valor=${2:?usar 1 o 0}
        sed -i "s/^KOTODUO_ACCESO_RAPIDO=.*/KOTODUO_ACCESO_RAPIDO=$valor/" .env
        "${COMPOSE[@]}" up -d api
        salud > /dev/null
        echo "$(ahora) acceso rápido = $valor"
        ;;
    respaldo)
        set -a; . ./.env; set +a
        archivo="kotoduo-$(date +%Y%m%d-%H%M).dump"
        pg pg_dump -Fc -f "/tmp/$archivo"
        # Un respaldo vacío o corrupto no se sube: se comprueba antes.
        pg pg_restore --list "/tmp/$archivo" > /dev/null
        aws s3 cp "/tmp/$archivo" "s3://$BUCKET_RESPALDOS/$archivo" --only-show-errors
        rm -f "/tmp/$archivo"
        echo "$(ahora) respaldo OK: s3://$BUCKET_RESPALDOS/$archivo"
        ;;
    verificar)
        set -a; . ./.env; set +a
        ultimo=$(aws s3 ls "s3://$BUCKET_RESPALDOS/" | awk '{print $4}' | grep '^kotoduo-' | sort | tail -n 1)
        [ -n "$ultimo" ] || { echo "$(ahora) ERROR: no hay respaldos en S3"; exit 1; }
        aws s3 cp "s3://$BUCKET_RESPALDOS/$ultimo" "/tmp/$ultimo" --only-show-errors
        pg psql -q -c "DROP DATABASE IF EXISTS kotoduo_verificacion" -c "CREATE DATABASE kotoduo_verificacion"
        PGDATABASE=kotoduo_verificacion pg pg_restore --no-owner --no-privileges --exit-on-error -d kotoduo_verificacion "/tmp/$ultimo"
        ordenes=$(PGDATABASE=kotoduo_verificacion pg psql -At -c "SELECT count(*) FROM kotoduo.ordenes_trabajo")
        pg psql -q -c "DROP DATABASE kotoduo_verificacion"
        rm -f "/tmp/$ultimo"
        echo "$(ahora) restauración OK: $ultimo → $ordenes órdenes"
        ;;
    estado)
        "${COMPOSE[@]}" ps
        salud
        tail -n 5 /var/log/kotoduo-respaldo.log 2>/dev/null || true
        ;;
    *)
        sed -n '2,10p' "$0"; exit 1 ;;
esac
