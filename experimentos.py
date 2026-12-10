import json,os,time,hashlib
from pathlib import Path
from rapiandes.config import ROOT,MODEL
from rapiandes.service import calcular
from rapiandes.geography import fichas
from rapiandes.knowledge import Conocimiento,documentos_normas
OUT=ROOT/'evidencias';OUT.mkdir(exist_ok=True)

def guardar(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')

def main():
    datos=json.loads((ROOT/'datos_adicionales/escenario_demo.json').read_text(encoding='utf8'))
    resultados=[]
    for _ in range(5):
        r=calcular(datos)
        resultados.append({k:r[k] for k in ['exacto','heuristica']})
    guardar('comparacion_rutas.json',resultados)
    print('Comparación real de algoritmos guardada.',flush=True)
    from rapiandes.knowledge import documentos_normas
    inventario={'restaurantes':len(fichas()),'secciones_normativa':len(documentos_normas()),'hashes_originales':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for carpeta in ['base_conocimiento','datos_mapa','imagenes'] for p in (ROOT/carpeta).iterdir() if p.is_file()}}
    guardar('inventario.json',inventario)
    if not os.getenv('GOOGLE_API_KEY'):
        print('Sin clave: experimentos RAG/tokens pendientes.');return
    k=Conocimiento(os.environ['GOOGLE_API_KEY']);k.verificar()
    casos=[('¿Qué hago si el cliente no responde?',9),('¿Qué necesito para registrar una ruta?',11),
           ('¿Cuál es la capacidad de pedidos en moto?',3),('¿Cómo se paga al repartidor?',8)]
    out=[]
    for pregunta,esperada in casos:
        for top in [2,4]:
            docs=k.normativa(pregunta,top)
            out.append({'pregunta':pregunta,'top_k':top,'seccion_esperada':esperada,
                        'acierto':any(d['seccion']==esperada and d['fuente'].startswith('01_') for d in docs),
                        'caracteres_contexto':sum(len(d['texto']) for d in docs),'documentos':docs})
            time.sleep(1)
    guardar('comparacion_top_k.json',out)
    lugares=[]
    for q in ['Mc Donalds','Piza Planett','la marisquería de la Amazonas','Los Motes De La Cordero']:
        # Guardar semántica sin mitigación y resultado con normalización/ambigüedad.
        raw=k.lugares.similarity_search_with_score(q,k=4)
        lugares.append({'consulta':q,'solo_semantica':[{'nombre':d.metadata['nombre'],'id':d.metadata['id'],'distancia':s} for d,s in raw],
                         'resultado_mitigado':k.buscar(q)})
        time.sleep(1)
    guardar('busqueda_semantica.json',lugares)
    from google import genai
    client=genai.Client(api_key=os.environ['GOOGLE_API_KEY'])
    muestras={'todas_las_fichas':(ROOT/'datos_mapa/fichas_restaurantes_centro_norte.txt').read_text(encoding='utf8'),
        'grafo_graphml':(ROOT/'datos_mapa/grafo_rapiandes_drive.graphml').read_text(encoding='utf8'),
        'contexto_normativa_top4':'\n'.join(d['texto'] for d in k.normativa('¿Qué hago si el cliente no responde?',4))}
    counts={}
    for name,txt in muestras.items():
        try:counts[name]={'tokens':client.models.count_tokens(model=MODEL,contents=txt).total_tokens,'caracteres':len(txt),'metodo':'Gemini count_tokens'}
        except Exception as e:counts[name]={'error':type(e).__name__,'caracteres':len(txt),'tokens':None}
        print('Medido',name,flush=True)
    guardar('tokens.json',counts)
    print('Experimentos finalizados.',flush=True)

if __name__=='__main__':main()
