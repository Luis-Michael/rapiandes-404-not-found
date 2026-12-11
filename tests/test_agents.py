import json
from io import BytesIO

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from PIL import Image

from rapiandes import agents, service
from rapiandes.ai_support import error_gemini, preparar_imagen
from rapiandes.config import ROOT
from rapiandes.knowledge import documentos_normas
from rapiandes.ui.state import escenario_demo


class ModeloPrueba(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def llamada(nombre, argumentos, identificador='herramienta'):
    return AIMessage(content='', tool_calls=[{'name': nombre, 'args': argumentos, 'id': identificador}])


@pytest.fixture
def construir(monkeypatch):
    def _construir(*respuestas):
        modelo = ModeloPrueba(responses=list(respuestas))
        monkeypatch.setattr(agents, 'ChatGoogleGenerativeAI', lambda **_: modelo)
        return agents.Asistente('solo-pruebas')
    return _construir


class RecuperacionPrueba:
    def normativa(self, pregunta):
        seccion = 2 if 'parroquias' in pregunta else 3 if 'moto' in pregunta else 9
        return [{**doc.metadata, 'texto': doc.page_content} for doc in documentos_normas()
                if doc.metadata['fuente'].startswith('01_') and doc.metadata['seccion'] == seccion]


def test_normativa_citas_capacidad_y_abstencion(construir):
    fuente = '01_Politicas_Plataforma_RapiAndes.txt'
    agente = construir(
        llamada('consultar_normativa', {'pregunta': 'cliente ausente'}, 'a'),
        AIMessage(content=f'Espera 5 minutos y haz 2 llamadas. [{fuente} §9]'),
        llamada('consultar_normativa', {'pregunta': 'capacidad de moto'}, 'b'),
        AIMessage(content=f'Hasta 3 pedidos. [{fuente} §3]'),
        llamada('consultar_normativa', {'pregunta': 'tarifa de envío'}, 'c'),
        AIMessage(content='No tengo esa información.'),
        llamada('consultar_normativa', {'pregunta': 'cliente ausente'}, 'd'),
        AIMessage(content=f'Espera 5 minutos. [{fuente} §9] [Inventado.txt §80]'),
    )
    agente._conocimiento = RecuperacionPrueba()
    cliente, pasos = agente.conversar('¿Qué hago si el cliente no contesta?', 'normas')
    assert '5 minutos' in cliente and '2 llamadas' in cliente
    assert agents.fuentes_consultadas(pasos)[0]['seccion'] == 9
    assert '3 pedidos' in agente.conversar('¿Cuánto puedo llevar en moto?', 'normas')[0]
    assert agente.conversar('¿Cuánto cobra el restaurante por el envío?', 'normas')[0] == 'No tengo esa información.'
    assert 'verificable' in agente.conversar('¿Qué dice la política?', 'normas')[0]


def test_cumbaya_datos_verificados_y_ruta_incompleta(construir, monkeypatch):
    def sin_red(*args, **kwargs):
        pytest.fail('Las pruebas no deben usar Nominatim.')
    monkeypatch.setattr('rapiandes.geography.ox.geocode', sin_red)
    agente = construir(
        llamada('verificar_cobertura', {'direccion': 'Cumbayá'}, 'a'),
        AIMessage(content='Respuesta de ejemplo del modelo.'),
        llamada('calcular_ruta', {'solicitud': {'pedidos': []}}, 'b'),
        AIMessage(content='Hice un cálculo imaginario.'),
    )
    agente._conocimiento = RecuperacionPrueba()
    cobertura, pasos = agente.conversar('¿Puedo entregar en Cumbayá?', 'cobertura')
    assert 'Fuera de cobertura' in cobertura and '§2' in cobertura
    assert agents.fuentes_consultadas(pasos)[0]['seccion'] == 2
    respuesta, pasos = agente.conversar('Calcula una ruta incompleta.', 'cobertura')
    assert 'Revisa los datos' in respuesta
    assert 'origen' in json.loads(pasos[0]['resultado'])['faltan_o_son_invalidos'][0]
    assert agente.ultima is None


def test_calculo_compacto_y_registro_necesita_confirmacion_externa(construir, monkeypatch, tmp_path):
    monkeypatch.setattr(service, 'OUTPUT', tmp_path)
    datos = escenario_demo()
    archivo = tmp_path / 'registro.txt'
    agente = construir(
        llamada('calcular_ruta', {'solicitud': datos}, 'a'),
        AIMessage(content='El cálculo terminó.'),
        llamada('registrar_ruta', {'nombre_repartidor': 'Demo'}, 'b'),
        AIMessage(content='El registro fue exitoso.'),
        llamada('registrar_ruta', {'nombre_repartidor': 'Demo', 'vehiculo': 'moto'}, 'c'),
        AIMessage(content='El registro fue exitoso.'),
        llamada('registrar_ruta', {'nombre_repartidor': 'Demo', 'vehiculo': 'moto'}, 'd'),
        AIMessage(content='El registro fue exitoso.'),
    )
    respuesta, pasos = agente.conversar('Calcula el borrador confirmado.', 'operacion')
    completa = agente.ultima
    resumen = json.loads(pasos[0]['resultado'])
    assert completa['id'] in respuesta
    assert len(resumen['exacto']['resultado']['pasos']['filas']) == 10
    assert len(resumen['heuristica']['resultado']['orden']) == 10
    assert 'solicitud' not in resumen
    assert 'pasos' in completa['heuristica']['resultado']
    assert len(pasos[0]['resultado']) < len(agents.json_compacto(completa)) * .4

    incompleto, _ = agente.conversar('Registra sin vehículo.', 'operacion')
    assert 'Falta completar' in incompleto and 'vehículo' in incompleto
    assert 'confirma' in agente.conversar('Prepara el registro con moto.', 'operacion')[0]
    id_ruta = completa['id']
    assert not archivo.exists()
    assert not agente.confirmar_registro('operacion', id_ruta, 'Demo', 'moto', False, archivo=archivo)['ok']
    assert not agente.confirmar_registro('otro_thread', id_ruta, 'Demo', 'moto', True, archivo=archivo)['ok']
    assert agente.confirmar_registro('operacion', id_ruta, 'Demo', 'moto', True, archivo=archivo)['ok']
    assert len(archivo.read_text(encoding='utf-8').splitlines()) == 1
    respuesta, _ = agente.conversar('Intenta registrar desde una conversación distinta.', 'otro_thread')
    assert 'ruta factible calculada' in respuesta


def test_memoria_conserva_turnos_y_limita_el_contexto(construir):
    agente = construir(AIMessage(content='Entendido.'))
    for paso in range(9):
        agente.conversar(f'Turno {paso}', 'uno')
    guardados = agente.agent.get_state({'configurable': {'thread_id': 'uno'}}).values['messages']
    assert [m.content for m in guardados if m.type == 'human'] == [f'Turno {i}' for i in range(2, 9)]
    assert agente.agent.get_state({'configurable': {'thread_id': 'otro'}}).values == {}
    interrumpido = [HumanMessage(content='mensaje'), llamada('consultar_normativa', {'pregunta': 'consulta'})]
    assert agents.contexto_reciente(interrumpido) == []


def test_lectura_estructurada_usa_imagen_validada_sin_compartir_telefono(construir, monkeypatch):
    comanda = agents.Comanda(codigo='RA-2041', preparacion_min=12, legible=True, telefono='000-000')
    agente = construir(llamada('consultar_comanda', {}), AIMessage(content='Código disponible.'))

    class VisionPrueba:
        def with_structured_output(self, esquema):
            assert esquema is agents.Comanda
            return self

        def invoke(self, mensajes):
            assert mensajes[0]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,')
            return comanda

    monkeypatch.setattr(agente, 'llm', VisionPrueba())
    imagen = (ROOT / 'imagenes/comanda_RA-2041.png').read_bytes()
    datos = agente.leer_imagen(imagen, 'image/png')
    assert datos['codigo'] == 'RA-2041' and datos['preparacion_min'] == 12
    assert agente.contexto('prueba').comanda is None
    agente.confirmar_comanda(datos, 'prueba')
    _, pasos = agente.conversar('Lee mi comanda confirmada.', 'prueba')
    assert 'telefono' not in json.loads(pasos[0]['resultado'])
    assert agente.contexto('otra').comanda is None

    with pytest.raises(ValueError, match='formato'):
        preparar_imagen(imagen, 'image/jpeg')
    with pytest.raises(ValueError, match='íntegro'):
        preparar_imagen(b'archivo incorrecto', 'image/png')
    pesado = BytesIO()
    Image.new('RGB', (4001, 4000)).save(pesado, format='PNG')
    with pytest.raises(ValueError, match='megapíxeles'):
        preparar_imagen(pesado.getvalue(), 'image/png')


def test_mensajes_de_gemini_no_exponen_credenciales():
    clave = 'dato-de-prueba-para-no-exponer'
    assert 'clave' in error_gemini(RuntimeError(f'400 API_KEY_INVALID {clave}'))
    assert 'cuota' in error_gemini(RuntimeError(f'429 RESOURCE_EXHAUSTED {clave}'))
    assert 'conectar' in error_gemini(TimeoutError(clave))
    assert clave not in error_gemini(RuntimeError(f'403 PERMISSION_DENIED {clave}'))
