"""Estado independiente de los widgets que Streamlit limpia al cambiar de sección."""
import copy
import json
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import streamlit as st

from rapiandes.config import EMBED_MODEL, MODEL, ROOT
from rapiandes.geography import buscar_direccion, coordenadas_punto, fichas, normalizar, parroquia
from rapiandes.models import Solicitud

MAX_PEDIDOS = 5


def pedido_vacio():
    return {'id_edicion': uuid4().hex, 'codigo': '', 'recogida': None,
            'entrega': None, 'tipo': None, 'listo_min': None}


def nuevo_borrador():
    fecha = datetime.now(ZoneInfo('America/Guayaquil')).date().isoformat()
    return {'fecha': fecha, 'origen': None, 'hora_inicio': None, 'vehiculo': 'moto',
            'compartimentos_separados': False, 'pedidos': [pedido_vacio()]}


def escenario_demo():
    return json.loads((ROOT / 'datos_adicionales/escenario_demo.json').read_text(encoding='utf-8'))


@dataclass
class Estado:
    clave: str = field(default_factory=lambda: os.getenv('GOOGLE_API_KEY', '').strip())
    conexion: str | None = None
    agente: object | None = None
    firma_agente: tuple | None = None
    thread: str = field(default_factory=lambda: uuid4().hex)
    mensajes: list = field(default_factory=list)
    mostrar_herramientas: bool = False
    ruta: dict | None = None
    revision_ruta: int = 0
    ruta_del_chat: bool = False
    borrador: dict = field(default_factory=nuevo_borrador)
    revision_borrador: int = 0
    borrador_demo: bool = False
    puntos_confirmados: list = field(default_factory=list)
    resultado_geocodificacion: dict | None = None
    revision_comanda: int = 0
    huella_imagen: str | None = None
    nombre_imagen: str | None = None
    imagen: bytes | None = None
    comanda: dict | None = None
    comanda_confirmada: dict | None = None


def estado_sesion():
    if 'rapiandes' not in st.session_state:
        st.session_state.rapiandes = Estado()
    return st.session_state.rapiandes


def ir_a(seccion):
    st.session_state.destino_navegacion = seccion


def limpiar_comanda(estado):
    estado.revision_comanda += 1
    estado.huella_imagen = None
    estado.nombre_imagen = None
    estado.imagen = None
    estado.comanda = None
    estado.comanda_confirmada = None
    if estado.agente:
        estado.agente.contexto(estado.thread).comanda = None


def nueva_conversacion(estado):
    if estado.agente:
        estado.agente.nueva_conversacion(estado.thread)
    estado.thread = uuid4().hex
    estado.mensajes.clear()
    limpiar_comanda(estado)
    if estado.ruta_del_chat:
        estado.ruta = None
        estado.ruta_del_chat = False


def invalidar_agente(estado, *, conservar_imagen=False):
    imagen = (estado.imagen, estado.nombre_imagen, estado.huella_imagen)
    nueva_conversacion(estado)
    if conservar_imagen:
        estado.imagen, estado.nombre_imagen, estado.huella_imagen = imagen
    estado.agente = None
    estado.firma_agente = None
    estado.conexion = None


def cambiar_clave(estado, clave):
    clave = clave.strip()
    if clave != estado.clave:
        invalidar_agente(estado)
        estado.clave = clave


def agente_sesion(estado):
    from rapiandes.agents import Asistente
    from rapiandes.knowledge import firma_fuentes

    firma = (MODEL, EMBED_MODEL, firma_fuentes())
    if estado.agente is None or estado.firma_agente != firma:
        if estado.agente is not None:
            invalidar_agente(estado, conservar_imagen=True)
        estado.agente = Asistente(estado.clave)
        estado.firma_agente = firma
        if estado.ruta:
            estado.agente.incorporar_ruta(estado.ruta, estado.thread)
    estado.agente.puntos_confirmados = estado.puntos_confirmados
    return estado.agente


def usar_resultado(estado, resultado, *, desde_chat=False):
    estado.ruta = resultado
    estado.revision_ruta += 1
    estado.ruta_del_chat = desde_chat
    if estado.agente and not desde_chat:
        estado.agente.incorporar_ruta(resultado, estado.thread)


