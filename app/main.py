"""Punto de entrada de la API y del frontend de Kotoduo."""

import asyncio
import contextlib
from contextlib import asynccontextmanager
import logging
from pathlib import Path
import re
import secrets

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
import psycopg
from psycopg import errors

from . import VERSION, despachador
from .config import Config
from .db import crear_pool
from .routers import admin, auth, avisos, importacion, indicadores, operacion, ordenes, whatsapp
from .whatsapp import crear_proveedor

log = logging.getLogger("kotoduo")
ESTATICOS = Path(__file__).parent / "static"

# Visor 3D (model-viewer): 'wasm-unsafe-eval' permite compilar WebAssembly (decodificador de mallas
# de three.js) sin habilitar eval de JavaScript; el hash autoriza solo la hoja de estilos fija
# que model-viewer inserta en su componente.
CSP = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
       "style-src 'self' 'sha256-yhlpZVZMy2vXExwTGihUWVSrOxyhMuvj+Ygg7pyBWek='; img-src 'self' data:; "
       "connect-src 'self'; worker-src 'self'; manifest-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
       "form-action 'self'; object-src 'none'")
# Los SVG de la marca traen su propio <style> (degradados del logo). Con la política de la app, WebKit los
# dibujaba sin estilo y lo anotaba como error en la página: un SVG lleva una política propia, que permite
# sus estilos internos y nada más (ni scripts ni recursos externos).
CSP_SVG = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'"


class LimiteCuerpo:
    """Rechaza cuerpos mayores que `maximo` bytes.

    Revisa Content-Length y además cuenta los bytes que realmente llegan, porque una solicitud
    con Transfer-Encoding: chunked no declara su tamaño (hallazgo de auditoría AUD-01).
    """

    def __init__(self, app, maximo: int, excepciones: tuple[tuple[str, int], ...] = ()):
        self.app, self.maximo = app, maximo
        # Rutas con un límite propio (p. ej., subida de archivos de diseño).
        self.excepciones = [(re.compile(patron), limite) for patron, limite in excepciones]

    def _limite(self, scope) -> int:
        if scope.get("method") == "POST":
            for patron, limite in self.excepciones:
                if patron.fullmatch(scope.get("path", "")):
                    return limite
        return self.maximo

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        maximo = self._limite(scope)
        largo = dict(scope["headers"]).get(b"content-length")
        if largo is not None and (not largo.isdigit() or int(largo) > maximo):
            return await JSONResponse({"detail": "Solicitud demasiado grande"}, status_code=413)(scope, receive, send)

        recibido = 0
        cortado = False   # se superó el límite y ya respondimos 413
        iniciado = False  # la aplicación ya empezó a responder

        async def enviar(mensaje):
            nonlocal iniciado
            if cortado:
                return  # la respuesta 413 ya se envió; se descarta la de la aplicación
            if mensaje["type"] == "http.response.start":
                iniciado = True
            await send(mensaje)

        async def recibir_contando():
            nonlocal recibido, cortado
            if cortado:
                return {"type": "http.disconnect"}
            mensaje = await receive()
            if mensaje["type"] == "http.request":
                recibido += len(mensaje.get("body", b""))
                if recibido > maximo and not iniciado:
                    # No se lanza una excepción: FastAPI la convertiría en 400 "error al parsear".
                    cortado = True
                    await JSONResponse({"detail": "Solicitud demasiado grande"}, status_code=413)(
                        scope, receive, send)
                    return {"type": "http.disconnect"}
            return mensaje

        try:
            await self.app(scope, recibir_contando, enviar)
        except Exception:
            if not cortado:
                raise


