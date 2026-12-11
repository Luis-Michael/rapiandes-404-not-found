"""Catálogos, geocodificación y distancias sobre la red dirigida de Quito."""
import json
import re
import unicodedata
from functools import lru_cache

import networkx as nx
import osmnx as ox
from shapely.geometry import Point, shape

from .config import ROOT

ARCHIVO_FICHAS = ROOT / 'datos_mapa/fichas_restaurantes_centro_norte.txt'
ARCHIVO_GRAFO = ROOT / 'datos_mapa/grafo_rapiandes_drive.graphml'
ARCHIVO_COBERTURA = ROOT / 'datos_adicionales/cobertura.geojson'
ARCHIVO_DIRECCIONES = ROOT / 'datos_adicionales/direcciones_demo.json'
ARCHIVO_CONTROLES = ROOT / 'datos_adicionales/localidades_control.json'
OMITIR_DIRECCION = {'av', 'avenida', 'calle', 'quito', 'ecuador', 'general', 'cristobal',
                    'rio', 'y', 'de', 'la', 'del', 'los', 'las'}


def version_archivo(path):
    estado = path.stat()
    return estado.st_mtime_ns, estado.st_size


def normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.casefold())
    sin_tildes = ''.join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9 ]', '', sin_tildes)


@lru_cache(maxsize=1)
def _fichas(version):
    texto = ARCHIVO_FICHAS.read_text(encoding='utf-8')
    fichas = []
    for bloque in re.split(r'---\s*\n', texto):
        campos = dict(linea.split(':', 1) for linea in bloque.splitlines() if ':' in linea)
        campos = {k.strip(): v.strip() for k, v in campos.items()}
        if 'LATITUD' in campos:
            texto_ficha = '\n'.join(f'{k}: {v}' for k, v in campos.items()
                                    if k not in ('LATITUD', 'LONGITUD'))
            fichas.append({
                'id': campos['ID'], 'nombre': campos['Nombre'],
                'lat': float(campos['LATITUD']), 'lon': float(campos['LONGITUD']),
                'parroquia': campos['Parroquia'], 'direccion': campos['Dirección'],
                'texto': texto_ficha,
            })
    return fichas


def fichas():
    return _fichas(version_archivo(ARCHIVO_FICHAS))


@lru_cache(maxsize=1)
def _grafo(version):
    return ox.load_graphml(ARCHIVO_GRAFO)


def grafo():
    return _grafo(version_archivo(ARCHIVO_GRAFO))


@lru_cache(maxsize=1)
def _cobertura(version):
    datos = json.loads(ARCHIVO_COBERTURA.read_text(encoding='utf-8'))
    return [(f['properties']['parroquia'], shape(f['geometry'])) for f in datos['features']]


def cobertura():
    return _cobertura(version_archivo(ARCHIVO_COBERTURA))


def coordenadas_punto(datos):
    return {clave: datos[clave] for clave in ('nombre', 'lat', 'lon')}


def parroquia(punto):
    posicion = Point(punto['lon'], punto['lat'])
    return next((nombre for nombre, poligono in cobertura() if poligono.covers(posicion)), None)


def matriz(puntos):
    g = grafo()
    nodos = []
    for punto in puntos:
        if not parroquia(punto):
            raise ValueError(f'Fuera de cobertura: {punto["nombre"]}. Políticas §2.')
        nodo, metros = ox.distance.nearest_nodes(g, punto['lon'], punto['lat'], return_dist=True)
        if metros > 250:
            raise ValueError(f'{punto["nombre"]}: a {metros:.0f} m de la red vial. Confirma un acceso cercano.')
        nodos.append(int(nodo))
    distancias = {u: nx.single_source_dijkstra_path_length(g, u, weight='length') for u in set(nodos)}
    return [[distancias[u].get(v, float('inf')) / 1000 for v in nodos] for u in nodos], nodos


@lru_cache(maxsize=4)
def _catalogo(path, version):
    return json.loads(path.read_text(encoding='utf-8'))


def catalogo_direcciones(incluir_controles=False):
    archivos = (ARCHIVO_DIRECCIONES, ARCHIVO_CONTROLES) if incluir_controles else (ARCHIVO_DIRECCIONES,)
    return [p for path in archivos if path.exists() for p in _catalogo(path, version_archivo(path))]


def tokens_direccion(valor):
    return set(normalizar(valor).split()) - OMITIR_DIRECCION


def buscar_direccion(texto, *, permitir_externo=True):
    texto = ' '.join(texto.split())
    if not 3 <= len(texto) <= 200 or not tokens_direccion(texto):
        return {'candidatos': [], 'requiere_confirmacion': True,
                'mensaje': 'Indica una dirección o intersección de Quito (3–200 caracteres).'}
    consulta = tokens_direccion(texto)
    coincidencias = [p for p in catalogo_direcciones(incluir_controles=True)
                     if tokens_direccion(p['nombre']) <= consulta]
    if coincidencias:
        return {'candidatos': coincidencias, 'requiere_confirmacion': len(coincidencias) != 1,
                'fuente': 'Catálogo de ubicaciones de Quito'}
    if permitir_externo:
        try:
            ox.settings.requests_timeout = 20
            ox.settings.cache_folder = str(ROOT / 'cache')
            lat, lon = ox.geocode(f'{texto}, Quito, Ecuador')
            punto = {'nombre': texto, 'lat': lat, 'lon': lon}
            return {'candidatos': [punto], 'requiere_confirmacion': True, 'parroquia': parroquia(punto),
                    'fuente': 'Nominatim / OpenStreetMap'}
        except (OSError, ValueError, ox._errors.ResponseStatusCodeError, ox._errors.InsufficientResponseError):
            pass
    return {'candidatos': [], 'requiere_confirmacion': True,
            'mensaje': 'No se resolvió la dirección. Indica una intersección o una referencia más precisa.'}
