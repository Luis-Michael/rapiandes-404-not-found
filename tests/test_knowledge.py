from types import SimpleNamespace

from rapiandes import knowledge


class EmbeddingsPrueba:
    def __init__(self, **kwargs):
        self.documentos = 0
        self.consultas = 0

    def embed_documents(self, textos):
        self.documentos += len(textos)
        return [[1.0, .5 + idx / 100, 0.0] for idx, _ in enumerate(textos)]

    def embed_query(self, texto):
        self.consultas += 1
        return [1.0, .5, 0.0]


def test_chroma_separado_reutiliza_ids_y_detecta_cambios(tmp_path, monkeypatch):
    monkeypatch.setattr(knowledge, 'GoogleGenerativeAIEmbeddings', EmbeddingsPrueba)
    monkeypatch.setattr(knowledge, 'time', SimpleNamespace(sleep=lambda _: None))
    sin_indice = knowledge.estado_indices(directorio=tmp_path)
    assert sin_indice[knowledge.NORMATIVA]['esperados'] == 19
    assert sin_indice[knowledge.LUGARES]['esperados'] == 120
    assert not any(d['vigente'] for d in sin_indice.values())

    base = knowledge.Conocimiento('solo-pruebas', directorio=tmp_path)
    assert base.indexar() == {knowledge.NORMATIVA: 19, knowledge.LUGARES: 120}
    base.verificar()
    assert base.embedding.documentos == 139
    base.indexar()
    assert base.embedding.documentos == 139
    assert all(d['vigente'] for d in knowledge.estado_indices(directorio=tmp_path).values())
    assert not any(d['vigente'] for d in knowledge.estado_indices('otro-modelo', tmp_path).values())

    nombres = base.buscar('Mc Donald’s')
    assert nombres['requiere_aclaracion'] and len(nombres['candidatos']) == 3
    assert all({'lat', 'lon', 'direccion'} <= p.keys() for p in nombres['candidatos'])
    assert base.embedding.consultas == 1
    assert base.buscar('Mc Donald’s') == nombres and base.embedding.consultas == 1

    original = knowledge.documentos_normas

    def fuente_editada():
        docs = original()
        docs[0].page_content += '\nUna edición de prueba.'
        return docs

    monkeypatch.setattr(knowledge, 'documentos_normas', fuente_editada)
    estado = knowledge.estado_indices(directorio=tmp_path)
    assert estado[knowledge.NORMATIVA]['indexados'] == estado[knowledge.NORMATIVA]['esperados'] == 19
    assert not estado[knowledge.NORMATIVA]['vigente'] and estado[knowledge.LUGARES]['vigente']
    base.indexar()
    assert base.embedding.documentos == 140
    base.verificar()
