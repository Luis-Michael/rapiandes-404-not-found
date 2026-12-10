import os
from rapiandes.config import ROOT
from rapiandes.knowledge import Conocimiento
if __name__=='__main__':
    import getpass
    key=os.getenv('GOOGLE_API_KEY') or getpass.getpass('Clave de Gemini (oculta): ')
    print(Conocimiento(key).indexar())
