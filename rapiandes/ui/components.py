"""Componentes compartidos del panel, planificador y comparación."""
import json
import re
from datetime import datetime, timedelta

import altair as alt
import streamlit as st

from rapiandes.config import OUTPUT
from rapiandes.routing import LIMITES
from .state import ir_a

ATENCION_MAPA = 'Grafo vial de Quito y tiempos estimados. Sin tráfico ni seguimiento GPS en tiempo real.'
METODOS = {'exacto': 'Exacto con poda', 'heuristica': 'Vecino más cercano'}


def titulo(icono, nombre, descripcion):
    st.header(f':material/{icono}: {nombre}')
    st.caption(descripcion)


def acceso(etiqueta, seccion, icono, clave, *, primario=False):
    return st.button(etiqueta, icon=f':material/{icono}:', key=clave, width='stretch',
                     type='primary' if primario else 'secondary', on_click=ir_a, args=(seccion,))


def exacta(ruta):
    return (ruta or {}).get('exacto', {}).get('resultado')


def diferencia(ruta):
    exacto = exacta(ruta)
    heuristica = ruta['heuristica']['resultado']
    if not exacto or not heuristica:
        return None, None
    absoluta = heuristica['km'] - exacto['km']
    return absoluta, 100 * absoluta / heuristica['km'] if heuristica['km'] > 0 else None


def indicadores(ruta, *, completos=False):
    datos = exacta(ruta)
    distancia, tiempo, pago = st.columns(3)
    distancia.metric('Distancia optimizada', f'{datos["km"]:.2f} km', border=True)
    tiempo.metric('Tiempo de reparto', f'{datos["minutos"]:.1f} min', border=True)
    pago.metric('Pago estimado', f'USD {datos["pago_usd"]:.2f}', border=True)
    if completos:
        _, porcentaje = diferencia(ruta)
        ahorro = f'{porcentaje:.1f} %' if porcentaje is not None else 'Sin comparación'
        pedidos, paradas, reduccion = st.columns(3)
        pedidos.markdown(f'**{len(ruta["solicitud"]["pedidos"])}** pedidos planificados')
        paradas.markdown(f'**{len(datos["pasos"])}** paradas programadas')
        reduccion.markdown(f'**{ahorro}** de reducción de distancia' if porcentaje is not None
                           else '**Reducción de distancia** · Sin comparación')


def html_del_mapa(ruta):
    nombre = ruta.get('mapa', '')
    if not re.fullmatch(r'RUTA-[A-F0-9]{12}\.html', nombre):
        return None
    try:
        return (OUTPUT / nombre).read_text(encoding='utf-8')
    except (OSError, UnicodeError):
        return None


def mapa(ruta, altura=490):
    html = html_del_mapa(ruta)
    if html is None:
        st.warning('El archivo del mapa ya no está disponible. Calcula la ruta otra vez para recuperarlo.')
    else:
        st.iframe(html, height=altura, alt='Mapa de la ruta de reparto en Quito')
    return html


def descargas(ruta, html):
    mapa_col, datos_col = st.columns(2)
    if html is not None:
        mapa_col.download_button('Descargar mapa HTML', html, file_name=ruta['mapa'],
                                 mime='text/html', icon=':material/map:', width='stretch')
    datos_col.download_button('Descargar resultado', json.dumps(ruta, ensure_ascii=False, indent=2),
                              file_name=ruta['id'] + '.json', mime='application/json',
                              icon=':material/download:', width='stretch')


def itinerario(ruta):
    datos = exacta(ruta)
    pedidos = ruta['solicitud']['pedidos']
    inicio = datetime.fromisoformat(f'{ruta["solicitud"]["fecha"]}T{ruta["solicitud"]["hora_inicio"]}')
    filas = []
    for paso in datos['pasos']:
        indice = (paso['indice'] - 1) // 2
        recogida = paso['parada'].startswith('R')
        lugar = pedidos[indice]['recogida' if recogida else 'entrega']['nombre']
        fin = inicio + timedelta(minutes=paso['fin_min'])
        filas.append({'Parada': paso['parada'], 'Lugar': lugar, 'Pedido': paso['codigo'],
                      'Acción': 'Recoger' if recogida else 'Entregar', 'Hora prevista': fin.strftime('%H:%M'),
                      'Tramo (km)': paso['km_tramo'], 'Espera (min)': paso['espera_min'],
                      'Carga': paso['carga_despues']})
    st.dataframe(filas, hide_index=True, width='stretch', height=402, column_config={
        'Tramo (km)': st.column_config.NumberColumn(format='%.2f'),
        'Espera (min)': st.column_config.NumberColumn(format='%.1f'),
    })
    st.caption('R = recogida · E = entrega. La hora prevista incluye el servicio en la parada.')


