"""Crea coordenadas reproducibles de intersecciones a partir del grafo entregado.
Los tipos y tiempos faltantes son supuestos de demostración visibles, no datos de la comanda.
"""
import json
from pathlib import Path
from rapiandes.geography import grafo,normalizar,fichas,parroquia
from rapiandes.config import ROOT
g=grafo()
pairs=[('Plaza Foch','Mariscal Foch','Reina Victoria'),
 ('Av. Amazonas y Av. Colón','Avenida Río Amazonas','Avenida Cristóbal Colón'),
 ('Av. 6 de Diciembre y Av. Eloy Alfaro','Avenida 6 de Diciembre','Avenida General Eloy Alfaro'),
 ('Av. República de El Salvador y Portugal','Avenida República de El Salvador','Avenida Portugal'),
 ('Av. Shyris y Naciones Unidas','Avenida de los Shyris','Avenida Naciones Unidas'),
 ('Av. Orellana y Av. 12 de Octubre','Avenida Francisco de Orellana','Avenida 12 de Octubre')]
lugares=[]
for label,a,b in pairs:
    hits=[]
    for u in g:
        nombres=set()
        for _,_,d in list(g.in_edges(u,data=True))+list(g.out_edges(u,data=True)):
            ns=d.get('name',[]); ns=ns if isinstance(ns,list) else [ns]
            nombres.update(normalizar(n) for n in ns)
        if normalizar(a) in nombres and normalizar(b) in nombres:hits.append(u)
    aproximado=False
    if not hits:
        import math
        def nodos_calle(calle):
            return {n for u,v,d in g.edges(data=True) if normalizar(calle) in {normalizar(x) for x in (d.get('name',[]) if isinstance(d.get('name',[]),list) else [d.get('name','')])} for n in [u,v]}
        cercanos=sorted((math.hypot(g.nodes[u]['x']-g.nodes[v]['x'],g.nodes[u]['y']-g.nodes[v]['y'])*111320,u,v) for u in nodos_calle(a) for v in nodos_calle(b))
        if not cercanos or cercanos[0][0]>40:raise ValueError(f'Intersección no encontrada: {label}')
        hits=[cercanos[0][1]];aproximado=True
    # Carriles separados pueden generar varios nodos del mismo cruce.
    u=min(hits); p={'nombre':label,'lat':g.nodes[u]['y'],'lon':g.nodes[u]['x'],
        'nodo_osm':u,'nodos_candidatos':hits,'aproximado':aproximado,'fuente':'Intersección de calles en grafo_rapiandes_drive.graphml; si aproximado, acceso a glorieta a menos de 40 m de la otra calle'}
    print(label, p['lat'],p['lon'],parroquia(p),len(hits))
    lugares.append(p)
(ROOT/'datos_adicionales/direcciones_demo.json').write_text(json.dumps(lugares,ensure_ascii=False,indent=2),encoding='utf8')
def punto(p):return {k:p[k] for k in ['nombre','lat','lon']}
names=['Los Motes De La Cordero','Pizza Planet','Crepes & Waffles','El Hornero','Los Ceviches De La 10']
tipos=['caliente','caliente','helada','caliente','fria']
pedidos=[]
for i,(name,tipo) in enumerate(zip(names,tipos)):
    f=next(f for f in fichas() if f['nombre']==name)
    pedidos.append({'codigo':f'RA-{2041+i}','recogida':punto(f),'entrega':punto(lugares[i+1]),
        'tipo':tipo,'listo_min':7 if i==0 else 0})
solicitud={'origen':punto(lugares[0]),'pedidos':pedidos,'vehiculo':'moto','hora_inicio':'12:45',
           'fecha':'2026-12-15','compartimentos_separados':True}
(ROOT/'datos_adicionales/escenario_demo.json').write_text(json.dumps(solicitud,ensure_ascii=False,indent=2),encoding='utf8')
