"""Interfaz del asistente, lectura de comandas y confirmación de registro."""
import hashlib
import json

import streamlit as st

from rapiandes.ai_support import LIMITE_IMAGEN, error_gemini, preparar_imagen
from .components import acceso, titulo
from .state import agente_sesion, importar_comanda, ir_a, limpiar_comanda, nueva_conversacion, usar_resultado

SUGERENCIAS = (
    '¿Qué hago si el cliente no contesta?',
    '¿Cuántos pedidos puedo llevar a la vez en moto?',
    'Recoge un pedido en Mc Donald’s.',
)
CAMPOS_COMANDA = {
    'codigo': 'Código del pedido', 'restaurante': 'Restaurante', 'tipo': 'Tipo de alimento',
    'preparacion_min': 'Preparación en minutos', 'hora_comanda': 'Hora de la comanda',
    'fecha': 'Fecha', 'direccion_entrega': 'Dirección de entrega', 'referencia': 'Referencia',
    'telefono': 'Teléfono', 'observaciones': 'Observaciones',
}


def formulario_registro(identificador, al_confirmar, *, nombre='', vehiculo='', prefijo='registro'):
    """Solo ejecuta al_confirmar después de una interacción explícita con el formulario."""
    with st.form(f'{prefijo}_{identificador}', border=True):
        st.markdown(f'**Ruta {identificador}**')
        a, b = st.columns(2)
        nombre = a.text_input('Nombre del repartidor', value=nombre, max_chars=100)
        opciones = ['', 'moto', 'bicicleta']
        vehiculo = b.selectbox('Vehículo del registro', opciones, index=opciones.index(vehiculo),
                              format_func=lambda v: v.capitalize() or 'Selecciona un vehículo')
        autorizado = st.checkbox('Autorizo el registro de esta ruta con los datos indicados')
        guardar = st.form_submit_button('Guardar registro', icon=':material/save:', type='primary')
    if not guardar:
        return None
    resultado = al_confirmar(nombre, vehiculo, autorizado)
    if resultado.get('ok'):
        st.success('La ruta ya estaba registrada.' if resultado.get('duplicado') else 'Ruta registrada correctamente.')
    elif resultado.get('falta'):
        st.warning('Falta completar ' + ', '.join(resultado['falta']))
    else:
        st.error(resultado.get('error', 'No se pudo registrar la ruta.'))
    return resultado


def _mensaje(item, mostrar_herramientas):
    from rapiandes.agents import fuentes_consultadas

    with st.chat_message(item['rol']):
        st.markdown(item['texto'])
        fuentes = fuentes_consultadas(item.get('pasos', []))
        if fuentes:
            with st.expander('Fuentes consultadas'):
                for fuente in fuentes:
                    st.markdown(f'**{fuente["titulo"]}** · {fuente["fuente"]} §{fuente["seccion"]}')
                    st.text(fuente['texto'])
        if mostrar_herramientas and item.get('pasos'):
            with st.expander('Herramientas utilizadas'):
                for paso in item['pasos']:
                    st.markdown(f'**{paso["herramienta"].replace("_", " ").capitalize()}**')
                    try:
                        st.json(json.loads(paso['resultado']), expanded=False)
                    except json.JSONDecodeError:
                        st.text(paso['resultado'])


def _enviar(estado, pregunta):
    item = {'rol': 'user', 'texto': pregunta}
    actual = estado.ruta
    try:
        agente = agente_sesion(estado)
        estado.mensajes.append(item)
        _mensaje(item, estado.mostrar_herramientas)
        with st.spinner('Consultando las fuentes y herramientas de RapiAndes…'):
            respuesta, pasos = agente.conversar(pregunta, estado.thread)
        estado.conexion = 'Gemini respondió en esta sesión.'
        if agente.ultima and agente.ultima is not actual:
            usar_resultado(estado, agente.ultima, desde_chat=True)
        item = {'rol': 'assistant', 'texto': respuesta, 'pasos': pasos}
    except Exception as error:
        if not estado.mensajes or estado.mensajes[-1] is not item:
            estado.mensajes.append(item)
            _mensaje(item, estado.mostrar_herramientas)
        estado.conexion = error_gemini(error)
        item = {'rol': 'assistant', 'texto': estado.conexion}
    estado.mensajes.append(item)
    _mensaje(item, estado.mostrar_herramientas)