def crear_app(config: Config | None = None) -> FastAPI:
    config = config or Config.desde_entorno()

    @asynccontextmanager
    async def ciclo(app: FastAPI):
        app.state.pool = crear_pool(config.database_url)
        tarea = None
        if config.despachador and app.state.whatsapp.nombre != "apagado":
            tarea = asyncio.create_task(despachador.ciclo(app.state.pool, app.state.whatsapp))
        try:
            yield
        finally:
            if tarea:
                tarea.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tarea
            app.state.pool.close()

    app = FastAPI(title="Kotoduo", version=VERSION, lifespan=ciclo,
                  docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    app.state.config = config
    app.state.whatsapp = crear_proveedor(config)
    # En modo simulado no hay App Secret de Meta: el simulador firma con uno propio de este proceso.
    app.state.secreto_whatsapp = config.whatsapp_app_secret or (
        secrets.token_hex(32) if config.whatsapp_proveedor == "simulado" else None)

    @app.middleware("http")
    async def cabeceras_seguridad(request: Request, call_next):
        respuesta = await call_next(request)
        h = respuesta.headers
        if not request.url.path.startswith("/api/docs"):
            h.setdefault("Content-Security-Policy",  # un archivo de diseño trae su propia política
                         CSP_SVG if request.url.path.endswith(".svg") else CSP)
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        # Aislamiento entre orígenes (recomendado por OWASP ZAP): la página solo incorpora recursos
        # propios y sus archivos no pueden incrustarse desde otros sitios.
        if not request.url.path.startswith("/api/docs"):
            h["Cross-Origin-Embedder-Policy"] = "require-corp"
        h["Cross-Origin-Resource-Policy"] = "same-origin"
        if config.cookie_secure:
            h["Strict-Transport-Security"] = "max-age=31536000"
        if request.url.path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")
        else:
            # La página y sus archivos se revalidan siempre (ETag → 304 si no cambiaron):
            # después de actualizar la app, los navegadores cargan la versión nueva sin recargar a la fuerza.
            h.setdefault("Cache-Control", "no-cache")
        return respuesta

    app.add_middleware(LimiteCuerpo, maximo=config.max_body_bytes,
                       excepciones=((r"/api/disenos/\d+/archivos", config.max_archivo_bytes + 1024),
                                    (r"/api/ordenes/importar", config.max_importacion_bytes)))

    # -------- errores de BD → respuestas HTTP comprensibles, sin filtrar detalles internos
    @app.exception_handler(psycopg.Error)
    async def error_bd(request: Request, exc: psycopg.Error):
        diag = exc.diag
        propio = diag.constraint_name is None and diag.message_primary  # mensajes RAISE de nuestras funciones
        if isinstance(exc, errors.UniqueViolation):
            return JSONResponse({"detail": "Ya existe un registro con ese código o identificador"}, status_code=409)
        if isinstance(exc, errors.ForeignKeyViolation):
            return JSONResponse({"detail": "Registro relacionado inexistente o en uso"}, status_code=409)
        if isinstance(exc, errors.InsufficientPrivilege):
            mensaje = diag.message_primary if propio and not diag.message_primary.startswith("permission denied") \
                else "Operación no permitida"
            return JSONResponse({"detail": mensaje}, status_code=403)
        if isinstance(exc, errors.NoDataFound):
            return JSONResponse({"detail": diag.message_primary or "No encontrado"}, status_code=404)
        if isinstance(exc, errors.CheckViolation):
            mensaje = diag.message_primary if propio else "Los datos no cumplen las reglas del sistema"
            return JSONResponse({"detail": mensaje}, status_code=409)
        if isinstance(exc, (errors.LockNotAvailable, errors.QueryCanceled)):
            return JSONResponse({"detail": "La operación tardó demasiado; intenta nuevamente"}, status_code=503)
        log.exception("Error de base de datos no controlado")
        return JSONResponse({"detail": "Error interno"}, status_code=500)

    @app.exception_handler(RequestValidationError)
    async def error_validacion(request: Request, exc: RequestValidationError):
        campos = []
        for e in exc.errors():
            ruta = ".".join(str(p) for p in e.get("loc", ()) if p != "body")
            campos.append({"campo": ruta, "mensaje": e.get("msg", "")})
        return JSONResponse({"detail": "Datos no válidos", "campos": campos}, status_code=422)

    app.include_router(auth.router)
    app.include_router(importacion.router)  # antes que /ordenes/{orden_id}
    app.include_router(ordenes.router)
    app.include_router(operacion.router)
    app.include_router(admin.router)
    app.include_router(indicadores.router)
    app.include_router(avisos.router)
    app.include_router(whatsapp.router)

    @app.get("/api/salud", tags=["operación"])
    def salud(request: Request) -> dict:
        with request.app.state.pool.connection() as conn:
            conn.execute("SELECT 1")
        return {"estado": "ok", "version": VERSION}

    # Solo los archivos estáticos se comprimen (el visor 3D baja de ~1 MB a ~280 KB). Las respuestas
    # de la API no, para no exponer datos de sesión a ataques de compresión (BREACH).
    app.mount("/static", GZipMiddleware(StaticFiles(directory=ESTATICOS), minimum_size=1024), name="static")

    @app.get("/", include_in_schema=False)
    def inicio() -> FileResponse:
        return FileResponse(ESTATICOS / "index.html")

    # El service worker se sirve desde la raíz para controlar toda la app (no solo /static/).
    # Lleva la versión de la app: al actualizar el servidor, los teléfonos renuevan su copia.
    trabajador = (ESTATICOS / "sw.js").read_text(encoding="utf-8").replace("__VERSION__", VERSION)

    @app.get("/sw.js", include_in_schema=False)
    def service_worker() -> Response:
        return Response(trabajador, media_type="text/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

    return app
