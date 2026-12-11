"""Casos de uso deterministas compartidos por el planificador y las herramientas."""
import json
import uuid

from pydantic import ValidationError

from .config import OUTPUT
from .geography import grafo, matriz
from .maps import crear_mapa
from .models import Solicitud
from .persistence import registrar as registrar
from .routing import optimizar


def errores_validacion(error: ValidationError) -> list[str]:
    """Describe los campos inválidos sin mostrar el contenido ingresado."""
    traducciones = {
        'missing': 'Indica este dato.',
        'model_type': 'Selecciona un punto válido.',
        'literal_error': 'Selecciona una opción válida.',
        'float_type': 'Indica un número válido.',
        'string_type': 'Indica un texto válido.',
        'string_pattern_mismatch': 'Verifica el formato.',
        'too_short': 'Agrega al menos un pedido.',
        'too_long': 'El máximo es cinco pedidos.',
        'extra_forbidden': 'Este campo no forma parte de la solicitud.',
        'date_from_datetime_parsing': 'Indica una fecha válida.',
    }
    mensajes = []
    for detalle in error.errors(include_url=False, include_input=False, include_context=False):
        ubicacion = '.'.join(str(item + 1) if isinstance(item, int) else str(item)
                             for item in detalle['loc'])
        campo = ubicacion[:100] or 'Solicitud'
        mensaje = traducciones.get(detalle['type'], detalle['msg'].removeprefix('Value error, '))
        mensajes.append(f'{campo} · {mensaje}')
    return mensajes


def calcular(datos):
    solicitud = Solicitud.model_validate(datos)
    validar_horario(solicitud)
    puntos = [solicitud.origen.model_dump()]
    for pedido in solicitud.pedidos:
        puntos.extend((pedido.recogida.model_dump(), pedido.entrega.model_dump()))

    distancias, nodos = matriz(puntos)
    pedidos = [pedido.model_dump() for pedido in solicitud.pedidos]
    argumentos = (pedidos, distancias, solicitud.vehiculo, solicitud.hora_inicio)
    exacto = optimizar(*argumentos)
    heuristica = optimizar(*argumentos, exacto=False)
    resultado = {
        'solicitud': solicitud.model_dump(mode='json'),
        'exacto': exacto,
        'heuristica': heuristica,
    }
    if not exacto['factible']:
        resultado['mensaje'] = (
            'No hay una ruta factible con estos datos. Avisa a soporte para reasignar el pedido (Políticas §5).'
        )
        return resultado

    identificador = 'RUTA-' + uuid.uuid4().hex[:12].upper()
    resultado.update(id=identificador, mapa=f'{identificador}.html')
    mapa = crear_mapa(grafo(), nodos, puntos, exacto['resultado']['pasos'])
    ruta_mapa = OUTPUT / resultado['mapa']
    ruta_json = OUTPUT / f'{identificador}.json'
    try:
        mapa.save(ruta_mapa)
        ruta_json.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError as error:
        for archivo in (ruta_mapa, ruta_json):
            try:
                archivo.unlink(missing_ok=True)
            except OSError:
                pass
        raise ValueError('No se pudieron guardar los archivos de la ruta.') from error
    return resultado


def validar_horario(solicitud):
    if solicitud.vehiculo == 'bicicleta':
        raise ValueError('El grafo disponible valida recorridos de moto. Se requiere una red ciclable verificada.')
    horas, minutos = map(int, solicitud.hora_inicio.split(':'))
    hora = horas * 60 + minutos
    if not (690 <= hora < 910 or 1080 <= hora < 1330):
        raise ValueError('No se asignan pedidos fuera del turno o en sus últimos 20 minutos (Manual §2).')
    if solicitud.fecha.weekday() in (4, 5) and hora >= 1140:
        raise ValueError('El viernes y sábado desde las 19:00 requieren validar tramos a pie (Manual §3).')
