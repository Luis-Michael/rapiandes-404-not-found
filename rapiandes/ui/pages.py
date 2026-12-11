"""Panel de operaciones, comparación, historial y configuración local."""
import os

import streamlit as st

from rapiandes.ai_support import error_gemini
from rapiandes.config import EMBED_MODEL, MODEL
from rapiandes.persistence import historial, registrar
from .components import ATENCION_MAPA, acceso, comparar, exacta, indicadores, mapa, titulo
from .conversation import formulario_registro
from .planner import SUPUESTOS, calcular_en_interfaz
from .state import cambiar_clave, cargar_borrador, escenario_demo, invalidar_agente, nueva_conversacion


def inicio(estado):
    with st.container(key='portada'):
        st.caption('Centro de operaciones')
        st.title('RapiAndes')
        st.markdown('Planifica repartos en Quito con inteligencia logística.')
        st.caption('Equipo 404 Not Found · Semillero de Inteligencia Artificial de Netlife')

    resumen, demo, alcance = st.tabs(['Resumen operativo', 'Escenario académico', 'Datos y alcance'])

    with demo:
        with st.container(border=True):
            st.subheader('Demostración de cinco pedidos')
            st.write('Salida desde Plaza Foch en moto, el 15 de diciembre de 2026 a las 12:45.')
            st.caption(SUPUESTOS)
            confirmado = st.checkbox('Revisé los datos y los supuestos del escenario académico', key='demo_confirmada')
            if st.button('Calcular y comparar rutas', disabled=not confirmado, type='primary',
                         icon=':material/route:', key='demo_calcular'):
                datos = escenario_demo()
                cargar_borrador(estado, datos, demo=True)
                calcular_en_interfaz(estado, datos)
    with resumen:
        izquierda, derecha = st.columns([3, 2])
        izquierda.subheader('Resumen operativo')
        if estado.ruta and estado.ruta.get('id'):
            derecha.caption(f'Última ruta · {estado.ruta["id"]}')
        ruta = estado.ruta
        if exacta(ruta):
            indicadores(ruta, completos=True)
            with st.container(border=True):
                st.subheader('Vista previa de la ruta')
                mapa(ruta, altura=335)
                st.caption(ATENCION_MAPA)
        else:
            with st.container(border=True, key='sin_ruta'):
                st.markdown('#### Aún no hay una ruta calculada')
                st.write('Añade tus pedidos en el planificador o carga el escenario académico.')
                if ruta:
                    st.warning(ruta['mensaje'])
        st.subheader('Accesos rápidos')
        columnas = st.columns(4)
        acciones = (
            ('Consultar al asistente', 'Asistente IA', 'forum'),
            ('Planificar una ruta', 'Planificador de rutas', 'route'),
            ('Cargar una comanda', 'Lectura de comandas', 'document_scanner'),
            ('Ver rutas registradas', 'Registro de rutas', 'history'),
        )
        for indice, (columna, accion) in enumerate(zip(columnas, acciones)):
            with columna:
                acceso(*accion, f'inicio_{indice}', primario=indice == 1)
    with alcance:
        with st.container(border=True):
            st.subheader('Cobertura y operación')
            st.markdown(
                '- Mariscal Sucre, Iñaquito, Belisario Quevedo y Rumipamba.\n'
                '- Hasta cinco pedidos por ruta y tres simultáneos en moto.\n'
                '- Catastro de restaurantes proporcionado por el Semillero y grafo vial de OpenStreetMap.\n'
                '- El planificador y el historial están disponibles sin Gemini.'
            )
            st.caption(ATENCION_MAPA)


def comparacion(estado):
    titulo('bar_chart', 'Comparación de algoritmos',
           'Evalúa distancia, duración y tiempo de cómputo del último cálculo.')
    if estado.ruta and estado.ruta.get('id'):
        st.caption(estado.ruta['id'])
    with st.container(border=True):
        comparar(estado.ruta, graficos=True)
    with st.expander('Cómo se obtiene cada ruta'):
        st.markdown(
            '**Exacto con poda.** Evalúa órdenes factibles y minimiza kilómetros; desempata por tiempo.\n\n'
            '**Vecino más cercano.** Selecciona la recogida más cercana y entrega ese pedido antes de elegir el siguiente.'
        )


