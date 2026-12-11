"""Reproduce los experimentos locales; la opción --gemini habilita consultas reales."""
import argparse
import hashlib
import json
import os

from rapiandes.config import MODEL, OUTPUT, ROOT
from rapiandes.geography import fichas
from rapiandes.service import calcular


def guardar(carpeta, nombre, datos):
    (carpeta / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')


def experimentos_gemini(carpeta, key, resultado):
    from google import genai
    from rapiandes.agents import json_compacto, resumir_ruta
    from rapiandes.knowledge import Conocimiento

    base = Conocimiento(key)
    base.verificar()
    casos = [
        ('¿Qué hago si el cliente no responde?', 9), ('¿Qué necesito para registrar una ruta?', 11),
        ('¿Cuál es la capacidad en moto?', 3), ('¿Cómo se paga al repartidor?', 8),
    ]
    recuperacion = []
    for pregunta, seccion in casos:
        documentos = base.normativa(pregunta, 4)
        for k in (2, 4):
            contexto = documentos[:k]
            recuperacion.append({'pregunta': pregunta, 'top_k': k, 'seccion_esperada': seccion,
                                 'acierto': any(d['seccion'] == seccion and d['fuente'].startswith('01_')
                                               for d in contexto),
                                 'caracteres_contexto': sum(len(d['texto']) for d in contexto)})
    guardar(carpeta, 'comparacion_top_k.json', recuperacion)
    lugares = [
        {'consulta': pregunta, **base.buscar(pregunta)}
        for pregunta in ('Mc Donalds', 'Piza Planett', 'la marisquería de la Amazonas', 'Los Motes De La Cordero')
    ]
    guardar(carpeta, 'busqueda_semantica.json', lugares)

    muestras = {
        'normativa_top4': '\n'.join(d['texto'] for d in base.normativa(casos[0][0], 4)),
        'resumen_de_ruta': json_compacto(resumir_ruta(resultado)),
    }
    with genai.Client(api_key=key) as cliente:
        conteos = {nombre: {'tokens': cliente.models.count_tokens(model=MODEL, contents=contenido).total_tokens,
                            'caracteres': len(contenido), 'metodo': 'Gemini count_tokens'}
                   for nombre, contenido in muestras.items()}
    guardar(carpeta, 'tokens.json', conteos)


def main():
    from rapiandes.ai_support import error_gemini
    from rapiandes.knowledge import documentos_normas

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gemini', action='store_true', help='Autoriza embeddings y conteo de tokens de Gemini.')
    opciones = parser.parse_args()
    carpeta = OUTPUT / 'experimentos'
    carpeta.mkdir(exist_ok=True)
    datos = json.loads((ROOT / 'datos_adicionales/escenario_demo.json').read_text(encoding='utf-8'))
    resultados = [calcular(datos) for _ in range(5)]
    guardar(carpeta, 'comparacion_rutas.json', [{k: r[k] for k in ('exacto', 'heuristica')} for r in resultados])
    fuentes = [path for nombre in ('base_conocimiento', 'datos_mapa', 'imagenes')
               for path in (ROOT / nombre).iterdir() if path.is_file()]
    guardar(carpeta, 'inventario.json', {'restaurantes': len(fichas()), 'secciones_normativa': len(documentos_normas()),
                                        'hashes_originales': {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                                                              for f in fuentes}})
    if opciones.gemini:
        key = os.getenv('GOOGLE_API_KEY', '').strip()
        if not key:
            parser.error('Configura GOOGLE_API_KEY para habilitar los experimentos de Gemini.')
        try:
            experimentos_gemini(carpeta, key, resultados[0])
        except Exception as error:
            print(error_gemini(error))
            raise SystemExit(1) from None
    print('Resultados guardados localmente en', carpeta)


if __name__ == '__main__':
    main()
