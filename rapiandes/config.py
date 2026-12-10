from pathlib import Path
import os
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.1-flash-lite')
EMBED_MODEL = os.getenv('GEMINI_EMBEDDING_MODEL', 'gemini-embedding-2')
OUTPUT = ROOT / 'salidas'
OUTPUT.mkdir(exist_ok=True)