def _grafico(filas, campo, unidad):
    datos = [{'Método': fila['Método'], 'Valor': fila[campo]} for fila in filas if fila[campo] is not None]
    if not datos:
        st.info('Los algoritmos no encontraron una ruta factible para medir este indicador.')
        return
    dominio = list(METODOS.values())
    grafico = (alt.Chart(alt.Data(values=datos)).mark_bar(cornerRadiusEnd=6, size=22)
               .encode(x=alt.X('Valor:Q', title=unidad, axis=alt.Axis(gridColor='#e2e8f0')),
                       y=alt.Y('Método:N', sort=dominio, title=None,
                               axis=alt.Axis(labelLimit=185, ticks=False, domain=False)),
                       color=alt.Color('Método:N', scale=alt.Scale(domain=dominio,
                                                                  range=['#0F766E', '#536C88']),
                                       legend=None),
                       tooltip=[alt.Tooltip('Método:N'), alt.Tooltip('Valor:Q', title=unidad, format='.2f')])
               .properties(height=107).configure_view(strokeWidth=0))
    st.altair_chart(grafico, width='stretch')


def comparar(ruta, *, graficos=False):
    if not ruta:
        st.info('Calcula una ruta para comparar el método exacto con el vecino más cercano.')
        acceso('Abrir el planificador', 'Planificador de rutas', 'route', 'comparar-plan')
        return

    filas = []
    for clave, nombre in METODOS.items():
        bloque = ruta[clave]
        datos = bloque['resultado'] or {}
        filas.append({'Método': nombre, 'Factibilidad': 'Factible' if bloque['factible'] else 'Sin solución',
                      'Distancia (km)': datos.get('km'), 'Reparto (min)': datos.get('minutos'),
                      'Cálculo (ms)': bloque['calculo_ms'],
                      'Orden de paradas': ' → '.join(p['parada'] for p in datos.get('pasos', []))})
    absoluta, porcentaje = diferencia(ruta)
    if absoluta is not None:
        valor = f'{absoluta:.2f} km menos con el método exacto'
        if porcentaje is not None:
            valor += f' · reducción del {porcentaje:.1f} %'
        st.markdown(f'**{valor}**')
    else:
        st.caption('La diferencia de distancia requiere dos rutas factibles.')
    st.dataframe(filas, hide_index=True, width='stretch', column_config={
        campo: st.column_config.NumberColumn(format='%.2f')
        for campo in ('Distancia (km)', 'Reparto (min)', 'Cálculo (ms)')
    })
    if graficos:
        medidas = {'Distancia': ('Distancia (km)', 'Distancia en kilómetros'),
                   'Tiempo de reparto': ('Reparto (min)', 'Minutos de reparto'),
                   'Tiempo de cálculo': ('Cálculo (ms)', 'Milisegundos de cómputo')}
        seleccionado = st.radio('Indicador del gráfico', list(medidas), horizontal=True,
                                label_visibility='collapsed', key='metrica_comparacion')
        _grafico(filas, *medidas[seleccionado])
        for fila in filas:
            st.markdown(f'**{fila["Método"]}**')
            st.text(fila['Orden de paradas'] or 'Sin orden factible')
    st.caption('Reparto = tiempo estimado en calle y paradas. Cálculo = tiempo del algoritmo, sin cargar el grafo.')


def economia_y_restricciones(ruta):
    datos = exacta(ruta)
    pedidos = ruta['solicitud']['pedidos']
    with st.container(border=True):
        st.subheader('Pago al repartidor')
        base, carga, bonos = st.columns(3)
        base.markdown(f'**USD {len(pedidos) * 1.5:.2f}** por entregas')
        carga.markdown(f'**{datos["km_con_carga"]:.2f} km** con carga · USD 0,35/km')
        bonos.markdown(f'**USD {datos["bonos"]:.2f}** en bonos')
        st.caption('Políticas §8 · El bono aplica al entregar antes de la mitad del límite del alimento.')
    with st.expander('Restricciones verificadas'):
        st.markdown(f'**Capacidad máxima usada** · {max(p["carga_despues"] for p in datos["pasos"])} de 3 en moto')
        st.markdown('**Cobertura y precedencia** · Ubicaciones verificadas; cada recogida antecede a su entrega.')
        compartimentos = ruta['solicitud']['compartimentos_separados']
        st.markdown(f'**Compartimentos separados declarados** · {"Sí" if compartimentos else "No requeridos para estos tipos"}')
        tipos = {pedido['codigo']: pedido['tipo'] for pedido in pedidos}
        filas = [{'Pedido': p['codigo'], 'Minutos con el pedido': p['edad_entrega_min'],
                  'Límite (min)': LIMITES[tipos[p['codigo']]]}
                 for p in datos['pasos'] if p['edad_entrega_min'] is not None]
        st.dataframe(filas, hide_index=True, width='stretch', column_config={
            'Minutos con el pedido': st.column_config.NumberColumn(format='%.2f'),
        })