def cargar_borrador(estado, datos, *, demo=False):
    borrador = Solicitud.model_validate(datos).model_dump(mode='json')
    for pedido in borrador['pedidos']:
        pedido['id_edicion'] = uuid4().hex
    estado.borrador = borrador
    estado.revision_borrador += 1
    estado.borrador_demo = demo


def datos_borrador(estado):
    return {**estado.borrador, 'pedidos': [
        {k: v for k, v in pedido.items() if k != 'id_edicion'} for pedido in estado.borrador['pedidos']
    ]}


def quitar_pedido(estado, id_pedido):
    pedidos = estado.borrador['pedidos']
    if len(pedidos) > 1:
        pedidos[:] = [pedido for pedido in pedidos if pedido['id_edicion'] != id_pedido]


def agregar_pedido(estado):
    pedidos = estado.borrador['pedidos']
    if len(pedidos) < MAX_PEDIDOS:
        pedidos.append(pedido_vacio())


def minutos_desde_salida(comanda, borrador):
    preparacion = comanda.get('preparacion_min')
    hora = comanda.get('hora_comanda')
    fecha = comanda.get('fecha')
    if preparacion is None or not hora or not fecha or not borrador.get('hora_inicio'):
        return None
    for formato in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y'):
        try:
            dia_comanda = datetime.strptime(fecha.strip(), formato).date()
            break
        except ValueError:
            continue
    else:
        return None
    if dia_comanda != date.fromisoformat(borrador['fecha']):
        return None
    try:
        comanda_hhmm = datetime.strptime(hora.strip(), '%H:%M')
        salida_hhmm = datetime.strptime(borrador['hora_inicio'], '%H:%M')
    except ValueError:
        return None
    minutos = max(0, preparacion + (comanda_hhmm - salida_hhmm).total_seconds() / 60)
    return minutos if minutos <= 240 else None


def importar_comanda(estado):
    """Completa un pedido con campos confirmados, dejando abiertos los puntos ambiguos."""
    comanda = estado.comanda_confirmada
    if not comanda:
        raise ValueError('Confirma los datos de la comanda antes de enviarla al planificador.')
    codigo = (comanda.get('codigo') or '').strip()
    if codigo and not re.fullmatch(r'RA-[A-Za-z0-9-]{1,30}', codigo):
        raise ValueError('Corrige el código de la comanda. Debe seguir el formato RA-2041.')
    borrador = copy.deepcopy(estado.borrador)
    pedidos = borrador['pedidos']
    pedido = next((p for p in pedidos if codigo and p['codigo'].casefold() == codigo.casefold()), None)
    if pedido is None:
        pedido = next((p for p in pedidos if not any(p[k] for k in ('codigo', 'recogida', 'entrega', 'tipo'))
                       and p['listo_min'] is None), None)
    if pedido is None:
        if len(pedidos) == MAX_PEDIDOS:
            raise ValueError('El borrador ya tiene cinco pedidos. Elimina uno antes de incorporar la comanda.')
        pedido = pedido_vacio()
        pedidos.append(pedido)

    restaurante = normalizar(comanda.get('restaurante') or '').strip()
    coincidencias = [ficha for ficha in fichas() if normalizar(ficha['nombre']) == restaurante]
    direccion = buscar_direccion(comanda.get('direccion_entrega') or '', permitir_externo=False)
    candidatos = direccion['candidatos']
    tipo = normalizar(comanda.get('tipo') or '').strip()
    if codigo:
        pedido['codigo'] = codigo
    if len(coincidencias) == 1:
        pedido['recogida'] = coordenadas_punto(coincidencias[0])
    if len(candidatos) == 1 and parroquia(candidatos[0]):
        pedido['entrega'] = coordenadas_punto(candidatos[0])
    if tipo in ('caliente', 'fria', 'helada'):
        pedido['tipo'] = tipo
    restantes = minutos_desde_salida(comanda, borrador)
    if restantes is not None:
        pedido['listo_min'] = restantes
    estado.borrador = borrador
    estado.revision_borrador += 1
