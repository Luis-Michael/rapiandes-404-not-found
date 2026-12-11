"""Dos índices Chroma con recuperación por embeddings y desambiguación geográfica."""
import hashlib
import json
import re
import time
from functools import lru_cache

import chromadb
from chromadb.config import Settings
from filelock import FileLock
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from .config import EMBED_MODEL, ROOT
from .geography import fichas, normalizar

MODELO_ORIGINAL = 'gemini-embedding-2'
NORMATIVA = 'normativa_rapiandes'
LUGARES = 'lugares_rapiandes'


def documentos_normas():
    docs = []
    for path in sorted((ROOT / 'base_conocimiento').glob('*.txt')):
        texto = path.read_text(encoding='utf-8')
        for bloque in re.split(r'(?m)(?=^\d+\. [A-ZÁÉÍÓÚ])', texto):
            encabezado = re.match(r'(\d+)\. (.+)', bloque)
            if encabezado:
                docs.append(Document(page_content=bloque.strip(), metadata={
                    'fuente': path.name, 'seccion': int(encabezado[1]), 'titulo': encabezado[2],
                }))
    return docs


def _nombre(coleccion, modelo):
    if modelo == MODELO_ORIGINAL:
        return coleccion
    sufijo = hashlib.sha256(modelo.encode()).hexdigest()[:12]
    return f'{coleccion}_{sufijo}'


def _documentos_por_indice(modelo):
    lugares = [Document(page_content=ficha['texto'],
                        metadata={k: v for k, v in ficha.items() if k != 'texto'})
               for ficha in fichas()]
    return {
        categoria: {
            hashlib.sha256((modelo + doc.page_content + json.dumps(doc.metadata, sort_keys=True))
                           .encode()).hexdigest(): doc
            for doc in docs
        }
        for categoria, docs in ((NORMATIVA, documentos_normas()), (LUGARES, lugares))
    }


def firma_fuentes(modelo=EMBED_MODEL):
    identificadores = sorted(i for docs in _documentos_por_indice(modelo).values() for i in docs)
    return hashlib.sha256(''.join(identificadores).encode()).hexdigest()


@lru_cache(maxsize=2)
def _cliente_chroma(directorio):
    return chromadb.PersistentClient(path=str(directorio), settings=Settings(anonymized_telemetry=False))


def estado_indices(modelo=EMBED_MODEL, directorio=None):
    """Comprueba coincidencia de IDs sin embeddings, credenciales ni llamadas a Gemini."""
    directorio = directorio or ROOT / '.chroma'
    esperados = _documentos_por_indice(modelo)
    colecciones = {}
    if (directorio / 'chroma.sqlite3').is_file():
        cliente = _cliente_chroma(directorio)
        disponibles = {c.name for c in cliente.list_collections()}
        for categoria in esperados:
            nombre = _nombre(categoria, modelo)
            if nombre in disponibles:
                colecciones[categoria] = set(cliente.get_collection(name=nombre, embedding_function=None)
                                             .get(include=[])['ids'])
    return _estado(esperados, colecciones)


def _estado(esperados, colecciones):
    salida = {}
    for categoria, documentos in esperados.items():
        existentes = colecciones.get(categoria, set())
        salida[categoria] = {'indexados': len(existentes), 'esperados': len(documentos),
                             'vigente': bool(documentos) and existentes == set(documentos)}
    return salida


def _codigo_cuota(error):
    detalle = str(error).upper()
    return getattr(error, 'status_code', None) == 429 or 'RESOURCE_EXHAUSTED' in detalle or '429' in detalle


class Conocimiento:
    def __init__(self, key, *, modelo=EMBED_MODEL, directorio=None):
        self.modelo = modelo
        self.directorio = directorio or ROOT / '.chroma'
        self.embedding = GoogleGenerativeAIEmbeddings(model=modelo, google_api_key=key)
        cliente = _cliente_chroma(self.directorio)
        self.normas = self._coleccion(cliente, NORMATIVA)
        self.lugares = self._coleccion(cliente, LUGARES)
        self._buscar_normas = lru_cache(maxsize=64)(self.normas.similarity_search_with_score)
        self._buscar_lugares = lru_cache(maxsize=64)(self.lugares.similarity_search_with_score)

    def _coleccion(self, cliente, categoria):
        return Chroma(collection_name=_nombre(categoria, self.modelo),
                      embedding_function=self.embedding, client=cliente,
                      collection_metadata={'hnsw:space': 'cosine'})

    def indexar(self):
        """Reanuda por documento y aísla colecciones de distintos modelos."""
        lotes = _documentos_por_indice(self.modelo)
        if not all(lotes.values()):
            raise ValueError('No se encontraron las fuentes de una colección.')
        resumen = {}
        primer_lote = True
        with FileLock(str(self.directorio / 'indexar.lock'), timeout=3):
            for categoria, store in ((NORMATIVA, self.normas), (LUGARES, self.lugares)):
                documentos = lotes[categoria]
                existentes = set(store.get(include=[])['ids'])
                nuevos = [(i, doc) for i, doc in documentos.items() if i not in existentes]
                for offset in range(0, len(nuevos), 25):
                    if not primer_lote:
                        time.sleep(20)
                    primer_lote = False
                    lote = nuevos[offset:offset + 25]
                    for intento in range(3):
                        try:
                            store.add_documents([doc for _, doc in lote], ids=[i for i, _ in lote])
                            break
                        except Exception as error:
                            if not _codigo_cuota(error) or intento == 2:
                                raise
                            time.sleep(45)
                viejos = existentes - set(documentos)
                if viejos:
                    store.delete(ids=sorted(viejos))
                resumen[categoria] = len(documentos)
        self._buscar_normas.cache_clear()
        self._buscar_lugares.cache_clear()
        return resumen

    def verificar(self):
        conjuntos = {NORMATIVA: set(self.normas.get(include=[])['ids']),
                     LUGARES: set(self.lugares.get(include=[])['ids'])}
        if not all(ficha['vigente'] for ficha in _estado(_documentos_por_indice(self.modelo),
                                                        conjuntos).values()):
            raise ValueError('Las bases están incompletas o desactualizadas. Prepáralas en Configuración.')

    def normativa(self, pregunta, k=4):
        docs = self._buscar_normas(' '.join(pregunta.split()), k)
        return [{'texto': doc.page_content, **doc.metadata, 'distancia_coseno': distancia}
                for doc, distancia in docs]

    def buscar(self, pregunta, k=4):
        consulta = ' '.join(pregunta.split())
        semanticos = self._buscar_lugares(consulta, k)
        nombre = normalizar(consulta).replace(' ', '')
        exactos = [ficha for ficha in fichas() if normalizar(ficha['nombre']).replace(' ', '') == nombre]
        if not exactos and 'mcdonald' in nombre:
            exactos = [ficha for ficha in fichas()
                       if 'mcdonald' in normalizar(ficha['nombre']).replace(' ', '')]
        candidatos = ([{k: v for k, v in ficha.items() if k != 'texto'} for ficha in exactos] if exactos
                      else [dict(doc.metadata, distancia_coseno=round(distancia, 4))
                            for doc, distancia in semanticos])
        cercanos = len(semanticos) > 1 and abs(semanticos[0][1] - semanticos[1][1]) < .05
        debil = not semanticos or semanticos[0][1] > .5
        ambiguo = len(exactos) > 1 or (not exactos and (cercanos or debil))
        return {'candidatos': candidatos, 'requiere_aclaracion': ambiguo,
                'criterio': 'Nombre normalizado y distancia coseno. Umbrales experimentales.'}
