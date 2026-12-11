"""Edición de pedidos, selección de puntos y ejecución del motor de rutas."""
import json
from datetime import date, time

import streamlit as st
from pydantic import ValidationError

from rapiandes.geography import buscar_direccion, catalogo_direcciones, coordenadas_punto, fichas, parroquia
from rapiandes.service import calcular, errores_validacion
from .components import ATENCION_MAPA, acceso, comparar, descargas, economia_y_restricciones
from .components import exacta, indicadores, itinerario, mapa, titulo
from .state import MAX_PEDIDOS, agregar_pedido, cargar_borrador, datos_borrador
from .state import escenario_demo, quitar_pedido, usar_resultado

TIPOS = {'caliente': 'Caliente', 'fria': 'Fría o bebida', 'helada': 'Postre helado'}
SUPUESTOS = (
    'RA-2041 está lista a las 12:52, siete minutos después de la salida. RA-2042 y RA-2044 se '
    'consideran calientes, RA-2045 fría y RA-2043 helada. Los otros pedidos están listos a la salida '
    'y se declaran compartimentos separados.'
)


def calcular_en_interfaz(estado, datos):
    try:
        with st.spinner('Calculando distancias y verificando las restricciones…'):
            usar_resultado(estado, calcular(datos))
        return True
    except ValidationError as error:
        st.error('Revisa los datos de planificación.\n\n' + '\n\n'.join(errores_validacion(error)))
    except (ValueError, OSError) as error:
        st.error(str(error) if isinstance(error, ValueError) else 'No se pudieron leer los datos de rutas.')
    return False


def _guardar(datos, campo, clave, convertir=None):
    valor = st.session_state[clave]
    datos[campo] = convertir(valor) if valor is not None and convertir else valor


def _selector_punto(columna, etiqueta, opciones, datos, campo, prefijo):
    actual = datos[campo]
    puntos = {nombre: coordenadas_punto(punto) for nombre, punto in opciones.items()}
    if actual and actual not in puntos.values():
        puntos[f'{actual["nombre"]} · Punto del borrador'] = actual
    seleccion = next((i for i, punto in enumerate(puntos.values()) if punto == actual), None)
    clave = f'{prefijo}_{campo}'
    columna.selectbox(etiqueta, list(puntos), index=seleccion, key=clave,
                      placeholder='Selecciona una ubicación',
                      on_change=_guardar, args=(datos, campo, clave, puntos.__getitem__))


def _editar_pedidos(estado, destinos, prefijo):
    restaurantes = {f'{f["nombre"]} · {f["direccion"]} · {f["id"]}': f for f in fichas()}
    restaurantes = dict(sorted(restaurantes.items(), key=lambda item: item[0].casefold()))
    pedidos = estado.borrador['pedidos']
    izquierda, derecha = st.columns([3, 2])
    izquierda.subheader(f'Pedidos · {len(pedidos)} de {MAX_PEDIDOS}')
    derecha.button('Añadir pedido', icon=':material/add:', key='anadir_pedido',
                   on_click=agregar_pedido, args=(estado,), disabled=len(pedidos) >= MAX_PEDIDOS)
    for indice, pedido in enumerate(pedidos, 1):
        clave = f'{prefijo}_{pedido["id_edicion"]}'
        nombre = f'Pedido {indice}' + (f' · {pedido["codigo"]}' if pedido['codigo'] else '')
        with st.expander(nombre, expanded=True):
            codigo, tipo, espera = st.columns([1, 1.1, 1])
            codigo.text_input('Código de pedido', value=pedido['codigo'], max_chars=33,
                              placeholder='RA-2041', key=f'{clave}_codigo',
                              on_change=_guardar, args=(pedido, 'codigo', f'{clave}_codigo', str.strip))
            tipo.selectbox('Tipo de alimento', list(TIPOS), format_func=TIPOS.__getitem__,
                           index=list(TIPOS).index(pedido['tipo']) if pedido['tipo'] else None,
                           key=f'{clave}_tipo', placeholder='Selecciona un tipo',
                           on_change=_guardar, args=(pedido, 'tipo', f'{clave}_tipo'))
            espera.number_input('Listo en (min)', min_value=0.0, max_value=240.0, step=1.0,
                                value=pedido['listo_min'], key=f'{clave}_listo',
                                help='Minutos desde la hora de salida. Ingresa 0 si el pedido ya está listo.',
                                on_change=_guardar, args=(pedido, 'listo_min', f'{clave}_listo'))
            recogida, entrega = st.columns(2)
            _selector_punto(recogida, 'Restaurante de recogida', restaurantes, pedido, 'recogida', clave)
            _selector_punto(entrega, 'Dirección de entrega', destinos, pedido, 'entrega', clave)
            st.button('Quitar pedido', icon=':material/delete:', key=f'{clave}_quitar',
                      on_click=quitar_pedido, args=(estado, pedido['id_edicion']), disabled=len(pedidos) <= 1)


