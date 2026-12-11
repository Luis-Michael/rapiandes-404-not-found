"""Validación y mensajes seguros para las operaciones de Gemini."""
import os
from io import BytesIO
from math import isfinite

from PIL import Image, ImageOps, UnidentifiedImageError

LIMITE_IMAGEN = 8_000_000
MAX_PIXELES = 16_000_000
TIPOS_IMAGEN = {'PNG': 'image/png', 'JPEG': 'image/jpeg'}


def preparar_imagen(datos: bytes, mime: str) -> bytes:
    """Verifica el formato real y normaliza la imagen sin conservar metadatos."""
    if not datos or len(datos) > LIMITE_IMAGEN:
        raise ValueError('La imagen debe pesar como máximo 8 MB y tener contenido.')
    try:
        with Image.open(BytesIO(datos)) as imagen:
            if TIPOS_IMAGEN.get(imagen.format) != mime or mime not in TIPOS_IMAGEN.values():
                raise ValueError('El archivo debe ser un PNG o JPEG válido que coincida con su formato declarado.')
            if imagen.width * imagen.height > MAX_PIXELES:
                raise ValueError('La imagen supera el límite de 16 megapíxeles.')
            imagen.verify()
        with Image.open(BytesIO(datos)) as imagen:
            corregida = ImageOps.exif_transpose(imagen)
            corregida.thumbnail((2000, 2000), Image.Resampling.LANCZOS)
            salida = BytesIO()
            sin_metadatos = Image.new('RGB', corregida.size, 'white')
            rgba = corregida.convert('RGBA')
            sin_metadatos.paste(rgba, mask=rgba.getchannel('A'))
            sin_metadatos.save(salida, format='JPEG', quality=92)
            return salida.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as error:
        raise ValueError('No se pudo leer la imagen. Carga un PNG o JPEG íntegro.') from error


def error_gemini(error: Exception) -> str:
    """Clasifica el error sin devolver al usuario el mensaje del proveedor."""
    detalle = f'{type(error).__name__} {error}'.upper()
    codigo = getattr(error, 'status_code', None) or getattr(error, 'code', None)
    if codigo == 429 or any(t in detalle for t in ('429', 'RESOURCE_EXHAUSTED', 'QUOTA')):
        return 'Gemini alcanzó el límite de cuota o solicitudes. Espera y vuelve a intentar.'
    if codigo in (401, 403) or any(t in detalle for t in ('API_KEY', 'PERMISSION_DENIED', 'UNAUTHENTICATED',
                                                          'API KEY NOT VALID', 'INVALID API KEY', 'API KEY INVALID')):
        return 'Gemini rechazó la clave o sus permisos. Revisa la configuración de la sesión.'
    if any(t in detalle for t in ('TIMEOUT', 'TIMED OUT', 'CONNECTION', 'UNAVAILABLE', '503', '504')):
        return 'No se pudo conectar con Gemini. Comprueba tu conexión y vuelve a intentar.'
    if any(t in detalle for t in ('GRAPHRECURSION', 'RECURSIONLIMIT')):
        return 'La consulta requirió demasiadas operaciones. Divide la solicitud en pasos más pequeños.'
    return 'No se pudo completar la operación con Gemini. Revisa la configuración e inténtalo de nuevo.'


def tarifa_referencia(nombre: str, valor: float) -> float:
    try:
        tarifa = float(os.getenv(nombre, str(valor)))
        if tarifa >= 0 and isfinite(tarifa):
            return tarifa
    except ValueError:
        pass
    return valor
