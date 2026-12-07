#!/usr/bin/env bash
# Kotoduo en AWS · se ejecuta desde el equipo del responsable técnico (requiere AWS CLI con credenciales).
#
#   deploy/aws/desplegar.sh crear              # contraseñas en SSM + pila CloudFormation (EC2, RDS, S3, IP fija, alarmas)
#   deploy/aws/desplegar.sh sitio NOMBRE       # nombre público que apunta a la IP fija (p. ej., kotoduo.duckdns.org)
#   deploy/aws/desplegar.sh instalar [REF]     # instala o actualiza la versión REF de GitHub (por defecto, main)
#   deploy/aws/desplegar.sh demo               # carga la base de demostración (solo con la base vacía)
#   deploy/aws/desplegar.sh demo-restablecer BORRAR-TODO  # antes de presentar: respaldo y base de demostración desde cero
#   deploy/aws/desplegar.sh acceso-rapido 1|0  # tarjetas de demostración en el ingreso (apagar después de presentar)
#   deploy/aws/desplegar.sh whatsapp           # sube a SSM los datos de Meta (~/.config/kotoduo-aws/whatsapp) y activa el envío real
#   deploy/aws/desplegar.sh respaldo|verificar # respaldo a S3 / prueba de restauración
#   deploy/aws/desplegar.sh estado             # recursos, contenedores, salud y versión instalada
#   deploy/aws/desplegar.sh auto 1|0           # activa o desactiva la actualización automática
#   deploy/aws/desplegar.sh actualizar-ahora   # ejecuta ya la actualización automática (sin esperar a las 22:00)
#   deploy/aws/desplegar.sh detener|iniciar    # apaga o enciende EC2 y RDS (ahorra créditos; la IP fija se conserva)
#   deploy/aws/desplegar.sh borrar             # elimina la pila (RDS deja una copia final; S3 se conserva)
#
# Las contraseñas se generan una vez y se guardan solo en SSM Parameter Store (SecureString) y en
# ~/.config/kotoduo-aws/secretos (permisos 600). Nunca en el repositorio.
set -euo pipefail

PILA=kotoduo
REPO=https://github.com/NohaSagredo/kotoduo.git
PLANTILLA="$(cd "$(dirname "$0")" && pwd)/kotoduo.yaml"
SECRETOS="${KOTODUO_SECRETOS:-$HOME/.config/kotoduo-aws/secretos}"
WHATSAPP="${KOTODUO_WHATSAPP:-$HOME/.config/kotoduo-aws/whatsapp}"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-$(aws configure get region || echo us-east-1)}"

salida() { aws cloudformation describe-stacks --stack-name "$PILA" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
guardar() { aws ssm put-parameter --name "$1" --value "$2" --type "$3" --overwrite > /dev/null; }

# Ejecuta remoto.sh en la EC2 por SSM (sin puerto 22) y muestra su salida.
remoto() {
    local instancia comando id estado
    instancia=$(salida Instancia)
    if [ "$1" = instalar ]; then
        # Solo instalar descarga código; los demás comandos usan la versión ya instalada.
        # Una rama se toma de origin (la copia local queda atrás); una etiqueta o un commit, tal cual.
        comando="set -e; if [ ! -d /opt/kotoduo/.git ]; then git clone -q $REPO /opt/kotoduo; fi; cd /opt/kotoduo; \
git fetch -q --tags --force origin; git checkout -q --detach origin/${REF:-main} 2>/dev/null || git checkout -q --detach ${REF:-main}; \
chmod +x deploy/aws/remoto.sh; deploy/aws/remoto.sh $*"
    else
        comando="set -e; cd /opt/kotoduo; deploy/aws/remoto.sh $*"
    fi
    id=$(aws ssm send-command --instance-ids "$instancia" --document-name AWS-RunShellScript \
        --comment "kotoduo $1" --timeout-seconds 1800 \
        --parameters "$(python3 -c 'import json,sys; print(json.dumps({"commands":[sys.argv[1]],"executionTimeout":["1800"]}))' "$comando")" \
        --query Command.CommandId --output text)
    echo "SSM $id → remoto.sh $*"
    while :; do
        sleep 5
        estado=$(aws ssm get-command-invocation --command-id "$id" --instance-id "$instancia" --query Status --output text 2>/dev/null || echo Pending)
        case "$estado" in Pending|InProgress|Delayed) printf '.';; *) echo; break;; esac
    done
    aws ssm get-command-invocation --command-id "$id" --instance-id "$instancia" --query StandardOutputContent --output text
    if [ "$estado" != Success ]; then
        aws ssm get-command-invocation --command-id "$id" --instance-id "$instancia" --query StandardErrorContent --output text >&2
        echo "Estado: $estado" >&2; exit 1
    fi
}

