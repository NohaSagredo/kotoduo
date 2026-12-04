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
| Eliminar todo | `deploy/aws/desplegar.sh borrar` (la base deja una copia final; el bucket de respaldos se conserva) |

`instalar` aplica solo las migraciones que faltan (quedan registradas en `public.migraciones_aplicadas`).
Antes de instalar en horario de trabajo, seguir `docs/PLAN_MANTENCION.md` (respaldo, validación de
coordinación, aviso al taller).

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
privacidad de la app lo informa.

## Costos de referencia

Con todo encendido, del orden de **USD 0,05 por hora** (EC2 `t3.small`, RDS `db.t3.micro`, 40 GB de
disco, IP pública y S3). Para el taller en producción, cotizar en la calculadora de AWS con instancias
reservadas o *Savings Plans*. `detener` apaga EC2 y RDS cuando no se usan; AWS vuelve a encender una
base detenida a los 7 días.

## AWS Academy (Learner Lab)

- Las credenciales vencen al cerrar la sesión del laboratorio; renovarlas antes de usar `desplegar.sh`.
- Al cerrar la sesión, la EC2 se detiene: **iniciar el laboratorio con anticipación** antes de usar el sistema.
- No se pueden crear roles: la EC2 usa `LabInstanceProfile`.
