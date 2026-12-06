# Manual de uso del sistema · Kotoduo

Guía para quien **pone en marcha y cuida** Kotoduo en el taller: encenderlo cada día, dejarlo listo la primera vez, conectar los teléfonos, respaldar los datos y resolver problemas. También describe **el flujo completo de trabajo** entre perfiles, para que la empresa adopte el sistema de forma ordenada.

> Las instrucciones de cada pantalla, por perfil, están en el [Manual de usuario](MANUAL_USUARIO.md). La instalación técnica detallada está en [IMPLEMENTACION.md](IMPLEMENTACION.md).

---

## 1. Qué se necesita

| Elemento | Requisito |
|---|---|
| **Equipo servidor** | Un PC con Linux (o macOS) que quede encendido durante la jornada. Con Docker: Docker Engine 24+ y Compose v2. Sin Docker: [uv](https://docs.astral.sh/uv/). |
| **Red** | Wi-Fi o red local del taller. Los teléfonos y PC deben estar en la misma red que el servidor. |
| **Dispositivos de los trabajadores** | Cualquier teléfono o PC con un navegador actualizado (Chrome, Edge, Firefox o Safari; probados en cada cambio). La app se puede instalar desde el navegador; no hace falta una tienda de aplicaciones. |
| **Personas** | Una persona con el perfil **Administración** que cree las cuentas y haga los respaldos. |

---

## 2. Encender y apagar el sistema

### Opción A · Con Docker (recomendada para el taller)
Desde la carpeta `kotoduo/`:

| Acción | Comando |
|---|---|
| Encender | `docker compose start` (la primera vez: `docker compose up -d --build`) |
| Revisar que funciona | `docker compose ps` → `db` y `api` en estado **healthy** |
| Apagar | `docker compose stop` |
| Ver qué está pasando | `docker compose logs -f api` |

Los contenedores tienen `restart: unless-stopped`: si el PC se reinicia, Kotoduo vuelve a encenderse solo.

### Opción B · Sin Docker (servidor local)
```bash
cd kotoduo
uv run python scripts/servidor_local.py --host 0.0.0.0
```
- Queda funcionando mientras la terminal esté abierta. Para apagarlo, presione **Ctrl+C**.
- `--host 0.0.0.0` permite entrar desde los teléfonos. Sin esta opción, solo funciona en el mismo PC.
- **No use `--reiniciar` en el día a día**: borra la base completa y carga datos de demostración.

### Comprobar que está en línea
Abra `http://localhost:8000/api/salud`. Debe responder `{"estado":"ok","version":"…"}` con la versión instalada.

---

## 3. Conectar los teléfonos y PC del taller

1. Averigüe la IP del servidor: en Linux, `ip addr`; busque algo como `192.168.1.10`.
2. **Recomendado: active HTTPS** una vez, en el servidor: `scripts/https_local.sh 192.168.1.10`. El script exporta `kotoduo-autoridad-local.crt`; instálelo en cada teléfono (Android: Ajustes → Seguridad → Instalar un certificado → Certificado de CA; iPhone: abrir el archivo, instalar el perfil y activar la confianza en Ajustes → General → Información → Ajustes de confianza de certificados). Detalle en [IMPLEMENTACION.md](IMPLEMENTACION.md), paso 3.6.
3. En el teléfono, conectado al mismo Wi-Fi, abra `https://192.168.1.10` (sin HTTPS: `http://192.168.1.10:8000`).
4. En el menú del navegador elija **Instalar app** o **Agregar a la pantalla de inicio**, ingrese y toque la campana → **Recibir avisos aunque la app esté cerrada**. Las notificaciones y la instalación completa requieren HTTPS.
5. Si no carga, revise que el cortafuegos del servidor permita los puertos **443 y 80** (o **8000** sin HTTPS).

Conviene fijar la IP del servidor en el router (reserva DHCP) para que la dirección no cambie.

---

## 4. Puesta en marcha (primera vez)

Pasos para dejar Kotoduo listo para trabajar con datos reales:

| # | Paso | Dónde |
|---|---|---|
| 1 | Crear el `.env` con contraseñas largas: `cp .env.example .env` y completar `POSTGRES_PASSWORD` y `APP_DB_PASSWORD` (se pueden generar con `openssl rand -base64 24`). | Terminal |
| 2 | Encender el sistema (sección 2). | Terminal |
| 3 | Crear la cuenta de administración: `docker compose run --rm -it api python -m app.cli crear-admin --identificador admin --nombre "Administración"`. Pide la contraseña por consola, sin guardarla en ningún archivo. | Terminal |
| 4 | Ingresar como `admin` y revisar las **áreas** productivas. Ya vienen Diseño, Bordado, Sublimación, Impresión gran formato, Confección, Grabado, Terminaciones, Instalación y Despacho; agregue las que falten. | Administración |
| 5 | Crear **una cuenta por persona**, con su perfil y su área habitual. No comparta cuentas: cada acción queda registrada con su autor. | Administración |
| 6 | Entregar a cada persona su usuario y contraseña inicial, y pedirle que la cambie en **Mi cuenta**. | En persona |
| 7 | Ingresar las órdenes vigentes (hoy en Excel) con **Nueva orden**. | Ventas / coordinación |

**Perfiles que se asignan:**

| Perfil | Para quién | Puede |
|---|---|---|
| Operación | Operarios de cada área | Ver Mi trabajo, iniciar, completar, detener y reanudar sus etapas, registrar producción, tomar trabajo libre de su área, dejar notas |
| Diseño | Diseñadores | Registrar versiones con imagen, aprobar o pedir corrección |
| Ventas | Quien recibe los pedidos | Crear y corregir órdenes, registrar diseños del cliente, materiales, registrar entregas |
| Coordinación | Encargada de producción | Todo lo de ventas, más planificar rutas, asignar responsables, ejecutar etapas y anular órdenes |
| Administración | Responsable del sistema | Todo lo anterior, más cuentas, áreas y bitácora |

---

## 5. Flujo de trabajo del taller

Así recorre una orden el sistema, de principio a fin:

```
 VENTAS            DISEÑO              COORDINACIÓN            OPERACIÓN               VENTAS/COORD.
 ─────────         ─────────           ──────────────          ──────────────          ─────────────
 Nueva orden  ──▶  Subir diseño     ─▶ Revisar ruta y     ──▶  Iniciar etapa      ──▶  Registrar
 (productos,       con imagen          responsables;           Registrar producción     entrega
  tallas,          Aprobar ✔ /         materiales              Completar etapa ──┐      (o Anular
  prioridad)       Pedir corrección ✖  disponibles             Reportar problema  │       con motivo)
                        │                                      ▲                  │
                        └── corrección ──▶ nueva versión        └── etapa siguiente ┘
```

0. **Al empezar a usar Kotoduo**, ventas importa los trabajos vigentes desde la planilla (Nueva orden → **Importar planilla**).
1. **Ventas** registra la orden. El tipo de trabajo carga la ruta de etapas habitual (administración define los tipos y sus rutas).
2. **Diseño** sube la imagen y la aprueba. Sin aprobación, nadie puede iniciar la producción.
3. **Coordinación** ajusta la ruta (etapas en orden, en paralelo o con traspaso parcial), asigna responsables, marca los materiales disponibles e imprime la **hoja de trabajo con QR** que acompaña al trabajo.
4. **Operación** ve el trabajo en **Mi trabajo** con la imagen del diseño, registra lo producido y completa su etapa. El trabajo pasa solo a la etapa siguiente y aparece en el teléfono del siguiente responsable.
5. Si surge un problema, el operario lo **reporta**. Coordinación recibe un aviso y lo ve en el tablero (indicador **Detenidas**), lo resuelve y la etapa se reanuda.
6. Con todas las etapas completadas, la orden queda **Lista para entregar**. Al registrar la entrega, la orden se cierra y queda solo para consulta.

### Rutina diaria sugerida

| Momento | Quién | Qué revisar |
|---|---|---|
| Inicio del turno | Coordinación | Tablero: **Detenidas**, **Atrasadas**, franja **Hoy y mañana**, vista **Por área** para repartir carga. |
| Inicio del turno | Operarios | **Mi trabajo** y **En mi área sin responsable**. |
| Durante el día | Operarios | Registrar producción cada cierto tiempo, no solo al final. Reportar problemas apenas ocurran. |
| Durante el día | Diseño | Mesa de diseño: versiones **por revisar**. |
| Fin del día | Coordinación | Registrar las entregas del día y revisar las notas. |
| Fin del día | Administración | Respaldo (sección 6). |

---

## 6. Respaldos y restauración

La base de datos contiene todo: órdenes, historial, imágenes de diseño y cuentas. **Respalde a diario** y guarde una copia fuera del PC (disco externo o nube de la empresa).

**Con Docker (recomendado: automático cada día):**
```bash
scripts/respaldo.sh             # crea respaldos/kotoduo-AAAAMMDD-HHMM.dump, lo comprueba y borra los de más de 30 días
scripts/respaldo.sh verificar   # restaura el último en una base de prueba y cuenta las órdenes

# Programarlo (una vez): crontab -e
0 21 * * * cd /opt/kotoduo && scripts/respaldo.sh >> respaldos/respaldo.log 2>&1
0 8 * * 1  cd /opt/kotoduo && scripts/respaldo.sh verificar >> respaldos/respaldo.log 2>&1

# Restauración (reemplaza los datos actuales)
docker compose exec -T db pg_restore -U kotoduo -d kotoduo --clean < respaldo_2026-11-27.dump
```

**Sin Docker (servidor local encendido):**
```bash
PG=.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PG/pg_dump -h ~/.local/share/kotoduo/pgdata -U postgres -d kotoduo -Fc > respaldo_$(date +%F).dump
```

- Los respaldos **no van cifrados**. Guárdelos en un lugar con acceso restringido.
- Pruebe restaurar un respaldo de vez en cuando: un respaldo que nunca se probó no es un respaldo.

---

## 7. Mantenimiento

Las tareas, responsables, frecuencias y herramientas están en el [plan de mantención](PLAN_MANTENCION.md). Resumen de los comandos:

| Tarea | Cómo |
|---|---|
| Actualizar la aplicación | Respaldar, reemplazar el código y ejecutar `docker compose up -d --build api`. |
| Aplicar una migración nueva | `docker compose exec -T db psql -U kotoduo -d kotoduo -v ON_ERROR_STOP=1 < database/migrations/00X_nombre.sql`, una vez y en orden. Respalde antes. |
| Verificar que todo funciona | `uv run pytest` (146 pruebas) y, con el servidor encendido, `uv run --script scripts/prueba_e2e.py` (29 recorridos y 4 de accesibilidad). En GitHub las pruebas corren solas en cada cambio. |
| Buscar vulnerabilidades en las dependencias | `uvx pip-audit -r requirements.txt` (mensual; Dependabot avisa cada semana) |
| Ver la versión instalada | `/api/salud` o **Mi cuenta** en la app |
| Revisar actividad sospechosa | Administración → **Bitácora de auditoría**: ingresos, cambios de perfil, contraseñas asignadas, anulaciones. |
| Consultar la base directamente | Con pgAdmin o `psql`. Con Docker: `127.0.0.1:5432`, usuario `kotoduo`. Sin Docker: en *Host* va la carpeta `~/.local/share/kotoduo/pgdata` y el usuario es `postgres`. Úselo solo para consultar: los cambios manuales se saltan la auditoría de la aplicación. |
| Ver la documentación de la API | `http://<servidor>:8000/api/docs` |

---

## 8. Buenas prácticas de seguridad

- **Una cuenta por persona** y nunca compartir contraseñas. El historial identifica a cada autor.
- **Desactivar** de inmediato las cuentas de quien deja la empresa. No se borran: su historial se conserva.
- **El archivo `.env`** contiene las contraseñas de la base: no lo copie, no lo envíe por correo y no lo suba a ningún repositorio.
- **HTTPS también dentro del taller:** con `scripts/https_local.sh` nadie en el Wi-Fi puede leer contraseñas ni sesiones. Guarde el equipo servidor en un lugar seguro: el volumen `caddy_data` contiene la clave de la autoridad local.
- **Uso fuera del taller:** si Kotoduo debe usarse desde fuera de la red local, publíquelo **solo detrás de HTTPS** (por ejemplo con Caddy o Nginx) y con `COOKIE_SECURE=true`. Sin HTTPS, las contraseñas viajan sin cifrar.
- **No registrar datos de contacto ni montos.** El sistema no los pide, por acuerdo con la empresa y por protección de datos (Ley 19.628).
- Mantenga el PC servidor con las actualizaciones del sistema operativo al día.

---

## 9. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| Nadie puede entrar; el navegador dice "no se puede acceder" | El sistema está apagado o el PC servidor está apagado o desconectado. | Encender (sección 2) y comprobar `/api/salud`. |
| Funciona en el PC servidor, pero no en los teléfonos | Red distinta, cortafuegos, o servidor local sin `--host 0.0.0.0`. | Misma Wi-Fi, abrir el puerto 8000, iniciar con `--host 0.0.0.0`. |
| La IP cambió y los íconos del teléfono no abren | El router asignó otra IP al servidor. | Fijar la IP en el router (reserva DHCP). |
| El login no mantiene la sesión | `COOKIE_SECURE=true` usando `http://`. | En red local sin HTTPS use `COOKIE_SECURE=false`. |
| "Demasiados intentos fallidos" | 5 fallos desde el mismo teléfono (15 min) o demora creciente si hay fallos desde muchos equipos. | Esperar lo que indica el mensaje, o que administración asigne una contraseña nueva. |
| El teléfono dice "La conexión no es privada" | Falta el certificado de la autoridad local en ese teléfono. | Instalar `kotoduo-autoridad-local.crt` (sección 3). |
| No llegan notificaciones | Se entra por `http://` o el teléfono no dio permiso. | Entrar por `https://`, campana → **Recibir avisos…** y permitir. |
| La importación muestra errores | Datos de la planilla que no cumplen las reglas (fecha, cantidad, tipo inexistente, código repetido). | Corregir las filas indicadas en Excel y volver a elegir el archivo; nada se guarda hasta que no haya errores. |
| Una persona olvidó su contraseña | — | Administración → **Asignar contraseña** en su fila. |
| Se perdió la cuenta de administración | — | `docker compose run --rm -it api python -m app.cli crear-admin --identificador admin2 --nombre "Administración"`. |
| `api` se reinicia una y otra vez | Contraseña de la base cambiada en `.env` después de instalar. | Ver la tabla de problemas de [IMPLEMENTACION.md](IMPLEMENTACION.md). |
| "El archivo supera 5 MB" al subir un diseño | Límite de seguridad. | Exportar el diseño en menor resolución o como JPEG o PDF. |
| Una etapa no se puede iniciar | Falta aprobación de diseño, materiales o etapas anteriores. | El motivo aparece bajo el botón; ver la sección 9 del [Manual de usuario](MANUAL_USUARIO.md). |

---

## 10. Glosario técnico breve

| Término | Significado |
|---|---|
| **Servidor** | El PC donde corre Kotoduo: la aplicación (Uvicorn + FastAPI) y la base de datos (PostgreSQL 16). |
| **Migración** | Archivo SQL numerado que crea o cambia la estructura de la base. Se aplican en orden y nunca se editan. |
| **Respaldo (.dump)** | Copia completa de la base de datos que permite recuperarla. |
| **Sesión** | El periodo en que una persona queda conectada después de ingresar (10 horas por defecto). |
| **Bitácora de auditoría** | Registro inalterable de las acciones administrativas y de seguridad. |
| **HTTPS** | Conexión cifrada. Necesaria si el sistema se usa fuera de la red del taller. |
