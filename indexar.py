"""Prepara las dos bases locales mediante embeddings de Gemini."""
import os
from getpass import getpass

from rapiandes.ai_support import error_gemini
from rapiandes.knowledge import Conocimiento


def main():
    clave = (os.getenv('GOOGLE_API_KEY') or getpass('Clave de Gemini (oculta): ')).strip()
    if not clave:
        print('Falta la clave de Gemini.')
        return 1
    try:
        for coleccion, documentos in Conocimiento(clave).indexar().items():
            print(f'{coleccion} · {documentos} documentos vigentes')
    except Exception as error:
        print(error_gemini(error))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