def _geocodificar(estado):
    with st.expander('Verificar otra dirección de Quito'):
        direccion = st.text_input('Dirección o intersección', max_chars=200, key='direccion_externa',
                                  help='Si no figura en el catálogo, la consulta se envía a Nominatim.')
        if st.button('Buscar ubicación', icon=':material/search:', disabled=len(direccion.strip()) < 3):
            with st.spinner('Buscando la ubicación…'):
                estado.resultado_geocodificacion = buscar_direccion(direccion)
        datos = estado.resultado_geocodificacion
        if not datos:
            return
        candidatos = datos['candidatos']
        if not candidatos:
            st.warning(datos.get('mensaje', 'No se encontró una ubicación.'))
            return
        indice = st.selectbox('Candidatos', list(range(len(candidatos))), key='punto_externo',
                              format_func=lambda i: candidatos[i]['nombre'])
        punto = candidatos[indice]
        zona = parroquia(punto)
        st.caption(f'{datos["fuente"]} · {punto["lat"]:.6f}, {punto["lon"]:.6f}')
        if zona:
            st.success(f'Dentro de cobertura · {zona}')
            if st.button('Confirmar y añadir a las ubicaciones del borrador', key='confirmar_punto'):
                nuevo = coordenadas_punto(punto)
                if nuevo not in estado.puntos_confirmados:
                    estado.puntos_confirmados.append(nuevo)
                estado.resultado_geocodificacion = None
                st.rerun()
        else:
            st.warning('Fuera de cobertura. Las Políticas §2 impiden asignar una entrega en este punto.')


def _json_avanzado(estado):
    with st.expander('Edición avanzada en JSON'):
        st.caption('Importa un borrador con coordenadas. El motor verifica cobertura y acceso a la red al calcular.')
        clave = f'json_{estado.revision_borrador}'
        texto = st.text_area('Solicitud de planificación', max_chars=32_000, height=240, key=clave,
                             value=json.dumps(datos_borrador(estado), ensure_ascii=False, indent=2))
        importar, sincronizar = st.columns(2)
        if importar.button('Cargar JSON en el formulario', key='cargar_json'):
            try:
                cargar_borrador(estado, json.loads(texto))
            except json.JSONDecodeError:
                st.error('El texto no es JSON válido.')
            except ValidationError as error:
                st.error('\n\n'.join(errores_validacion(error)))
            else:
                st.rerun()
        if sincronizar.button('Copiar el borrador actual al editor', key='sincronizar_json'):
            estado.revision_borrador += 1
            st.rerun()


