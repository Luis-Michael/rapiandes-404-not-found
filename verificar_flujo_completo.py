import os,json,uuid,time
from rapiandes.agents import Asistente
from rapiandes.config import ROOT
key=os.environ['GOOGLE_API_KEY']; a=Asistente(key);resultados=[]
def run(nombre,pregunta,thread):
    print(nombre,flush=True)
    respuesta,pasos=a.conversar(pregunta,thread)
    resultados.append({'caso':nombre,'pregunta':pregunta,'respuesta':respuesta,'tools':pasos})
    (ROOT/'evidencias/flujo_completo.json').write_text(json.dumps({'casos':resultados,'consumo':a.medidas.resumen()},ensure_ascii=False,indent=2).replace(key,'[OCULTA]'),encoding='utf8')
    return respuesta,pasos
try:
    r,_=run('sin_evidencia_corregido','¿Cuánto cobra el restaurante por el envío?',uuid.uuid4().hex)
    assert 'no tengo' in r.lower()
    r,_=run('cobertura_corregida','¿Puedo entregar en Cumbayá según la política?',uuid.uuid4().hex)
    assert '2' in r and any(t in r.lower() for t in ['no','fuera'])
    comanda=a.leer_imagen((ROOT/'imagenes/comanda_RA-2041.png').read_bytes(),'image/png')
    tid=uuid.uuid4().hex
    pregunta='''Planifica con las herramientas el escenario confirmado. Lee los datos de la comanda que acabo de subir usando consultar_comanda.
Estoy en Plaza Foch, moto, fecha 2026-12-15, hora_inicio 12:45, compartimentos separados confirmados.
RA-2041 está lista a las 12:52, así que listo_min=7. La dirección y el restaurante están en la imagen.
Además RA-2042 Pizza Planet, caliente, listo_min=0, entrega Av. 6 de Diciembre y Av. Eloy Alfaro;
RA-2043 Crepes & Waffles, helada, listo_min=0, entrega Av. República de El Salvador y Portugal;
RA-2044 El Hornero, caliente, listo_min=0, entrega Av. Shyris y Naciones Unidas;
RA-2045 Los Ceviches De La 10, fria, listo_min=0, entrega Av. Orellana y Av. 12 de Octubre.
Son datos ficticios de demostración confirmados. Resuelve cada restaurante y dirección con herramientas y calcula la ruta; aún no la registres.'''
    r,pasos=run('imagen_a_mapa',pregunta,tid)
    assert a.ultima and a.ultima['exacto']['factible']
    assert {'consultar_comanda','buscar_restaurante','geocodificar_direccion','calcular_ruta'} <= {p['herramienta'] for p in pasos}
    r,pasos=run('registro_por_chat','Solicito registrar esta ruta como Repartidor Demo, con moto. Confirmo el registro.',tid)
    assert any(p['herramienta']=='registrar_ruta' and json.loads(p['resultado']).get('ok') for p in pasos)
    print('Flujo real de imagen a mapa y registro aprobado.',flush=True)
except Exception as e:
    print(type(e).__name__,str(e).replace(key,'[OCULTA]')[-1500:],flush=True)
    raise SystemExit(1)