def asistente(estado):
    titulo('forum', 'Asistente IA', 'Consulta la normativa, localiza establecimientos y planifica con Gemini.')
    controles, atajo = st.columns([2, 1])
    controles.button('Nueva conversación', icon=':material/add_comment:', key='nuevo_chat',
                     on_click=nueva_conversacion, args=(estado,))
    atajo.button('Leer una comanda', icon=':material/document_scanner:',
                 on_click=ir_a, args=('Lectura de comandas',))
    listo = False
    if estado.clave:
        from rapiandes.knowledge import estado_indices

        try:
            listo = all(d['vigente'] for d in estado_indices().values())
        except Exception:
            st.error('No se pudo leer Chroma. Revisa el estado de las bases en Configuración.')
    if not listo:
        mensaje = ('Configura una clave de Gemini para activar el asistente.'
                   if not estado.clave else 'Prepara las dos bases de conocimiento para habilitar el chat.')
        st.info(mensaje)
        acceso('Abrir Configuración', 'Configuración', 'settings', 'chat-config')

    clave = 'mostrar_tools'
    st.toggle('Mostrar herramientas utilizadas', value=estado.mostrar_herramientas, key=clave,
              on_change=lambda: setattr(estado, 'mostrar_herramientas', st.session_state[clave]))
    sugerencia = None
    if not estado.mensajes:
        with st.chat_message('assistant'):
            st.markdown('Hola, soy el asistente de RapiAndes. Puedo consultar las reglas, localizar restaurantes y preparar una ruta.')
        columnas = st.columns(3)
        for i, (columna, texto) in enumerate(zip(columnas, SUGERENCIAS)):
            if columna.button(texto, key=f'sugerencia_{i}', disabled=not listo, width='stretch'):
                sugerencia = texto
    for item in estado.mensajes:
        _mensaje(item, estado.mostrar_herramientas)
    pregunta = st.chat_input('Escribe tu consulta', disabled=not listo, max_chars=6000) or sugerencia
    if pregunta and listo:
        _enviar(estado, pregunta)

    if estado.agente:
        propuesta = estado.agente.contexto(estado.thread).propuesta_registro
        if propuesta:
            id_ruta = propuesta['id']
            resultado = formulario_registro(
                id_ruta,
                lambda nombre, vehiculo, confirmado: estado.agente.confirmar_registro(
                    estado.thread, id_ruta, nombre, vehiculo, confirmado),
                nombre=propuesta['nombre'], vehiculo=propuesta['vehiculo'], prefijo='chat_registro',
            )
            if resultado and resultado.get('ok'):
                texto = f'La ruta {id_ruta} ya está en el registro de rutas.'
                estado.mensajes.append({'rol': 'assistant', 'texto': texto})


def _leer_archivo(estado, archivo):
    if not archivo:
        return
    if archivo.size > LIMITE_IMAGEN:
        limpiar_comanda(estado)
        st.error('La imagen supera el máximo de 8 MB.')
        return
    datos = archivo.getvalue()
    huella = hashlib.sha256(datos).hexdigest()
    if huella == estado.huella_imagen:
        return
    limpiar_comanda(estado)
    try:
        estado.imagen = preparar_imagen(datos, archivo.type)
    except ValueError as error:
        st.error(str(error))
        return
    estado.huella_imagen = huella
    estado.nombre_imagen = archivo.name


