from pathlib import Path

DIRECTORIO = Path(__file__).resolve().parent
CORPUS_PATH = DIRECTORIO / "corpus"
CHROMA_DB_PATH = DIRECTORIO / "chroma_db"
COLLECTION_NAME = "speclab"
EMBEDDING_MODEL = "gemini-embedding-001"
# El primero es el predeterminado: es el que responde antes.
MODELOS = ["gemini-flash-lite-latest", "gemini-flash-latest", "gemini-pro-latest"]
ESPERA_MAXIMA = 60  # segundos por petición
REINTENTOS = 2
TEMPERATURE = 0.2
SEARCH_K = 3
BATCH_SIZE = 16
