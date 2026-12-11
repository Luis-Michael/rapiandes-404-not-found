"""Presentación del recorrido calculado sobre el grafo vial dirigido."""
from html import escape

import folium
import networkx as nx
from branca.element import Element

ORIGEN = '#102A3D'
RECOGIDA = '#0F766E'
ENTREGA = '#2563EB'
TRAYECTO = '#0F766E'

LEYENDA = '''
<div role="note" aria-label="Leyenda de la ruta" class="rapi-leyenda">
  <strong>Ruta de reparto</strong>
  <span><i style="background:#102A3D"></i>Origen</span>
  <span><i style="background:#0F766E"></i>Recogida</span>
  <span><i style="background:#2563EB"></i>Entrega</span>
</div>
<style>
.rapi-leyenda{position:absolute;bottom:56px;left:12px;z-index:999;background:#fff;
 border:1px solid #e2e8f0;border-radius:12px;padding:10px 14px;color:#102a3d;
 box-shadow:0 4px 16px #102a3d26;font:13px/1.6 system-ui,sans-serif}
.rapi-leyenda strong,.rapi-leyenda span{display:block}
.rapi-leyenda i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}
.rapi-parada{background:transparent;border:0}
</style>
'''


def texto_html(valor):
    """Escapa texto para HTML y las plantillas JavaScript de Folium."""
    return (escape(valor).replace(chr(96), '&#96;').replace('$', '&#36;')
            .replace('\\', '&#92;').replace('\r', ' ').replace('\n', ' '))


def coordenadas_tramo(grafo, origen, destino):
    """Recorre las aristas originales y orienta cada geometría según el sentido."""
    camino = nx.shortest_path(grafo, origen, destino, weight='length', method='dijkstra')
    coordenadas = []
    for u, v in zip(camino, camino[1:]):
        arista = min(grafo[u][v].values(), key=lambda datos: datos['length'])
        a = grafo.nodes[u]
        b = grafo.nodes[v]
        geometria = arista.get('geometry')
        linea = list(geometria.coords) if geometria is not None else [(a['x'], a['y']), (b['x'], b['y'])]
        primero, ultimo = linea[0], linea[-1]
        distancia_primero = abs(primero[0] - a['x']) + abs(primero[1] - a['y'])
        distancia_ultimo = abs(ultimo[0] - a['x']) + abs(ultimo[1] - a['y'])
        if distancia_primero > distancia_ultimo:
            linea.reverse()
        coordenadas.extend((punto[1], punto[0]) for punto in linea)
    return coordenadas


def marcador(mapa, punto, etiqueta, color, titulo, detalle=''):
    insignia = (
        '<div style="display:grid;place-items:center;width:28px;height:28px;color:white;'
        f'background:{color};border:2px solid white;border-radius:50%;'
        'box-shadow:0 2px 8px #102a3d55;font:700 12px system-ui,sans-serif">'
        f'{etiqueta}</div>'
    )
    folium.Marker(
        [punto['lat'], punto['lon']],
        tooltip=f'{titulo} · {texto_html(punto["nombre"])}',
        popup=folium.Popup(f'<strong>{titulo}</strong><br>{texto_html(punto["nombre"])}{detalle}',
                           max_width=310),
        icon=folium.DivIcon(html=insignia, icon_size=(28, 28), icon_anchor=(14, 14),
                            class_name='rapi-parada'),
    ).add_to(mapa)


def crear_mapa(grafo, nodos, puntos, pasos):
    """Devuelve un mapa HTML autónomo con teselas de OpenStreetMap y paradas."""
    origen = puntos[0]
    mapa = folium.Map(
        location=[origen['lat'], origen['lon']],
        tiles='OpenStreetMap',
        zoom_start=13,
        control_scale=True,
        prefer_canvas=True,
    )
    mapa.get_root().html.add_child(Element(LEYENDA))
    marcador(mapa, origen, '0', ORIGEN, 'Origen')
    limites = [(p['lat'], p['lon']) for p in puntos]
    actual = 0
    for numero, paso in enumerate(pasos, 1):
        destino = paso['indice']
        coordenadas = coordenadas_tramo(grafo, nodos[actual], nodos[destino])
        if coordenadas:
            folium.PolyLine(coordenadas, color=TRAYECTO, weight=5, opacity=.82,
                            tooltip=f'Tramo {numero}').add_to(mapa)
            limites.extend(coordenadas)
        recogida = paso['parada'].startswith('R')
        tipo = 'Recogida' if recogida else 'Entrega'
        detalle = (f'<br>{texto_html(paso["codigo"])} · {paso["km_tramo"]:.2f} km en el tramo'
                   f'<br>Fin en {paso["fin_min"]:.1f} min · Carga {paso["carga_despues"]}')
        if paso['edad_entrega_min'] is not None:
            detalle += f'<br>Tiempo con el pedido: {paso["edad_entrega_min"]:.1f} min'
        marcador(mapa, puntos[destino], str(numero), RECOGIDA if recogida else ENTREGA,
                 f'{numero}. {tipo} ({paso["parada"]})', detalle)
        actual = destino
    mapa.fit_bounds(limites, padding=(36, 36), max_zoom=17)
    return mapa