case "${1:-}" in
    crear)
        mkdir -p "$(dirname "$SECRETOS")"; chmod 700 "$(dirname "$SECRETOS")"
        if [ ! -f "$SECRETOS" ]; then
            umask 077
            printf 'PROPIETARIO=%s\nAPP=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > "$SECRETOS"
            echo "Contraseñas nuevas en $SECRETOS"
        fi
        . "$SECRETOS"
        guardar /kotoduo/bd/propietario "$PROPIETARIO" SecureString
        guardar /kotoduo/bd/app "$APP" SecureString
        aws cloudformation deploy --stack-name "$PILA" --template-file "$PLANTILLA" \
            --parameter-overrides "ClaveBaseDatos=$PROPIETARIO" --no-fail-on-empty-changeset \
            --tags Proyecto=kotoduo
        guardar /kotoduo/bd/host "$(salida ServidorBaseDatos)" String
        guardar /kotoduo/respaldos/bucket "$(salida BucketRespaldos)" String
        echo "IP fija: $(salida IpPublica)  ·  apunte el nombre público a esa IP y ejecute: $0 sitio NOMBRE"
        ;;
    sitio)
        guardar /kotoduo/sitio "${2:?indicar el nombre, p. ej. kotoduo.duckdns.org}" String
        echo "Sitio: https://$2 (debe resolver a $(salida IpPublica))"
        ;;
    instalar) REF="${2:-main}" remoto instalar ;;
    demo) remoto demo ;;
    demo-restablecer) remoto demo-restablecer "${2:-}" ;;
    acceso-rapido) remoto acceso-rapido "${2:?usar 1 o 0}" ;;
    whatsapp)
        # Archivo con TOKEN, PHONE_NUMBER_ID y APP_SECRET (de Meta); VERIFY_TOKEN se genera aquí la primera vez.
        [ -f "$WHATSAPP" ] || { echo "Falta $WHATSAPP con TOKEN=, PHONE_NUMBER_ID= y APP_SECRET= (permisos 600)" >&2; exit 1; }
        chmod 600 "$WHATSAPP"
        grep -q '^VERIFY_TOKEN=' "$WHATSAPP" || printf 'VERIFY_TOKEN=%s\n' "$(openssl rand -hex 20)" >> "$WHATSAPP"
        . "$WHATSAPP"
        : "${TOKEN:?falta TOKEN en $WHATSAPP}" "${PHONE_NUMBER_ID:?falta PHONE_NUMBER_ID}" "${APP_SECRET:?falta APP_SECRET}"
        guardar /kotoduo/whatsapp/token "$TOKEN" SecureString
        guardar /kotoduo/whatsapp/phone_id "$PHONE_NUMBER_ID" SecureString
        guardar /kotoduo/whatsapp/app_secret "$APP_SECRET" SecureString
        guardar /kotoduo/whatsapp/verify_token "$VERIFY_TOKEN" SecureString
        guardar /kotoduo/whatsapp/proveedor "${PROVEEDOR:-meta}" String
        remoto whatsapp
        echo "En Meta (WhatsApp › Configuración › Webhook): URL https://$(aws ssm get-parameter --name /kotoduo/sitio --query Parameter.Value --output text)/api/whatsapp/webhook"
        echo "Token de verificación: el valor VERIFY_TOKEN de $WHATSAPP. Suscribir el campo «messages»."
        ;;
    respaldo|verificar) remoto "$1" ;;
    auto) remoto auto-activar "${2:?usar 1 o 0}" ;;
    actualizar-ahora) remoto auto ;;
    estado)
        echo "Pila: $(aws cloudformation describe-stacks --stack-name "$PILA" --query 'Stacks[0].StackStatus' --output text)"
        aws cloudformation describe-stacks --stack-name "$PILA" --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text
        echo "Base de datos: $(aws rds describe-db-instances --db-instance-identifier kotoduo-bd --query 'DBInstances[0].DBInstanceStatus' --output text)"
        remoto estado
        ;;
    detener)
        aws ec2 stop-instances --instance-ids "$(salida Instancia)" --query 'StoppingInstances[0].CurrentState.Name' --output text
        aws rds stop-db-instance --db-instance-identifier kotoduo-bd --query DBInstance.DBInstanceStatus --output text
        echo "Ojo: AWS vuelve a encender una base RDS detenida a los 7 días."
        ;;
    iniciar)
        aws rds start-db-instance --db-instance-identifier kotoduo-bd --query DBInstance.DBInstanceStatus --output text || true
        aws ec2 start-instances --instance-ids "$(salida Instancia)" --query 'StartingInstances[0].CurrentState.Name' --output text
        echo "Esperando la base de datos (puede tardar unos minutos)…"
        aws rds wait db-instance-available --db-instance-identifier kotoduo-bd
        aws ec2 wait instance-status-ok --instance-ids "$(salida Instancia)"
        echo "Listo: https://$(aws ssm get-parameter --name /kotoduo/sitio --query Parameter.Value --output text 2>/dev/null || salida IpPublica)"
        ;;
    borrar)
        read -r -p "Esto elimina la EC2, la base (queda una copia final) y la IP fija. Escriba BORRAR: " ok
        [ "$ok" = BORRAR ] || { echo "Cancelado"; exit 1; }
        aws cloudformation delete-stack --stack-name "$PILA"
        aws cloudformation wait stack-delete-complete --stack-name "$PILA"
        echo "Pila eliminada. El bucket de respaldos se conserva (bórrelo a mano si ya no se necesita)."
        ;;
    *) sed -n '2,17p' "$0"; exit 1 ;;
esac