def _historial():
    try:
        registros, omitidas = historial()
    except ValueError as error:
        st.error(str(error))
        return
    if omitidas:
        st.warning(f'Se omitieron {omitidas} líneas de historial que no se pudieron leer.')
    if not registros:
        st.info('Todavía no hay rutas registradas.')
        return
    a, b = st.columns([2, 1])
    consulta = a.text_input('Filtrar por identificador, repartidor o fecha', max_chars=100, key='historial_busqueda')
    vehiculo = b.selectbox('Filtrar por vehículo', ['Todos', 'moto', 'bicicleta'], key='historial_vehiculo')
    consulta = consulta.casefold().strip()
    filas = []
    for ruta in registros:
        fecha = ruta.get('fecha_reparto') or str(ruta.get('fecha_hora', ''))[:10]
        texto = ' '.join(str(campo) for campo in (ruta['id'], ruta.get('repartidor', ''), fecha))
        if consulta not in texto.casefold() or (vehiculo != 'Todos' and ruta.get('vehiculo') != vehiculo):
            continue
        pedidos = ruta.get('pedidos') or []
        filas.append({'Ruta': ruta['id'], 'Repartidor': ruta.get('repartidor'),
                      'Vehículo': ruta.get('vehiculo'), 'Fecha': fecha, 'Km': ruta.get('km'),
                      'Minutos': ruta.get('minutos'), 'Pago (USD)': ruta.get('pago_usd'),
                      'Pedidos': ', '.join(str(p.get('codigo', '')) for p in pedidos if isinstance(p, dict))})
    if filas:
        st.dataframe(filas, hide_index=True, width='stretch', column_config={
            campo: st.column_config.NumberColumn(format='%.2f') for campo in ('Km', 'Minutos', 'Pago (USD)')
        })
    else:
        st.info('No hay rutas que coincidan con estos filtros.')


def registro(estado):
    titulo('history', 'Registro de rutas', 'Asigna una ruta calculada y consulta el historial local.')
    st.subheader('Registrar la última ruta')
    ruta = estado.ruta
    if exacta(ruta):
        formulario_registro(ruta['id'], lambda nombre, vehiculo, confirmado:
                            registrar(ruta, nombre, vehiculo, confirmado))
    else:
        st.info('Calcula una ruta factible antes de registrar una asignación.')
    st.subheader('Historial de rutas asignadas')
    _historial()


def _usar_clave(estado):
    cambiar_clave(estado, st.session_state.get('clave_gemini', ''))
    st.session_state['clave_gemini'] = ''


