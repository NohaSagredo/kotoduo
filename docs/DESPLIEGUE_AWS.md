# Despliegue en AWS

Kotoduo funciona en AWS con la misma imagen y las mismas migraciones que en un servidor local.
Todo se crea, se actualiza y se borra desde `deploy/aws/`.

## Arquitectura

```mermaid
flowchart LR
    T["Teléfonos y PC del taller<br/>(navegador o app instalada)"] -- "HTTPS 443" --> SG
    subgraph AWS["AWS · us-east-1"]
        SG["Security Group<br/>solo 80 y 443"] --> EC2
        subgraph EC2["EC2 t3.small · Amazon Linux 2023"]
            C["Caddy<br/>certificado Let's Encrypt"] -- "HTTP interno 8000" --> A["API Kotoduo<br/>(contenedor, sin root)"]
        end
        A -- "PostgreSQL 5432 + TLS<br/>cuenta kotoduo_app" --> R[("RDS PostgreSQL 16<br/>cifrada, sin acceso público")]
        EC2 -- "respaldo diario" --> S3[("S3 privado<br/>30 días")]
        SSM["SSM<br/>administración y contraseñas"] -.-> EC2
        CW["CloudWatch<br/>alarmas"] -.-> EC2
        CW -.-> R
    end
    D["DuckDNS<br/>kotoduo-interno.duckdns.org"] -. "IP fija" .-> SG
```

| Pieza | Servicio | Decisión |
|---|---|---|
| Aplicación | EC2 `t3.small` con Docker Compose (API + Caddy) | Misma imagen que en el taller; Caddy obtiene y renueva el certificado |
| Base de datos | RDS PostgreSQL 16 `db.t3.micro` | Cifrada, respaldo automático de 7 días con recuperación a un punto en el tiempo, sin acceso público; solo la EC2 llega al puerto 5432 y siempre con TLS |
| Respaldos propios | S3 privado, cifrado y con versiones | `pg_dump` diario comprobado; se borran a los 30 días; prueba de restauración semanal |
| Dirección | IP elástica + nombre en DuckDNS | La dirección no cambia al detener y encender |
| Administración | SSM Session Manager y Run Command | **Sin puerto 22 abierto** y sin llaves en el servidor |
| Contraseñas | SSM Parameter Store (SecureString) | Generadas al azar; nunca en el repositorio |
| Monitoreo | CloudWatch | Recuperación automática si la EC2 falla, CPU alta, poco espacio en la base |
| Sistema operativo | `dnf-automatic` | Parches de seguridad automáticos |

La base de datos usa la hora de Chile (`ALTER DATABASE … SET timezone`): las fechas de compromiso y
los atrasos se calculan igual que en el taller.

## Requisitos

- AWS CLI configurado con credenciales de la cuenta (en AWS Academy, las del Learner Lab: vencen al cerrar la sesión).
- Un nombre público (DuckDNS u otro dominio) que se pueda apuntar a la IP fija.
- `openssl` y `python3` en el equipo desde donde se despliega.

## Primera instalación

```bash
deploy/aws/desplegar.sh crear                              # ≈ 15 min (RDS es lo más lento); muestra la IP fija
# apuntar el nombre a esa IP (en DuckDNS: escribir la IP y "update ip")
deploy/aws/desplegar.sh sitio kotoduo-interno.duckdns.org
deploy/aws/desplegar.sh instalar                           # migraciones, contenedores, respaldos, salud
deploy/aws/desplegar.sh demo                               # opcional: base de demostración
```

## Operación

| Tarea | Comando |
|---|---|
| Instalar una versión nueva | `deploy/aws/desplegar.sh instalar v1.3.0` (o `main`) |
| Ver estado | `deploy/aws/desplegar.sh estado` |
| Respaldo inmediato / probar restauración | `deploy/aws/desplegar.sh respaldo` · `verificar` |
| Ahorrar costos fuera de uso | `deploy/aws/desplegar.sh detener` · `iniciar` |
| Acceso rápido para una presentación | `deploy/aws/desplegar.sh acceso-rapido 1` y **después** `acceso-rapido 0` |
| Activar WhatsApp real (Meta) | Guardar `TOKEN=`, `PHONE_NUMBER_ID=` y `APP_SECRET=` en `~/.config/kotoduo-aws/whatsapp` (permisos 600) y ejecutar `deploy/aws/desplegar.sh whatsapp`: los sube a SSM como SecureString, genera el token de verificación y reinicia la API. Luego, en Meta, configurar el webhook `https://SITIO/api/whatsapp/webhook` con ese token y suscribir `messages`. Sin estos datos, la API usa el simulador |
| Dejar la demostración como recién instalada (antes de presentar) | `deploy/aws/desplegar.sh demo-restablecer BORRAR-TODO`: respalda en S3, **borra todos los datos** y recarga la demostración. Nunca con datos reales |
| Actualización automática | `deploy/aws/desplegar.sh auto 1` / `auto 0` · forzarla ya: `actualizar-ahora` |
| Eliminar todo | `deploy/aws/desplegar.sh borrar` (la base deja una copia final; el bucket de respaldos se conserva) |

