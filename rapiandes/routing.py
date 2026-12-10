"""Dijkstra dirigido + enumeración exacta con poda y heurística factible.
Las reglas numéricas corresponden a Políticas §§3–8. No se consulta un LLM.
"""
from time import perf_counter
import math
LIMITES={'caliente':30,'fria':45,'helada':20}

def viaje_min(km, minuto, vehiculo, hora_base):
    if vehiculo=='bicicleta': return km/14*60
    # Integra la velocidad al cruzar las 17:00 o 19:30, incluso entre paradas.
    restante=km; t=hora_base+minuto
    while restante>1e-10:
        dia=int(t//1440)*1440; local=t-dia
        pico=1020<=local<1170
        fin=dia+(1170 if pico else (1020 if local<1020 else 1440))
        velocidad=15 if pico else 22
        capacidad=(fin-t)*velocidad/60
        if restante<=capacidad+1e-10:
            t+=restante/velocidad*60; break
        restante-=capacidad; t=fin
    return t-hora_base-minuto

def optimizar(pedidos, matriz_km, vehiculo='moto', hora_inicio='12:45', exacto=True):
    """Índices: origen 0; recogida 2*i+1; entrega 2*i+2. Termina en última entrega."""
    inicio=perf_counter(); n=len(pedidos); objetivo=(1<<n)-1
    capacidad=3 if vehiculo=='moto' else 2
    hh,mm=map(int,hora_inicio.split(':')); base=hh*60+mm
    mejor=None; explorados=0; podados=0
    def opciones(actual,recogidos,entregados,t,km,km_carga,relojes,pasos):
        carga=recogidos.bit_count()-entregados.bit_count()
        for i,p in enumerate(pedidos):
            bit=1<<i
            if entregados&bit:continue
            entrega=bool(recogidos&bit)
            if not entrega and carga>=capacidad:continue
            destino=2*i+(2 if entrega else 1); d=matriz_km[actual][destino]
            if not math.isfinite(d):continue
            llegada=t+viaje_min(d,t,vehiculo,base)
            espera=0 if entrega else max(0,p['listo_min']-llegada)
            fin=llegada+espera+3
            r=recogidos|bit; e=entregados|bit if entrega else entregados
            nuevos=list(relojes)
            if not entrega:nuevos[i]=fin
            edad=fin-nuevos[i] if entrega else None
            # Servicio de entrega incluido, reloj empieza al finalizar recogida.
            if entrega and edad>LIMITES[p['tipo']]+1e-9:continue
            if any(r&(1<<j) and not e&(1<<j) and fin-nuevos[j]>LIMITES[q['tipo']]+1e-9 for j,q in enumerate(pedidos)):continue
            paso={'parada':('E' if entrega else 'R')+str(i+1),'codigo':p['codigo'],
                  'indice':destino,'llegada_min':llegada,'espera_min':espera,'fin_min':fin,
                  'km_tramo':d,'carga_despues':r.bit_count()-e.bit_count(),'edad_entrega_min':edad}
            yield (destino,r,e,fin,km+d,km_carga+(d if carga else 0),nuevos,pasos+[paso])
    def dfs(actual,r,e,t,km,km_carga,relojes,pasos):
        nonlocal explorados,podados,mejor
        explorados+=1
        if mejor is not None and km>mejor['km']+1e-9:podados+=1;return
        if e==objetivo:
            bonos=sum(s['edad_entrega_min'] is not None and s['edad_entrega_min']<LIMITES[pedidos[(s['indice']-1)//2]['tipo']]/2-1e-9 for s in pasos)
            candidato={'km':km,'minutos':t,'km_con_carga':km_carga,'bonos':bonos,
                       'pago_usd':round(n*1.5+km_carga*.35+bonos,2),'pasos':pasos}
            if mejor is None or (km,t)<(mejor['km'],mejor['minutos']):mejor=candidato
            return
        siguientes=sorted(opciones(actual,r,e,t,km,km_carga,relojes,pasos),key=lambda x:(x[4],x[3]))
        if not exacto:
            # Heurística por pares: recoge el restaurante más cercano y entrega
            # ese pedido antes de recoger otro. Nunca se presenta como óptima.
            if r!=e:siguientes=[x for x in siguientes if x[2]!=e]
            siguientes=siguientes[:1]
        for estado in siguientes:dfs(*estado)
    dfs(0,0,0,0.,0.,0.,[None]*n,[])
    return {'algoritmo':'exacto_con_poda' if exacto else 'vecino_mas_cercano_por_pares',
            'factible':mejor is not None,'resultado':mejor,'estados':explorados,
            'podados':podados,'calculo_ms':(perf_counter()-inicio)*1000}