def _editar_comanda(estado):
    from rapiandes.agents import Comanda

    datos = estado.comanda_confirmada or estado.comanda
    faltantes = [etiqueta for campo, etiqueta in CAMPOS_COMANDA.items() if datos.get(campo) in (None, '')]
    if faltantes:
        st.warning('Revisa los campos sin leer o sin dato. ' + ', '.join(faltantes) + '.')
    st.caption('La extracción puede contener errores. Revisa los campos antes de enviarlos al planificador.')
    mostrar_telefono = st.checkbox('Mostrar teléfono en esta sesión', key='ver_telefono_comanda')
    confirmados = {}
    with st.form(f'validar_comanda_{estado.revision_comanda}', border=True):
        columnas = st.columns(2)
        for i, (campo, etiqueta) in enumerate(CAMPOS_COMANDA.items()):
            columna = columnas[i % 2]
            if campo == 'telefono' and not mostrar_telefono:
                if datos[campo]:
                    columna.caption('Teléfono disponible · oculto')
                confirmados[campo] = datos[campo]
            elif campo == 'preparacion_min':
                confirmados[campo] = columna.number_input(etiqueta, min_value=0, max_value=240,
                                                           value=datos[campo], step=1)
            else:
                maximo = Comanda.model_fields[campo].metadata[0].max_length
                valor = columna.text_input(etiqueta, value=datos[campo] or '', max_chars=maximo)
                confirmados[campo] = valor.strip() or None
        confirmados['legible'] = st.checkbox('La comanda es legible', value=datos['legible'])
        confirmar = st.form_submit_button('Confirmar datos', icon=':material/check:', type='primary')
    if confirmar:
        estado.comanda_confirmada = Comanda.model_validate(confirmados).model_dump()
        if estado.agente:
            estado.agente.confirmar_comanda(estado.comanda_confirmada, estado.thread)
    if estado.comanda_confirmada:
        st.success('Datos confirmados para esta conversación.')
        a, b = st.columns(2)
        if a.button('Usar comanda en el planificador', icon=':material/route:', width='stretch'):
            try:
                importar_comanda(estado)
            except ValueError as error:
                st.error(str(error))
            else:
                ir_a('Planificador de rutas')
                st.rerun()
        with b:
            acceso('Continuar en el asistente', 'Asistente IA', 'forum', 'comanda-chat')
    with st.expander('Datos estructurados de la comanda'):
        st.json({k: v for k, v in (estado.comanda_confirmada or estado.comanda).items()
                 if k != 'telefono' or mostrar_telefono}, expanded=False)


def comandas(estado):
    titulo('document_scanner', 'Lectura de comandas', 'Extrae los datos de un pedido y confirma lo que vas a usar.')
    carga, resultado = st.columns([1, 1.2], gap='large')
    with carga:
        with st.container(border=True):
            st.subheader('Imagen de la comanda')
            archivo = st.file_uploader('PNG o JPEG · hasta 8 MB', type=['png', 'jpg', 'jpeg'],
                                       key=f'imagen_comanda_{estado.revision_comanda}')
            _leer_archivo(estado, archivo)
            if estado.imagen:
                st.image(estado.imagen, caption=estado.nombre_imagen, width='stretch')
                st.button('Quitar imagen', icon=':material/delete:', key='borrar_comanda',
                          on_click=limpiar_comanda, args=(estado,))
            else:
                st.caption('Usa una imagen nítida que incluya toda la comanda.')
            analizar = st.button('Analizar comanda', icon=':material/document_scanner:', type='primary',
                                 disabled=not estado.clave or estado.imagen is None)
            if not estado.clave:
                st.info('Configura Gemini para analizar la imagen. La vista previa está disponible sin clave.')
                acceso('Abrir Configuración', 'Configuración', 'settings', 'comanda-config')
    with resultado:
        st.subheader('Datos del pedido')
        if analizar:
            try:
                agente = agente_sesion(estado)
                with st.spinner('Leyendo la comanda con Gemini…'):
                    estado.comanda = agente.leer_imagen(estado.imagen, 'image/jpeg')
                estado.comanda_confirmada = None
                agente.contexto(estado.thread).comanda = None
                estado.revision_comanda += 1
                estado.conexion = 'Gemini respondió en esta sesión.'
            except Exception as error:
                estado.conexion = error_gemini(error)
                st.error(estado.conexion)
        if estado.comanda:
            _editar_comanda(estado)
        else:
            st.info('Los datos extraídos aparecerán aquí después de analizar una imagen.')
