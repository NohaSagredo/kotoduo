#!/usr/bin/env bash
# Activa HTTPS en la red del taller sin dominio propio y exporta el certificado de la autoridad
# local, que cada teléfono instala una sola vez.
#
#   scripts/https_local.sh 192.168.1.50      # IP fija del servidor en la red del taller
#
# Cuando Kotoduo tenga dominio: SITIO=taller.kotoduo.cl y TLS=<correo> en .env (sin este script).
set -euo pipefail
cd "$(dirname "$0")/.."

IP="${1:?Indica la IP fija del servidor en la red del taller, p. ej.: scripts/https_local.sh 192.168.1.50}"
[[ -f .env ]] || { echo "Falta .env (cp .env.example .env y define las contraseñas)"; exit 1; }

poner() {  # poner CLAVE VALOR: reemplaza o agrega la línea en .env
    if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi
}
poner SITIO "$IP, localhost"
poner SNI "$IP"
poner TLS internal
poner COOKIE_SECURE true
poner API_HOST 127.0.0.1
poner URL_PUBLICA "https://$IP"

docker compose --profile https up -d --build --wait
for _ in $(seq 30); do
    docker compose exec -T caddy test -f /data/caddy/pki/authorities/local/root.crt && break
    sleep 1
done
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./kotoduo-autoridad-local.crt
curl -fsS --cacert ./kotoduo-autoridad-local.crt "https://localhost/api/salud" >/dev/null

cat <<TEXTO

HTTPS activo: https://$IP

Instala kotoduo-autoridad-local.crt una vez en cada teléfono (envíalo por correo o cable):
  Android: Ajustes → Seguridad → Más ajustes → Cifrado y credenciales → Instalar certificado → Certificado de CA.
  iPhone:  ábrelo → Ajustes → Perfil descargado → Instalar; luego Ajustes → General → Información →
           Ajustes de confianza de certificados → activa "Caddy Local Authority".
Después abre https://$IP y usa "Agregar a la pantalla de inicio" o "Instalar app".
La autoridad local vive en el volumen caddy_data: respáldalo junto con la base de datos.
TEXTO
