import re,json,hashlib,time
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from .config import ROOT,EMBED_MODEL
from .geography import fichas,normalizar

def documentos_normas():
    docs=[]
    for path in sorted((ROOT/'base_conocimiento').glob('*.txt')):
        for bloque in re.split(r'(?m)(?=^\d+\. [A-ZÁÉÍÓÚ])',path.read_text(encoding='utf8')):
            m=re.match(r'(\d+)\. (.+)',bloque)
            if m:docs.append(Document(page_content=bloque.strip(),metadata={'fuente':path.name,'seccion':int(m[1]),'titulo':m[2]}))
    return docs

class Conocimiento:
    def __init__(self,key):
        self.embedding=GoogleGenerativeAIEmbeddings(model=EMBED_MODEL,google_api_key=key)
        self.normas=Chroma(collection_name='normativa_rapiandes',embedding_function=self.embedding,
            persist_directory=str(ROOT/'.chroma'),collection_metadata={'hnsw:space':'cosine'})
        self.lugares=Chroma(collection_name='lugares_rapiandes',embedding_function=self.embedding,
            persist_directory=str(ROOT/'.chroma'),collection_metadata={'hnsw:space':'cosine'})
    def indexar(self):
        lotes=[(self.normas,documentos_normas()),(self.lugares,[Document(page_content=f['texto'],metadata={k:v for k,v in f.items() if k!='texto'}) for f in fichas()])]
        resumen={}
        for store,docs in lotes:
            ids=[hashlib.sha256((EMBED_MODEL+d.page_content+json.dumps(d.metadata,sort_keys=True)).encode()).hexdigest() for d in docs]
            existentes=set(store.get()['ids']); nuevos=[(i,d) for i,d in zip(ids,docs) if i not in existentes]
            for offset in range(0,len(nuevos),25):
                lote=nuevos[offset:offset+25]
                for intento in range(3):
                    try:
                        store.add_documents([d for _,d in lote],ids=[i for i,_ in lote]);break
                    except Exception as error:
                        if '429' not in str(error) or intento==2:raise
                        time.sleep(45)
                print(f'{store._collection.name}: lote de {len(lote)} documentos indexado.',flush=True)
                time.sleep(20) # La cuota cuenta textos embebidos, no solo llamadas HTTP.
            # Elimina versiones viejas después de indexar correctamente las nuevas.
            viejos=existentes-set(ids)
            if viejos:store.delete(ids=list(viejos))
            resumen[store._collection.name]=len(ids)
        return resumen
    def verificar(self):
        if self.normas._collection.count()!=19 or self.lugares._collection.count()!=120:
            raise ValueError('Índices incompletos. Ejecuta python indexar.py con tu clave configurada.')
    def normativa(self,pregunta,k=4):
        return [{'texto':d.page_content,**d.metadata,'distancia_coseno':s} for d,s in self.normas.similarity_search_with_score(pregunta,k=k)]
    def buscar(self,pregunta,k=4):
        # Siempre realiza búsqueda semántica; nombres exactos añaden precisión y preservan sucursales.
        sem=self.lugares.similarity_search_with_score(pregunta,k=k)
        q=normalizar(pregunta).replace(' ','')
        exactos=[f for f in fichas() if normalizar(f['nombre']).replace(' ','')==q]
        if not exactos and 'mcdonald' in q:
            exactos=[f for f in fichas() if 'mcdonald' in normalizar(f['nombre']).replace(' ','')]
        candidatos=[{k:v for k,v in f.items() if k!='texto'} for f in exactos] if exactos else [dict(d.metadata,distancia_coseno=s) for d,s in sem]
        ambiguo=len(exactos)>1 or (not exactos and len(sem)>1 and abs(sem[0][1]-sem[1][1])<.05)
        baja=not exactos and sem and sem[0][1]>.5
        return {'candidatos':candidatos,'requiere_aclaracion':bool(ambiguo or baja),'criterio':'Nombre exacto + coseno; margen < 0.05 requiere aclaración. Umbral experimental, no probabilidad.'}
