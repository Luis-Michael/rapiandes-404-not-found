import json,re,unicodedata,time
from functools import lru_cache
import networkx as nx
import osmnx as ox
from shapely.geometry import shape,Point
from .config import ROOT

def normalizar(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return re.sub(r'[^a-z0-9 ]','', ''.join(c for c in s if not unicodedata.combining(c)))

def fichas():
    texto=(ROOT/'datos_mapa/fichas_restaurantes_centro_norte.txt').read_text(encoding='utf8')
    salida=[]
    for bloque in re.split(r'---\s*\n',texto):
        campos=dict(line.split(':',1) for line in bloque.splitlines() if ':' in line)
        campos={k.strip():v.strip() for k,v in campos.items()}
        if 'LATITUD' in campos:
            salida.append({'id':campos['ID'],'nombre':campos['Nombre'],'lat':float(campos['LATITUD']),
              'lon':float(campos['LONGITUD']),'parroquia':campos['Parroquia'],'direccion':campos['Dirección'],
              'texto':'\n'.join(f'{k}: {v}' for k,v in campos.items() if k not in ['LATITUD','LONGITUD'])})
    return salida

@lru_cache(maxsize=1)
def grafo():
    return ox.load_graphml(ROOT/'datos_mapa/grafo_rapiandes_drive.graphml')

@lru_cache(maxsize=1)
def cobertura():
    datos=json.loads((ROOT/'datos_adicionales/cobertura.geojson').read_text(encoding='utf8'))
    return [(f['properties']['parroquia'],shape(f['geometry'])) for f in datos['features']]

def parroquia(p):
    return next((nombre for nombre,g in cobertura() if g.covers(Point(p['lon'],p['lat']))),None)

def matriz(puntos):
    g=grafo(); nodos=[]
    for p in puntos:
        if not parroquia(p):raise ValueError(f"Fuera de cobertura: {p['nombre']}. Políticas §2.")
        nodo,metros=ox.distance.nearest_nodes(g,p['lon'],p['lat'],return_dist=True)
        if metros>250:raise ValueError(f"{p['nombre']}: a {metros:.0f} m de la red vial. Confirma acceso; no se inventa conexión.")
        nodos.append(int(nodo))
    distancias={u:nx.single_source_dijkstra_path_length(g,u,weight='length') for u in set(nodos)}
    return [[distancias[u].get(v,float('inf'))/1000 for v in nodos] for u in nodos],nodos

def buscar_direccion(texto):
    archivo=ROOT/'datos_adicionales/direcciones_demo.json'
    catalogo=json.loads(archivo.read_text(encoding='utf8')) if archivo.exists() else []
    controles=ROOT/'datos_adicionales/localidades_control.json'
    if controles.exists():catalogo+=json.loads(controles.read_text(encoding='utf8'))
    def tokens_direccion(valor):
        omitir={'av','avenida','calle','quito','ecuador','general','cristobal','rio','y','de','la','del','los','las'}
        return set(normalizar(valor).split())-omitir
    consulta=tokens_direccion(texto)
    coincidencias=[p for p in catalogo if tokens_direccion(p['nombre'])<=consulta]
    if len(coincidencias)>1:return {'candidatos':coincidencias,'requiere_confirmacion':True,'fuente':'Catálogo; varias ubicaciones compatibles'}
    if coincidencias:return {'candidatos':coincidencias,'requiere_confirmacion':False,'fuente':'Catálogo verificado sobre grafo OSM'}
    # Respaldo indicado por el curso: un resultado geocodificado requiere confirmación.
    try:
        ox.settings.requests_timeout=20
        ox.settings.cache_folder=str(ROOT/'cache')
        lat,lon=ox.geocode(texto+', Quito, Ecuador')
        p={'nombre':texto,'lat':lat,'lon':lon}
        return {'candidatos':[p],'requiere_confirmacion':True,'parroquia':parroquia(p),'fuente':'Nominatim / OSM; confirmar ubicación'}
    except Exception:
        return {'candidatos':[],'requiere_confirmacion':True,'mensaje':'Geocodificación fallida. Solicita coordenadas verificadas o una referencia más precisa.'}