def configuracion(estado):
    from rapiandes.knowledge import LUGARES, NORMATIVA, Conocimiento, estado_indices

    titulo('settings', 'Configuración', 'Gestiona Gemini, las bases de conocimiento y esta sesión.')
    izquierda, derecha = st.columns([1, 1], gap='large')
    with izquierda:
        with st.container(border=True):
            st.subheader('Conexión con Gemini')
            st.caption(f'Conversación y visión · {MODEL}\n\nEmbeddings · {EMBED_MODEL}')
            with st.form('configurar_gemini'):
                st.text_input('API key de Gemini', type='password', key='clave_gemini',
                              max_chars=512, help='La clave ingresada se conserva solo en esta sesión.')
                st.form_submit_button('Usar esta clave', type='primary', on_click=_usar_clave,
                                      args=(estado,), icon=':material/key:')
            if estado.clave:
                st.write(estado.conexion or 'Clave configurada. La conexión se comprueba al usar Gemini.')
                st.button('Desconectar Gemini', on_click=cambiar_clave, args=(estado, ''), key='desconectar_gemini')
            else:
                st.info('Gemini está desconectado. El planificador sigue disponible.')
            almacenada = os.getenv('GOOGLE_API_KEY', '').strip()
            if almacenada and estado.clave != almacenada:
                st.button('Usar clave del entorno', on_click=cambiar_clave, args=(estado, almacenada))

    with derecha:
        with st.container(border=True):
            st.subheader('Bases de conocimiento')
            try:
                bases = estado_indices()
            except Exception:
                bases = {}
                st.error('No se pudo abrir el índice local de Chroma.')
            nombres = {NORMATIVA: 'Normativa', LUGARES: 'Fichas de restaurantes'}
            if bases:
                st.dataframe([{'Colección': nombres[k], 'Documentos': f'{d["indexados"]}/{d["esperados"]}',
                               'Estado': 'Vigente' if d['vigente'] else 'Pendiente'} for k, d in bases.items()],
                             hide_index=True, width='stretch')
            vigente = bool(bases) and all(d['vigente'] for d in bases.values())
            st.caption('Preparar los índices utiliza embeddings de Gemini para los documentos nuevos o modificados.')
            if st.button('Preparar bases de conocimiento', type='primary', icon=':material/storage:',
                         disabled=not estado.clave or vigente):
                try:
                    with st.spinner('Indexando las fuentes. La indexación se puede reanudar…'):
                        Conocimiento(estado.clave).indexar()
                    invalidar_agente(estado, conservar_imagen=True)
                    estado.conexion = 'Bases preparadas. La conexión de chat se comprueba al enviar una consulta.'
                    st.rerun()
                except Exception as error:
                    estado.conexion = error_gemini(error)
                    st.error(estado.conexion)

    with st.container(border=True):
        st.subheader('Consumo de la sesión')
        uso = estado.agente.medidas.resumen() if estado.agente else None
        if uso:
            a, b, c = st.columns(3)
            a.metric('Respuestas de Gemini', uso['llamadas'])
            b.metric('Tokens de entrada medidos', uso['input_tokens'] if uso['llamadas_con_medicion'] else '—')
            c.metric('Tokens de salida medidos', uso['output_tokens'] if uso['llamadas_con_medicion'] else '—')
            if uso['usd_referencia'] is not None:
                st.caption(f'Estimación orientativa · USD {uso["usd_referencia"]:.6f} · '
                           f'{uso["llamadas_con_medicion"]} respuestas con métricas proporcionadas por Gemini.')
            st.caption('Las cifras excluyen embeddings, reintentos del proveedor y respuestas sin metadatos. Consulta a Google para la facturación.')
        else:
            st.caption('Aún no hay consumo de Gemini para mostrar.')
        st.button('Reiniciar conversación y comanda', icon=':material/restart_alt:', key='cfg_reset',
                  on_click=nueva_conversacion, args=(estado,))


def guia(estado):
    titulo('menu_book', 'Guía de demostración', 'Recorre el caso académico de cinco pedidos.')
    st.markdown(
        '1. En **Configuración**, ingresa tu clave y prepara las dos bases de conocimiento.\n'
        '2. Abre **Lectura de comandas**, carga **comanda_RA-2041.png**, analiza y confirma los datos visibles.\n'
        '3. En **Planificador de rutas**, carga el escenario de cinco pedidos. Incorpora la comanda confirmada '
        'y revisa los supuestos de preparación y compartimentos.\n'
        '4. Calcula y revisa el mapa, las diez paradas, la frescura del helado y el pago al repartidor.\n'
        '5. En **Comparación de algoritmos**, consulta kilómetros de reparto, minutos y milisegundos de cálculo.\n'
        '6. En **Registro de rutas**, completa el nombre y vehículo, autoriza el registro y revisa el historial.'
    )
    st.caption('Para verificar solo el motor vial, abre Inicio y calcula el escenario académico sin clave.')
    with st.expander('Casos de control del Semillero'):
        st.markdown(
            '- Cliente ausente. Cita Políticas §9 (espera de cinco minutos y dos llamadas).\n'
            '- Capacidad en moto. Cita Políticas §3 (tres pedidos).\n'
            '- Tarifa de envío del restaurante. La normativa carece de esa información.\n'
            '- Recogida en Mc Donald’s. Aclara la sucursal.\n'
            '- Entrega en Cumbayá. Comprueba que queda fuera de cobertura.\n'
            '- Registro sin vehículo. Solicita el dato obligatorio y deja la ruta sin guardar.'
        )
    acceso('Abrir el planificador', 'Planificador de rutas', 'route', 'guia-plan')
