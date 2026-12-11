from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from rapiandes import agents
from rapiandes.ai_support import preparar_imagen
from rapiandes.config import ROOT
from rapiandes.ui.state import cambiar_clave, cargar_borrador, escenario_demo


def abrir(monkeypatch):
    monkeypatch.delenv('GOOGLE_API_KEY', raising=False)
    return AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()


def navegar(app, destino):
    app.radio(key='navegacion').set_value(destino).run()
    assert not app.exception


def boton(app, etiqueta):
    return next(b for b in app.button if b.label == etiqueta)


def test_navegacion_preserva_borrador_y_permite_editar(monkeypatch):
    app = abrir(monkeypatch)
    assert app.title[0].value == 'RapiAndes'
    boton(app, 'Planificar una ruta').click().run()
    assert app.radio(key='navegacion').value == 'Planificador de rutas'
    next(t for t in app.text_input if t.label == 'Código de pedido').set_value('RA-3001').run()
    boton(app, 'Añadir pedido').click().run()
    assert len([t for t in app.text_input if t.label == 'Código de pedido']) == 2
    navegar(app, 'Asistente IA')
    assert app.chat_input[0].disabled
    for seccion in ('Lectura de comandas', 'Comparación de algoritmos', 'Registro de rutas',
                    'Configuración', 'Guía de demostración', 'Inicio', 'Planificador de rutas'):
        navegar(app, seccion)
    codigos = [t.value for t in app.text_input if t.label == 'Código de pedido']
    assert codigos == ['RA-3001', '']
    boton(app, 'Quitar pedido').click().run()
    assert len([t for t in app.text_input if t.label == 'Código de pedido']) == 1


def test_credencial_se_aplica_y_se_limpia_sin_llamar_a_la_api(monkeypatch):
    app = abrir(monkeypatch)
    navegar(app, 'Configuración')
    app.text_input(key='clave_gemini').set_value('clave-sintetica-a')
    boton(app, 'Usar esta clave').click().run()
    estado = app.session_state.rapiandes
    assert estado.clave == 'clave-sintetica-a'
    assert app.text_input(key='clave_gemini').value == ''
    assert estado.agente is None
    id_prev = estado.thread
    borrador = estado.borrador
    estado.mensajes.append({'rol': 'user', 'texto': 'dato privado'})
    estado.comanda_confirmada = {'codigo': 'RA-1'}
    estado.ruta = {'id': 'resultado del chat'}
    estado.ruta_del_chat = True
    estado.agente = SimpleNamespace(nueva_conversacion=lambda _: None,
                                    contexto=lambda _: SimpleNamespace(comanda=None))
    cambiar_clave(estado, 'clave-sintetica-b')
    assert estado.agente is None and not estado.mensajes and estado.thread != id_prev
    assert estado.comanda_confirmada is None and estado.ruta is None and estado.borrador is borrador
    boton(app, 'Desconectar Gemini').click().run()
    assert app.session_state.rapiandes.clave == ''


def test_planificador_comparacion_registro_e_historial(monkeypatch, tmp_path):
    monkeypatch.setattr('rapiandes.persistence.ARCHIVO_REGISTRO', tmp_path / 'registro.txt')
    app = abrir(monkeypatch)
    navegar(app, 'Planificador de rutas')
    boton(app, 'Cargar escenario de cinco pedidos').click().run()
    assert not app.exception
    assert boton(app, 'Calcular ruta').disabled
    next(c for c in app.checkbox if c.label.startswith('Revisé')).check().run()
    boton(app, 'Calcular ruta').click().run()
    assert not app.exception
    assert app.metric[0].value == '10.71 km'
    assert len(app.get('iframe')) == 1
    navegar(app, 'Comparación de algoritmos')
    assert len(app.dataframe) == 1
    app.radio(key='metrica_comparacion').set_value('Tiempo de cálculo').run()
    assert not app.exception
    navegar(app, 'Registro de rutas')
    app.text_input[0].set_value('Repartidor Demo')
    boton(app, 'Guardar registro').click().run()
    assert not (tmp_path / 'registro.txt').exists()
    next(c for c in app.checkbox if c.label.startswith('Autorizo')).check()
    boton(app, 'Guardar registro').click().run()
    assert not (tmp_path / 'registro.txt').exists()
    assert any('vehículo' in aviso.value for aviso in app.warning)
    next(s for s in app.selectbox if s.label == 'Vehículo del registro').set_value('moto')
    boton(app, 'Guardar registro').click().run()
    assert not app.exception
    assert len(app.dataframe) == 1
    assert app.dataframe[0].value.iloc[0]['Repartidor'] == 'Repartidor Demo'


def test_comanda_confirmada_llega_al_formulario(monkeypatch):
    app = abrir(monkeypatch)
    estado = app.session_state.rapiandes
    estado.clave = 'solo-pruebas'
    datos = (ROOT / 'imagenes/comanda_RA-2041.png').read_bytes()
    estado.imagen = preparar_imagen(datos, 'image/png')
    estado.nombre_imagen = 'comanda_RA-2041.png'
    cargar_borrador(estado, escenario_demo() | {'hora_inicio': '12:46'})
    comanda = agents.Comanda(
        codigo='RA-2041', restaurante='Los Motes De La Cordero', tipo='caliente',
        hora_comanda='12:40', fecha='15/12/2026', preparacion_min=12,
        direccion_entrega='Av. Amazonas y Av. Colón', telefono='555-000', legible=True,
    ).model_dump()
    contexto = SimpleNamespace(comanda=None)

    def vision(estado):
        estado.agente = SimpleNamespace(leer_imagen=lambda imagen, mime: comanda,
                                        contexto=lambda _: contexto,
                                        confirmar_comanda=lambda datos, _: setattr(contexto, 'comanda', datos))
        return estado.agente

    monkeypatch.setattr('rapiandes.ui.conversation.agente_sesion', vision)
    navegar(app, 'Lectura de comandas')
    boton(app, 'Analizar comanda').click().run()
    assert not app.exception
    assert any(t.value == 'RA-2041' for t in app.text_input)
    assert all(t.value != '555-000' for t in app.text_input)
    boton(app, 'Confirmar datos').click().run()
    assert estado.comanda_confirmada['codigo'] == 'RA-2041'
    assert contexto.comanda['codigo'] == 'RA-2041'
    boton(app, 'Usar comanda en el planificador').click().run()
    assert app.radio(key='navegacion').value == 'Planificador de rutas'
    assert not app.exception
    assert estado.borrador['pedidos'][0]['listo_min'] == 6


def test_asistente_informa_clave_rechazada_sin_mostrar_datos(monkeypatch):
    app = abrir(monkeypatch)
    estado = app.session_state.rapiandes
    estado.clave = 'credencial-ficticia-a-ocultar'
    monkeypatch.setattr('rapiandes.knowledge.estado_indices', lambda: {'normas': {'vigente': True}})

    def rechazar(*args):
        raise PermissionError(f'401 UNAUTHENTICATED {estado.clave}')

    monkeypatch.setattr('rapiandes.ui.conversation.agente_sesion',
                        lambda _: SimpleNamespace(conversar=rechazar))
    navegar(app, 'Asistente IA')
    assert not app.chat_input[0].disabled
    app.chat_input[0].set_value('Consulta de prueba').run()
    assert not app.exception
    assert 'rechazó la clave' in estado.mensajes[-1]['texto']
    assert estado.clave not in estado.mensajes[-1]['texto']
