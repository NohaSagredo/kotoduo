#!/usr/bin/env bash
# Kotoduo · tareas dentro de la EC2 (las invoca deploy/aws/desplegar.sh por SSM, como root).
#
#   remoto.sh instalar        # .env desde SSM, migraciones pendientes en RDS, contenedores y respaldos
#   remoto.sh demo            # carga la demostración y el historial sintético (solo base vacía)
#   remoto.sh demo-restablecer BORRAR-TODO  # presentaciones: respaldo a S3, borra TODOS los datos y recarga la demostración
#   remoto.sh acceso-rapido 1 # 1 = tarjetas de demostración en el ingreso; 0 = apagado
#   remoto.sh whatsapp        # vuelve a leer de SSM los datos de WhatsApp (Meta) y reinicia la API
#   remoto.sh respaldo        # pg_dump comprobado y copia a S3
#   remoto.sh verificar       # restaura el último respaldo de S3 en una base temporal y cuenta órdenes
#   remoto.sh estado          # contenedores, salud y últimas líneas del registro
#   remoto.sh auto            # actualización automática (cron 22:00 y al encender): ver actualizar_auto
#   remoto.sh auto-activar 1  # 1 = activada (por defecto); 0 = desactivada
set -euo pipefail

# La actualización automática cambia este mismo archivo con git checkout. Bash lee el script a medida
# que avanza, así que esa tarea corre desde una copia fija.
if [ "${1:-}" = auto ] && [ -z "${KOTODUO_COPIA:-}" ]; then
    copia=$(mktemp /tmp/kotoduo-auto.XXXXXX)
    cp "$0" "$copia"
    KOTODUO_COPIA=1 exec bash "$copia" "$@"
fi

RAIZ=/opt/kotoduo
cd "$RAIZ"
COMPOSE=(docker compose --project-directory "$RAIZ" -f deploy/aws/compose.yaml)
PG_IMAGEN=postgres:16
REPO_API=https://api.github.com/repos/NohaSagredo/kotoduo
DESACTIVADA=/etc/kotoduo/auto-desactivada
ahora() { date '+%F %T'; }

token=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
export AWS_DEFAULT_REGION=$(curl -fsS -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/placement/region)

parametro() { aws ssm get-parameter --name "$1" --with-decryption --query Parameter.Value --output text; }
# Los datos de WhatsApp son opcionales: sin ellos, los avisos se ven solo en el simulador de la app.
opcional() { aws ssm get-parameter --name "$1" --with-decryption --query Parameter.Value --output text 2>/dev/null || true; }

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
WHATSAPP_PROVEEDOR=$(opcional /kotoduo/whatsapp/proveedor | grep -x meta || echo simulado)
WHATSAPP_TOKEN=$(opcional /kotoduo/whatsapp/token)
WHATSAPP_PHONE_NUMBER_ID=$(opcional /kotoduo/whatsapp/phone_id)
WHATSAPP_APP_SECRET=$(opcional /kotoduo/whatsapp/app_secret)
WHATSAPP_VERIFY_TOKEN=$(opcional /kotoduo/whatsapp/verify_token)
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

programar_tareas() {
    cat > /etc/cron.d/kotoduo <<EOF
# Kotoduo, hora de Chile: respaldo diario a S3 (21:00), prueba de restauración semanal (lunes 08:00)
# y actualización automática (22:00, fuera del horario del taller, y 3 minutos después de encender).
CRON_TZ=America/Santiago
0 21 * * * root $RAIZ/deploy/aws/remoto.sh respaldo >> /var/log/kotoduo-respaldo.log 2>&1
0 8 * * 1 root $RAIZ/deploy/aws/remoto.sh verificar >> /var/log/kotoduo-respaldo.log 2>&1
0 22 * * * root $RAIZ/deploy/aws/remoto.sh auto >> /var/log/kotoduo-actualizacion.log 2>&1
@reboot root sleep 180 && $RAIZ/deploy/aws/remoto.sh auto >> /var/log/kotoduo-actualizacion.log 2>&1
EOF
    chmod 644 /etc/cron.d/kotoduo
}

# Verde = todas las comprobaciones de GitHub Actions de ese commit terminaron con éxito (pruebas,
# E2E en los tres navegadores e imagen). Sin comprobaciones, o con alguna pendiente o fallida: no.
ci_verde() {
    curl -fsS -H 'Accept: application/vnd.github+json' "$REPO_API/commits/$1/check-runs?per_page=100" | python3 -c '
import json, sys
corridas = json.load(sys.stdin)["check_runs"]
malas = ["%s=%s" % (c["name"], c["conclusion"] or c["status"]) for c in corridas if c["conclusion"] != "success"]
print("sin comprobaciones" if not corridas else ", ".join(malas) or "verde")
sys.exit(0 if corridas and not malas else 1)'
}

