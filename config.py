from pathlib import Path

DIRECTORIO = Path(__file__).resolve().parent
CORPUS_PATH = DIRECTORIO / "corpus"
CHROMA_DB_PATH = DIRECTORIO / "chroma_db"
COLLECTION_NAME = "speclab"
EMBEDDING_MODEL = "gemini-embedding-001"
# El primero es el predeterminado. Medido el 17-dic con el plan gratuito: los
# alias «-latest» daban 503 por saturación; estos respondían en 1-2 s.
MODELOS = ["gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-lite-latest"]
ESPERA_MAXIMA = 45  # segundos por petición
REINTENTOS = 1  # por modelo; si sigue fallando, entra el siguiente de MODELOS
TEMPERATURE = 0.2
SEARCH_K = 3
BATCH_SIZE = 16
# False: cada Markdown se indexa entero, como recomienda la plantilla: los
# documentos son cortos (unos 5 KB) y así llega completa cada tecnología.
# True: un fragmento por sección («## …»), útil con documentos largos.
FRAGMENTAR = False