`instalar` aplica solo las migraciones que faltan (quedan registradas en `public.migraciones_aplicadas`).
Antes de instalar en horario de trabajo, seguir `docs/PLAN_MANTENCION.md` (respaldo, validación de
coordinación, aviso al taller).

## Actualización automática desde GitHub

El servidor se actualiza solo, pero **únicamente con versiones publicadas y probadas**:

1. **Solo etiquetas de versión** (`v1.3.0`), nunca cada cambio que llega a `main`.
2. **Solo con CI en verde**: el servidor consulta la API pública de GitHub y exige que todas las
   comprobaciones de ese commit (pruebas, E2E en Chromium, Firefox y WebKit, e imagen) hayan pasado.
   Si alguna falló o sigue en curso, no instala y vuelve a intentarlo en la siguiente revisión.
3. **Respaldo a S3 antes** de aplicar migraciones.
4. **Vuelta atrás**: si la versión nueva no responde, reinstala la anterior. Si la nueva alcanzó a
   migrar la base, se restaura el respaldo del paso 3.
5. **Fuera del horario del taller**: revisa a las 22:00 y 3 minutos después de encender la máquina.
6. **Registro**: `/var/log/kotoduo-actualizacion.log` y `desplegar.sh estado` muestran qué versión
   quedó instalada y cuándo.

No usa credenciales de AWS ni de GitHub (el repositorio es público), por lo que funciona también con
las credenciales temporales de AWS Academy.

Para publicar una versión (después de la validación de coordinación, ver `docs/PLAN_MANTENCION.md`):

```bash
git tag -a v1.3.0 -m "Kotoduo 1.3.0"
git push origin v1.3.0      # esa noche el servidor la instala, si CI está en verde
```

## Seguridad en la nube

- Solo 80 (redirige a HTTPS) y 443 abiertos; la API no publica puertos.
- RDS sin IP pública; su grupo de seguridad acepta solo a la EC2.
- Conexión a la base con TLS (`sslmode=require`) y con la cuenta de mínimo privilegio `kotoduo_app`.
- Discos de la EC2 y de RDS cifrados; S3 cifrado y con acceso público bloqueado.
- IMDSv2 obligatorio en la EC2.
- **Acceso rápido**: entrega la contraseña de demostración a quien abra la página. En una dirección
  pública se activa solo durante una presentación con la base de demostración y se apaga al terminar.

## Privacidad (Ley 21.719)

Los datos quedan en la región `us-east-1` (Estados Unidos): es una transferencia internacional.
AWS actúa como encargado del tratamiento bajo su acuerdo de tratamiento de datos; el aviso de
privacidad de la app lo informa. Con WhatsApp activado, Meta también actúa como encargado: recibe solo el
número de quien aceptó y el texto del aviso.

## Costos de referencia

Con todo encendido, del orden de **USD 0,05 por hora** (EC2 `t3.small`, RDS `db.t3.micro`, 40 GB de
disco, IP pública y S3). Para el taller en producción, cotizar en la calculadora de AWS con instancias
reservadas o *Savings Plans*. `detener` apaga EC2 y RDS cuando no se usan; AWS vuelve a encender una
base detenida a los 7 días.

## AWS Academy (Learner Lab)

- Las credenciales vencen al cerrar la sesión del laboratorio; renovarlas antes de usar `desplegar.sh`.
- Al cerrar la sesión, la EC2 se detiene: **iniciar el laboratorio con anticipación** antes de usar el sistema.
- No se pueden crear roles: la EC2 usa `LabInstanceProfile`.
