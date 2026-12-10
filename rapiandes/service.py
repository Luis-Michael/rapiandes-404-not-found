import json,uuid,html
from datetime import datetime
from zoneinfo import ZoneInfo
import networkx as nx
import folium
from filelock import FileLock
from .config import OUTPUT
from .models import Solicitud
from .routing import optimizar
from .geography import matriz,grafo

def calcular(datos):
    solicitud=Solicitud.model_validate(datos)
    # La red entregada es drive: no presentar como validada para bicicleta.
    if solicitud.vehiculo=='bicicleta':
        raise ValueError('El algoritmo soporta capacidad/velocidad de bicicleta, pero la red validada es drive. Falta una red ciclable verificada; no se emite ruta de bicicleta.')
    # Ventana del escenario soportado; otras fechas/horas pueden requerir accesos peatonales.
    hora=int(solicitud.hora_inicio[:2])*60+int(solicitud.hora_inicio[3:])
    if not (690<=hora<910 or 1080<=hora<1330):
        raise ValueError('No se asignan pedidos fuera de turno o en sus últimos 20 minutos (Manual §2).')
    if solicitud.fecha.weekday() in (4,5) and hora>=1140:
        raise ValueError('Viernes/sábado desde 19:00 requieren accesos peatonales en La Mariscal. Esta versión no valida rutas mixtas; pide otro horario.')
    ps=[solicitud.origen.model_dump()]
    for p in solicitud.pedidos:ps += [p.recogida.model_dump(),p.entrega.model_dump()]
    dist,nodos=matriz(ps)
    pedidos=[p.model_dump() for p in solicitud.pedidos]
    exacto=optimizar(pedidos,dist,solicitud.vehiculo,solicitud.hora_inicio)
    heuristica=optimizar(pedidos,dist,solicitud.vehiculo,solicitud.hora_inicio,exacto=False)
    resultado={'solicitud':solicitud.model_dump(mode='json'),'exacto':exacto,'heuristica':heuristica}
    if not exacto['factible']:
        resultado['mensaje']='No existe un orden factible en este modelo con estos datos. Avisar a soporte para reasignar (Políticas §5).'
        return resultado
    rid='RUTA-'+uuid.uuid4().hex[:12].upper();resultado['id']=rid
    mapa=folium.Map(location=[ps[0]['lat'],ps[0]['lon']],zoom_start=13)
    folium.Marker([ps[0]['lat'],ps[0]['lon']],tooltip='Origen: '+html.escape(ps[0]['nombre']),icon=folium.Icon(color='green')).add_to(mapa)
    g=grafo();actual=0
    for numero,paso in enumerate(exacto['resultado']['pasos'],1):
        destino=paso['indice']; recorrido=nx.shortest_path(g,nodos[actual],nodos[destino],weight='length',method='dijkstra')
        coords=[]
        for u,v in zip(recorrido,recorrido[1:]):
            edge=min(g[u][v].values(),key=lambda d:d['length'])
            geom=edge.get('geometry')
            if geom is not None:
                line=list(geom.coords)
                if abs(line[0][0]-g.nodes[u]['x'])+abs(line[0][1]-g.nodes[u]['y'])>abs(line[-1][0]-g.nodes[u]['x'])+abs(line[-1][1]-g.nodes[u]['y']):line.reverse()
                coords.extend((y,x) for x,y in line)
            else:coords.extend([(g.nodes[u]['y'],g.nodes[u]['x']),(g.nodes[v]['y'],g.nodes[v]['x'])])
        if coords:folium.PolyLine(coords,color='#176b87',weight=5,tooltip=f'Tramo {numero}').add_to(mapa)
        p=ps[destino]
        folium.Marker([p['lat'],p['lon']],tooltip=html.escape(f"{numero}. {paso['parada']} {p['nombre']}"),
            popup=html.escape(f"{paso['codigo']} | fin {paso['fin_min']:.1f} min | carga {paso['carga_despues']}"),
            icon=folium.DivIcon(html=f'<div style="background:#173c4d;color:white;border-radius:50%;width:26px;height:26px;text-align:center">{numero}</div>')).add_to(mapa)
        actual=destino
    mapa.fit_bounds([[p['lat'],p['lon']] for p in ps]);mapa.save(OUTPUT/f'{rid}.html')
    resultado['mapa']=f'{rid}.html'
    (OUTPUT/f'{rid}.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf8')
    return resultado

def registrar(resultado,nombre,vehiculo,confirmado=False,archivo=None):
    if not confirmado:return {'ok':False,'falta':['confirmación explícita del usuario para registrar']}
    faltan=[]
    if not isinstance(nombre,str) or not nombre.strip():faltan.append('nombre del repartidor')
    if vehiculo not in ['moto','bicicleta']:faltan.append('vehículo (moto o bicicleta)')
    if faltan:return {'ok':False,'falta':faltan}
    if any(c in nombre for c in '\n\r|') or len(nombre)>100:return {'ok':False,'error':'Nombre inválido'}
    if not resultado.get('id') or not resultado.get('exacto',{}).get('factible'):return {'ok':False,'error':'Se requiere una ruta factible calculada por el sistema.'}
    if resultado['solicitud']['vehiculo']!=vehiculo:return {'ok':False,'error':'El vehículo no coincide con la ruta calculada.'}
    archivo=archivo or OUTPUT/'registro_rutas.txt'
    registro={'id':resultado['id'],'fecha_hora':datetime.now(ZoneInfo('America/Guayaquil')).isoformat(),
              'repartidor':nombre.strip(),'vehiculo':vehiculo,'pedidos':resultado['solicitud']['pedidos'],**resultado['exacto']['resultado']}
    with FileLock(str(archivo)+'.lock'):
        if archivo.exists() and any(json.loads(l)['id']==registro['id'] for l in archivo.read_text(encoding='utf8').splitlines() if l.strip()):
            return {'ok':True,'id':registro['id'],'duplicado':True}
        with archivo.open('a',encoding='utf8') as f:f.write(json.dumps(registro,ensure_ascii=False)+'\n')
    return {'ok':True,'id':registro['id'],'archivo':archivo.name}
