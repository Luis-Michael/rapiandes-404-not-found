import json
from concurrent.futures import ThreadPoolExecutor

import networkx as nx
import pytest
from shapely.geometry import LineString

from rapiandes import service
from rapiandes.maps import coordenadas_tramo, texto_html
from rapiandes.persistence import historial, registrar
from rapiandes.routing import optimizar
from rapiandes.ui.state import Estado, cargar_borrador, escenario_demo, importar_comanda


@pytest.fixture
def ruta_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(service, 'OUTPUT', tmp_path)
    return service.calcular(escenario_demo())


def test_regresion_del_escenario_academico(ruta_demo, tmp_path):
    exacto = ruta_demo['exacto']['resultado']
    heuristica = ruta_demo['heuristica']['resultado']
    assert len(ruta_demo['solicitud']['pedidos']) == 5
    assert len(exacto['pasos']) == 10
    assert exacto['km'] == pytest.approx(10.711, abs=.002)
    assert exacto['minutos'] == pytest.approx(65.296, abs=.01)
    assert exacto['pago_usd'] == pytest.approx(12.69)
    assert heuristica['km'] == pytest.approx(20.579, abs=.002)
    assert heuristica['minutos'] == pytest.approx(92.208, abs=.01)
    assert (1 - exacto['km'] / heuristica['km']) * 100 == pytest.approx(47.95, abs=.02)
    mapa = (tmp_path / ruta_demo['mapa']).read_text(encoding='utf-8')
    for etiqueta in ('Origen', 'Recogida', 'Entrega', 'OpenStreetMap', 'fitBounds', 'polyline', 'rapi-leyenda'):
        assert etiqueta in mapa
    assert (tmp_path / (ruta_demo['id'] + '.json')).is_file()


def test_mapa_conserva_curva_sentido_y_escape():
    grafo = nx.MultiDiGraph()
    grafo.add_node(1, x=0, y=0)
    grafo.add_node(2, x=2, y=0)
    grafo.add_edge(1, 2, length=3, geometry=LineString([(2, 0), (1, 2), (0, 0)]))
    grafo.add_edge(1, 2, length=9)
    assert coordenadas_tramo(grafo, 1, 2) == [(0, 0), (2, 1), (0, 2)]
    with pytest.raises(nx.NetworkXNoPath):
        coordenadas_tramo(grafo, 2, 1)
    assert texto_html('<p>&' + chr(96) + '$' + '\\') == '&lt;p&gt;&amp;&#96;&#36;&#92;'


def test_bono_exige_estrictamente_antes_de_mitad_del_limite():
    pedido = [{'codigo': 'RA-1', 'tipo': 'caliente', 'listo_min': 0}]
    ruta = optimizar(pedido, [[0, 1, 1], [1, 0, 4.4], [1, 4.4, 0]])['resultado']
    assert ruta['pasos'][-1]['edad_entrega_min'] == pytest.approx(15)
    assert ruta['bonos'] == 0
    assert ruta['km_con_carga'] == pytest.approx(4.4)
    assert ruta['pago_usd'] == pytest.approx(3.04)


def test_registro_concurrente_compatible_e_historial(ruta_demo, tmp_path):
    archivo = tmp_path / 'registro.txt'
    previo = {'id': 'RUTA-ANTERIOR', 'repartidor': 'Demo anterior', 'vehiculo': 'moto'}
    archivo.write_text('línea dañada\n' + json.dumps(previo), encoding='utf-8')
    assert not registrar(ruta_demo, 'Demo', 'moto', False, archivo)['ok']
    with ThreadPoolExecutor(max_workers=3) as pool:
        respuestas = list(pool.map(lambda _: registrar(ruta_demo, 'Demo', 'moto', True, archivo), range(3)))
    assert all(respuesta['ok'] for respuesta in respuestas)
    assert sum(bool(r.get('duplicado')) for r in respuestas) == 2
    rutas, omitidas = historial(archivo)
    assert omitidas == 1
    assert [r['id'] for r in rutas] == [ruta_demo['id'], previo['id']]
    assert len(rutas[0]['pedidos']) == 5
    assert 'telefono' not in rutas[0]


def test_comanda_confirmada_actualiza_su_pedido_y_convierte_preparacion():
    estado = Estado(clave='')
    cargar_borrador(estado, escenario_demo())
    estado.comanda_confirmada = {'codigo': 'RA-2041', 'restaurante': 'Los Motes De La Cordero',
                                'tipo': 'caliente', 'hora_comanda': '12:40', 'fecha': '15/12/2026',
                                'preparacion_min': 12, 'direccion_entrega': 'Av. Amazonas y Av. Colón',
                                'telefono': 'dato que no pertenece al planificador'}
    estado.borrador['pedidos'][0]['listo_min'] = 0
    importar_comanda(estado)
    assert len(estado.borrador['pedidos']) == 5
    pedido = estado.borrador['pedidos'][0]
    assert pedido['listo_min'] == 7
    assert pedido['recogida']['nombre'] == 'Los Motes De La Cordero'
    assert pedido['entrega']['nombre'] == 'Av. Amazonas y Av. Colón'
    assert 'telefono' not in pedido
