"""Punto de entrada de la interfaz de RapiAndes."""
from pathlib import Path

import streamlit as st

from rapiandes.ui.conversation import asistente, comandas
from rapiandes.ui.pages import comparacion, configuracion, guia, inicio, registro
from rapiandes.ui.planner import planificador
from rapiandes.ui.state import estado_sesion

SECCIONES = {
    'Inicio': ('home', inicio),
    'Asistente IA': ('forum', asistente),
    'Planificador de rutas': ('route', planificador),
    'Lectura de comandas': ('document_scanner', comandas),
    'Comparación de algoritmos': ('bar_chart', comparacion),
    'Registro de rutas': ('history', registro),
    'Configuración': ('settings', configuracion),
    'Guía de demostración': ('menu_book', guia),
}

MARCA = '''
<div class="rapi-brand">
    <span class="rapi-symbol" aria-hidden="true"><i></i><b></b><em></em></span>
    <div><strong>RapiAndes</strong><small>Inteligencia logística</small></div>
</div>
'''


def main():
    st.set_page_config(page_title='RapiAndes · Inteligencia logística', page_icon=':material/route:',
                       layout='wide', initial_sidebar_state='auto')
    st.html(Path(__file__).parent / 'rapiandes/ui/style.css')
    estado = estado_sesion()
    destino = st.session_state.pop('destino_navegacion', None)
    if destino:
        st.session_state.navegacion = destino
    with st.sidebar:
        st.html(MARCA)
        seccion = st.radio(
            'Navegación', list(SECCIONES), label_visibility='collapsed', key='navegacion',
            format_func=lambda nombre: f':material/{SECCIONES[nombre][0]}: {nombre}',
        )
        st.divider()
        conectado = 'Clave de Gemini configurada' if estado.clave else 'Gemini sin configurar'
        estado_css = 'activo' if estado.clave else 'inactivo'
        st.html(f'<div class="rapi-status {estado_css}"><i></i>{conectado}</div>')
        st.caption('Quito, Ecuador · Operación académica')
    SECCIONES[seccion][1](estado)


if __name__ == '__main__':
    main()