# Instala sola la versión publicada más nueva (etiqueta vX.Y.Z), con cuatro resguardos:
#   1. solo etiquetas, nunca cada cambio de main;  2. solo si CI está en verde para ese commit;
#   3. respaldo a S3 antes de migrar;  4. si la versión nueva no responde, vuelve a la anterior.
actualizar_auto() {
    exec 9> /run/kotoduo-auto.lock
    flock -n 9 || { echo "$(ahora) ya hay una actualización en curso"; return 0; }
    if [ -f "$DESACTIVADA" ]; then echo "$(ahora) actualización automática desactivada"; return 0; fi
    git fetch -q --tags --force origin
    local ultima sha previo
    ultima=$(git tag -l 'v[0-9]*' --sort=-v:refname | head -n 1)
    [ -n "$ultima" ] || { echo "$(ahora) no hay versiones publicadas"; return 0; }
    sha=$(git rev-list -n 1 "$ultima")
    previo=$(git rev-parse HEAD)
    # Ya instalada, o lo instalado es más nuevo (p. ej., main instalado a mano): nada que hacer.
    if git merge-base --is-ancestor "$sha" "$previo"; then
        echo "$(ahora) al día ($(git describe --tags --always))"; return 0
    fi
    local ci
    if ! ci=$(ci_verde "$sha"); then
        echo "$(ahora) $ultima no se instala: CI no está en verde ($ci)"; return 0
    fi
    echo "$(ahora) instalando $ultima (CI verde) sobre $(git describe --tags --always)"
    "$RAIZ/deploy/aws/remoto.sh" respaldo
    git checkout -q --detach "$ultima"
    if "$RAIZ/deploy/aws/remoto.sh" instalar; then
        echo "$(ahora) ACTUALIZADO a $ultima"
    else
        echo "$(ahora) ERROR: $ultima no quedó funcionando; se vuelve a $previo"
        git checkout -q --detach "$previo"
        "$RAIZ/deploy/aws/remoto.sh" instalar
        echo "$(ahora) VUELTA ATRÁS completada. Si $ultima alcanzó a migrar la base, restaurar el respaldo recién subido a S3."
        return 1
    fi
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
        # En el primer arranque, user-data aún puede estar instalando Docker.
        until docker compose version > /dev/null 2>&1 && docker info > /dev/null 2>&1; do
            echo "esperando la preparación de la máquina"; sleep 10
        done
        escribir_env
        migrar
        "${COMPOSE[@]}" up -d --build --remove-orphans
        docker image prune -f > /dev/null
        programar_tareas
        salud
        echo "$(ahora) instalación lista en https://$(grep '^SITIO=' .env | cut -d= -f2)"
        ;;
    demo)
        "${COMPOSE[@]}" exec -T api python -m app.cli demo
        pg psql -v ON_ERROR_STOP=1 -q -f /bd/demo/historico.sql
        echo "$(ahora) demostración e historial sintético cargados"
        ;;
    demo-restablecer)
        # Solo para presentaciones con datos de demostración: deja la base como recién instalada.
        # Borra todos los datos, así que exige la palabra de confirmación y antes sube un respaldo a S3.
        [ "${2:-}" = BORRAR-TODO ] || { echo "Borra TODOS los datos. Uso: remoto.sh demo-restablecer BORRAR-TODO"; exit 2; }
        "$RAIZ/deploy/aws/remoto.sh" respaldo
        "${COMPOSE[@]}" stop api
        pg psql -v ON_ERROR_STOP=1 -q -c "DROP SCHEMA IF EXISTS kotoduo CASCADE" -c "TRUNCATE public.migraciones_aplicadas"
        migrar
        "${COMPOSE[@]}" up -d api
        salud > /dev/null
        "$RAIZ/deploy/aws/remoto.sh" demo
        echo "$(ahora) base de demostración restablecida"
        ;;
    acceso-rapido)
        valor=${2:?usar 1 o 0}
        sed -i "s/^KOTODUO_ACCESO_RAPIDO=.*/KOTODUO_ACCESO_RAPIDO=$valor/" .env
        "${COMPOSE[@]}" up -d api
        salud > /dev/null
        echo "$(ahora) acceso rápido = $valor"
        ;;
    whatsapp)
        escribir_env
        "${COMPOSE[@]}" up -d api
        salud > /dev/null
        echo "$(ahora) WhatsApp = $(grep '^WHATSAPP_PROVEEDOR=' .env | cut -d= -f2)"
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
    auto)
        trap 'rm -f "$0"' EXIT   # la copia temporal
        actualizar_auto
        ;;
    auto-activar)
        mkdir -p "$(dirname "$DESACTIVADA")"
        case "${2:?usar 1 o 0}" in
            1) rm -f "$DESACTIVADA"; echo "$(ahora) actualización automática activada" ;;
            0) touch "$DESACTIVADA"; echo "$(ahora) actualización automática desactivada" ;;
        esac
        ;;
    estado)
        "${COMPOSE[@]}" ps
        salud
        echo "Versión instalada: $(git describe --tags --always)"
        echo "Actualización automática: $([ -f "$DESACTIVADA" ] && echo desactivada || echo activada)"
        tail -n 3 /var/log/kotoduo-respaldo.log 2>/dev/null || true
        tail -n 3 /var/log/kotoduo-actualizacion.log 2>/dev/null || true
        ;;
    *)
        sed -n '2,10p' "$0"; exit 1 ;;
esac
