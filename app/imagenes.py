"""Tratamiento de las imágenes de diseño al subirlas.

1. Se decodifican y se vuelven a codificar: así se descartan los metadatos (EXIF con la ubicación
   GPS del teléfono, XMP, comentarios, miniaturas incrustadas) y cualquier dato añadido al final
   del archivo. Solo se conserva el perfil de color, que no identifica a nadie.
2. Se genera una copia reducida para el taller (lado mayor de LADO_VISTA px): el operario ve lo
   que necesita para producir y el original en alta resolución queda para diseño, ventas,
   coordinación y administración (protección del trabajo del cliente, Ley 17.336).

Se rechazan las imágenes con demasiados píxeles antes de decodificarlas ("bombas de
descompresión": pocos KB que al abrirse ocupan gigabytes de memoria).
"""

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

LADO_VISTA = 1200
MAX_PIXELES = 40_000_000  # ~ 6300 × 6300: más que cualquier lámina de producción
FORMATO = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}


class ImagenInvalida(ValueError):
    """La imagen no se puede usar; el mensaje es apto para mostrar al usuario."""


def _codificar(img: Image.Image, formato: str, icc: bytes | None) -> bytes:
    salida = BytesIO()
    opciones: dict = {"icc_profile": icc} if icc else {}
    if formato == "JPEG":
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        opciones.update(quality=92, optimize=True)
    elif formato == "WEBP":
        opciones.update(quality=92, method=4)
    else:
        opciones.update(optimize=True)
    img.save(salida, formato, **opciones)
    return salida.getvalue()


def procesar(contenido: bytes, tipo: str) -> tuple[bytes, bytes | None]:
    """Devuelve (imagen sin metadatos, copia reducida o None si ya es pequeña)."""
    formato = FORMATO[tipo]
    try:
        with Image.open(BytesIO(contenido)) as original:
            if original.format != formato:
                raise ImagenInvalida("El contenido no corresponde al formato declarado")
            if original.width * original.height > MAX_PIXELES:
                raise ImagenInvalida("La imagen tiene demasiados píxeles (máximo 40 megapíxeles)")
            original.load()
            icc = original.info.get("icc_profile")
            # La orientación del EXIF se aplica a los píxeles antes de descartar el EXIF.
            img = ImageOps.exif_transpose(original)
    except ImagenInvalida:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as e:
        raise ImagenInvalida("La imagen está dañada o no se puede leer") from e

    limpia = _codificar(img, formato, icc)
    vista = None
    if max(img.size) > LADO_VISTA:
        reducida = img.copy()
        reducida.thumbnail((LADO_VISTA, LADO_VISTA), Image.Resampling.LANCZOS)
        vista = _codificar(reducida, formato, icc)
    return limpia, vista
