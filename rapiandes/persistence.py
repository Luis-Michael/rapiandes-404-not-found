"""Registro local de rutas en el formato JSON por línea de la entrega académica."""
import json
import os
from datetime import datetime
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from filelock import FileLock, Timeout

from .config import OUTPUT
from .models import Solicitud

ARCHIVO_REGISTRO = OUTPUT / 'registro_rutas.txt'


def validar_registro(resultado, nombre, vehiculo):
    faltan = []
    if not isinstance(nombre, str) or not nombre.strip():
        faltan.append('nombre del repartidor')
    if vehiculo not in ('moto', 'bicicleta'):
        faltan.append('vehículo (moto o bicicleta)')
    if faltan:
        return {'ok': False, 'falta': faltan}
    if len(nombre.strip()) > 100 or any(ord(c) < 32 or c == '|' for c in nombre):
        return {'ok': False, 'error': 'Nombre del repartidor inválido.'}
    try:
        ruta = resultado['exacto']['resultado']
        if not resultado['id'] or not resultado['exacto']['factible'] or not ruta:
            raise ValueError
        solicitud = Solicitud.model_validate(resultado['solicitud'])
        if len(ruta['pasos']) != 2 * len(solicitud.pedidos):
            raise ValueError
        for campo in ('km', 'minutos', 'pago_usd'):
            if type(ruta[campo]) not in (int, float) or not isfinite(ruta[campo]) or ruta[campo] < 0:
                raise ValueError
    except (KeyError, TypeError, ValueError):
        return {'ok': False, 'error': 'Se requiere una ruta factible calculada por el sistema.'}
    if solicitud.vehiculo != vehiculo:
        return {'ok': False, 'error': 'El vehículo no coincide con la ruta calculada.'}
    return {'ok': True}


def _leer(archivo):
    texto = archivo.read_text(encoding='utf-8') if archivo.exists() else ''
    filas, omitidas = [], 0
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        try:
            fila = json.loads(linea)
        except json.JSONDecodeError:
            omitidas += 1
            continue
        if isinstance(fila, dict) and isinstance(fila.get('id'), str):
            filas.append(fila)
        else:
            omitidas += 1
    return texto, filas, omitidas


def historial(archivo=None):
    archivo = Path(archivo) if archivo is not None else ARCHIVO_REGISTRO
    # El reemplazo atómico permite leer la versión completa anterior o la nueva.
    try:
        _, filas, omitidas = _leer(archivo)
    except (OSError, UnicodeError) as error:
        raise ValueError('No se pudo leer el registro de rutas.') from error
    return list(reversed(filas)), omitidas


def _reemplazar(archivo, contenido):
    temporal = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                dir=archivo.parent, delete=False) as salida:
            temporal = Path(salida.name)
            salida.write(contenido)
        os.replace(temporal, archivo)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)


def registrar(resultado, nombre, vehiculo, confirmado=False, archivo=None):
    if confirmado is not True:
        return {'ok': False, 'falta': ['confirmación explícita del usuario para registrar']}
    validacion = validar_registro(resultado, nombre, vehiculo)
    if not validacion['ok']:
        return validacion

    archivo = Path(archivo) if archivo is not None else ARCHIVO_REGISTRO
    identificador = resultado['id']
    registro = {
        'id': identificador,
        'fecha_hora': datetime.now(ZoneInfo('America/Guayaquil')).isoformat(),
        'fecha_reparto': resultado['solicitud']['fecha'],
        'repartidor': nombre.strip(),
        'vehiculo': vehiculo,
        'pedidos': resultado['solicitud']['pedidos'],
        **resultado['exacto']['resultado'],
    }
    try:
        with FileLock(str(archivo) + '.lock', timeout=5):
            texto, filas, _ = _leer(archivo)
            if any(fila['id'] == identificador for fila in filas):
                return {'ok': True, 'id': identificador, 'duplicado': True}
            separador = '\n' if texto and not texto.endswith('\n') else ''
            _reemplazar(archivo, texto + separador + json.dumps(registro, ensure_ascii=False) + '\n')
    except (OSError, Timeout, UnicodeError):
        return {'ok': False, 'error': 'No se pudo guardar el registro. Revisa el acceso a la carpeta de salidas.'}
    return {'ok': True, 'id': identificador, 'archivo': archivo.name}
