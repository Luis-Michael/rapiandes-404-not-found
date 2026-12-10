import json,os,uuid
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from rapiandes.config import ROOT,OUTPUT
from rapiandes.service import calcular,registrar

st.set_page_config(page_title='RapiAndes · Operaciones',page_icon='🛵',layout='wide')
st.title('RapiAndes')
st.caption('Asistente académico de reparto · Equipo 404 Not Found · Quito')
st.info('Planificación académica sobre un grafo de calles de diciembre de 2026. Los tiempos son estimados, sin tráfico en tiempo real.')
if 'thread' not in st.session_state:st.session_state.thread=uuid.uuid4().hex
if 'mensajes' not in st.session_state:st.session_state.mensajes=[]
with st.sidebar:
    st.header('Conexión con Gemini')
    key=st.text_input('API key',type='password',value=os.getenv('GOOGLE_API_KEY',''),help='Solo para esta sesión; no se incluye en archivos de entrega.')
    if st.button('Preparar bases de conocimiento',disabled=not key):
        try:
            from rapiandes.knowledge import Conocimiento
            with st.spinner('Indexando normativa y restaurantes…'):st.success(Conocimiento(key).indexar())
        except Exception as e:st.error('No se pudo indexar. Revisa clave, conexión y cuota de Gemini. '+type(e).__name__)
    if st.button('Nueva conversación'):
        for k in ['asistente','mensajes','ruta','comanda']:st.session_state.pop(k,None)
        st.session_state.thread=uuid.uuid4().hex;st.rerun()
    st.caption('Gemini requiere internet. El cálculo de rutas de demostración funciona sin clave.')

chat,demo,ayuda=st.tabs(['Conversación','Planificador y comparación','Guía de demostración'])
with demo:
    st.subheader('Escenario de cinco pedidos')
    st.warning('Supuestos editables: RA-2041 listo a las 12:52 (12:40 + 12 min). Los otros cuatro pedidos se consideran listos; Pizza Planet y El Hornero calientes, Los Ceviches fría. Compartimentos separados. Revisa estos datos antes de calcular.')
    default=(ROOT/'datos_adicionales/escenario_demo.json').read_text(encoding='utf8')
    datos=st.text_area('Datos de planificación en JSON',value=default,height=270)
    confirmado=st.checkbox('Revisé los datos y los supuestos de esta demostración')
    if st.button('Calcular y comparar rutas',disabled=not confirmado,type='primary'):
        try:
            with st.spinner('Calculando sobre las calles de Quito…'):r=calcular(json.loads(datos))
            st.session_state.ruta=r
            if 'asistente' in st.session_state and r.get('id'):
                st.session_state.asistente.rutas[r['id']]=r;st.session_state.asistente.ultima=r
        except Exception as e:st.error(str(e))

def mostrar_ruta(r):
    if not r['exacto']['factible']:st.error(r['mensaje']);return
    x=r['exacto']['resultado'];a,b,c=st.columns(3)
    a.metric('Distancia',f"{x['km']:.2f} km");b.metric('Tiempo estimado',f"{x['minutos']:.1f} min");c.metric('Pago estimado',f"USD {x['pago_usd']:.2f}")
    st.caption(f"{r['id']} · {x['km_con_carga']:.2f} km con carga · {x['bonos']} bonos")
    st.dataframe(x['pasos'],hide_index=True,use_container_width=True)
    h=r['heuristica'];st.write({'exacto_ms':r['exacto']['calculo_ms'],'heuristica_ms':h['calculo_ms'],
        'heuristica_factible':h['factible'],'heuristica_km':h['resultado']['km'] if h['factible'] else None})
    mapa=(OUTPUT/r['mapa']).read_text(encoding='utf8');components.html(mapa,height=520)
    st.download_button('Descargar mapa',mapa,file_name=r['mapa'],mime='text/html')
    st.download_button('Descargar resultado',json.dumps(r,ensure_ascii=False,indent=2),file_name=r['id']+'.json')
    with st.expander('Registrar ruta asignada'):
        nombre=st.text_input('Nombre del repartidor (ficticio para pruebas)')
        veh=st.selectbox('Vehículo del registro',['','moto','bicicleta'])
        aprobar=st.checkbox('Solicito registrar esta ruta')
        if st.button('Guardar registro'):
            respuesta=registrar(r,nombre,veh,aprobar)
            if respuesta['ok']:st.success(respuesta)
            else:st.error(respuesta)
with chat:
    st.subheader('Consulta reglas, lugares o planifica un reparto')
    archivo=st.file_uploader('Comanda del pedido',type=['png','jpg','jpeg'])
    if key and 'asistente' not in st.session_state:
        try:
            from rapiandes.agents import Asistente
            st.session_state.asistente=Asistente(key)
        except Exception as e:st.warning('Primero prepara las bases de conocimiento. '+type(e).__name__)
    if st.button('Leer comanda',disabled=not archivo or 'asistente' not in st.session_state):
        try:
            with st.spinner('Leyendo imagen…'):st.session_state.comanda=st.session_state.asistente.leer_imagen(archivo.getvalue(),archivo.type)
        except Exception as e:st.error('No se pudo leer la imagen. '+type(e).__name__)
    if st.session_state.get('comanda'):st.json(st.session_state.comanda)
    for m in st.session_state.mensajes:
        with st.chat_message(m['role']):st.markdown(m['content'])
    pregunta=st.chat_input('Ejemplo: ¿Qué hago si el cliente no contesta?',disabled='asistente' not in st.session_state)
    if pregunta:
        st.session_state.mensajes.append({'role':'user','content':pregunta})
        with st.chat_message('user'):st.write(pregunta)
        try:
            with st.spinner('Consultando…'):respuesta,pasos=st.session_state.asistente.conversar(pregunta,st.session_state.thread)
            st.session_state.mensajes.append({'role':'assistant','content':respuesta})
            with st.chat_message('assistant'):
                st.markdown(respuesta)
                with st.expander('Herramientas utilizadas'):st.json(pasos)
            if st.session_state.asistente.ultima:st.session_state.ruta=st.session_state.asistente.ultima
        except Exception as e:st.error('No se completó la consulta. Revisa conexión o cuota; no se inventó una respuesta. '+type(e).__name__)
    if 'asistente' in st.session_state:
        with st.expander('Consumo de esta sesión'):
            st.json(st.session_state.asistente.medidas.resumen());st.caption('Tarifas configurables de referencia; no representa cobro de Google.')
with ayuda:
    st.markdown('''1. Prepara los índices con una clave de Gemini.
2. Sube `imagenes/comanda_RA-2041.png` y pulsa **Leer comanda**.
3. Indica origen, fecha, vehículo, hora, los otros pedidos, preparación y compartimentos.
4. Responde las aclaraciones; el asistente debe usar las herramientas para calcular.
5. Revisa el mapa y solicita el registro con nombre y vehículo.

**Controles:** cliente ausente; tarifa de envío desconocida; Mc Donald’s ambiguo; entrega en Cumbayá; registro sin vehículo.

**Alcance:** rutas abiertas de hasta 5 pedidos en moto; no tráfico vivo, no cupos de restaurante ni acceso real a edificios. Nuevas direcciones geocodificadas requieren verificación antes de añadirse al catálogo. El modo planificador permite probar cálculos sin Gemini.''')
if st.session_state.get('ruta'):
    st.divider();st.subheader('Última ruta calculada');mostrar_ruta(st.session_state.ruta)