def _formulario(estado):
    izquierda, derecha = st.columns([2, 1])
    izquierda.markdown('Completa la salida y los pedidos para calcular sobre la red vial.')
    if derecha.button('Cargar escenario de cinco pedidos', icon=':material/science:', width='stretch'):
        cargar_borrador(estado, escenario_demo(), demo=True)
        st.rerun()

    confirmar_escenario = True
    if estado.borrador_demo:
        with st.expander('Supuestos del escenario académico', expanded=estado.ruta is None):
            st.caption(SUPUESTOS)
            confirmar_escenario = st.checkbox('Revisé los supuestos de este borrador académico',
                                              key=f'demo_plan_{estado.revision_borrador}')

    _geocodificar(estado)
    destinos = {p['nombre']: p for p in [*catalogo_direcciones(), *estado.puntos_confirmados]}
    origenes = {**destinos, **{f'{f["nombre"]} · {f["direccion"]} · {f["id"]}': f for f in fichas()}}
    borrador = estado.borrador
    prefijo = f'plan_{estado.revision_borrador}'
    with st.container(border=True):
        st.subheader('Salida y vehículo')
        origen, fecha, hora, vehiculo = st.columns([2.1, 1.1, 1, 1])
        _selector_punto(origen, 'Punto de origen', origenes, borrador, 'origen', prefijo)
        fecha.date_input('Fecha de reparto', value=date.fromisoformat(borrador['fecha']),
                         key=f'{prefijo}_fecha', format='DD/MM/YYYY',
                         on_change=_guardar, args=(borrador, 'fecha', f'{prefijo}_fecha', date.isoformat))
        hora.time_input('Hora de salida', value=time.fromisoformat(borrador['hora_inicio'])
                        if borrador['hora_inicio'] else None, step=60,
                        key=f'{prefijo}_hora', on_change=_guardar,
                        args=(borrador, 'hora_inicio', f'{prefijo}_hora', lambda valor: valor.isoformat(timespec='minutes')))
        vehiculo.selectbox('Vehículo', ['moto', 'bicicleta'], index=['moto', 'bicicleta'].index(borrador['vehiculo']),
                           format_func=str.capitalize, key=f'{prefijo}_vehiculo',
                           on_change=_guardar, args=(borrador, 'vehiculo', f'{prefijo}_vehiculo'))
        if borrador['vehiculo'] == 'bicicleta':
            st.warning('El grafo vial disponible solo permite emitir rutas validadas para moto.')
        st.checkbox('Declaro compartimentos separados para alimentos calientes y helados',
                    value=borrador['compartimentos_separados'], key=f'{prefijo}_compartimentos',
                    on_change=_guardar, args=(borrador, 'compartimentos_separados', f'{prefijo}_compartimentos'))

    _editar_pedidos(estado, destinos, prefijo)
    if st.button('Calcular ruta', type='primary', icon=':material/route:', key='calcular_plan',
                 disabled=not confirmar_escenario):
        if calcular_en_interfaz(estado, datos_borrador(estado)):
            st.rerun()
    _json_avanzado(estado)


def _resultado(estado):
    ruta = estado.ruta
    if not ruta:
        st.info('La ruta se mostrará aquí después de completar el formulario y calcular.')
        return
    if datos_borrador(estado) != ruta['solicitud']:
        st.caption('Se muestra el último cálculo. El borrador actual contiene otros datos.')
    if exacta(ruta):
        st.caption(f'{ruta["id"]} · {ruta["solicitud"]["fecha"]} · Salida {ruta["solicitud"]["hora_inicio"]}')
        indicadores(ruta)
        mapa_col, orden_col = st.columns([1.15, 1])
        with mapa_col:
            html = mapa(ruta, altura=490)
        with orden_col:
            st.markdown('**Itinerario de recogidas y entregas**')
            itinerario(ruta)
        descargas(ruta, html)
        economia_y_restricciones(ruta)
        acceso('Abrir registro de rutas', 'Registro de rutas', 'edit_note', 'plan-registro')
    else:
        st.error(ruta['mensaje'])
    with st.container(border=True):
        st.subheader('Comparación de algoritmos')
        comparar(ruta)


def planificador(estado):
    titulo('route', 'Planificador de rutas', ATENCION_MAPA)
    etiquetas = ['Datos de planificación', 'Ruta e itinerario']
    editar, resultado = st.tabs(etiquetas, default=etiquetas[bool(estado.ruta)],
                               key=f'vista_plan_{estado.revision_ruta}')
    with editar:
        _formulario(estado)
    with resultado:
        _resultado(estado)
