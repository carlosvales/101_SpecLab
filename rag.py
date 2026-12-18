"""Recuperación de documentación técnica desde ChromaDB."""
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from config import CHROMA_DB_PATH, COLLECTION_NAME, EMBEDDING_MODEL, SEARCH_K


class BaseNoPreparada(RuntimeError):
    """La colección no existe o está vacía: falta ejecutar el indexador."""


def crear_embeddings(api_key: str) -> GoogleGenerativeAIEmbeddings:
    """Modelo de embeddings común al indexador y a la búsqueda."""
    return GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL, google_api_key=api_key)


def abrir_base(embeddings, ruta_base=CHROMA_DB_PATH, coleccion=COLLECTION_NAME) -> Chroma:
    """Abre la colección indexada; avisa si todavía no se ha preparado."""
    base = Chroma(collection_name=coleccion, embedding_function=embeddings,
                  persist_directory=str(ruta_base), collection_metadata={"hnsw:space": "cosine"})
    if base._collection.count() == 0:
        raise BaseNoPreparada("La base documental está vacía. Ejecuta antes: python indexador.py")
    return base


def recuperar_documentos(consulta: str, api_key: str, k: int = SEARCH_K, base: Chroma | None = None) -> list[Document]:
    """Devuelve los k fragmentos más parecidos a la consulta, con su distancia en los metadatos."""
    if not consulta.strip():
        return []
    base = base or abrir_base(crear_embeddings(api_key))
    resultados = base.similarity_search_with_score(consulta, k=k)
    return [Document(id=doc.id, page_content=doc.page_content,
                     metadata={**doc.metadata, "distancia": round(float(distancia), 4)})
            for doc, distancia in resultados]


def recuperar_varias(consultas: list[str], api_key: str, k: int = SEARCH_K, base: Chroma | None = None) -> list[Document]:
    """Una búsqueda por consulta (p. ej., una por tecnología), sin fragmentos repetidos."""
    base = base or abrir_base(crear_embeddings(api_key))
    vistos, documentos = set(), []
    for consulta in consultas:
        for doc in recuperar_documentos(consulta, api_key, k, base):
            clave = doc.id or (doc.metadata.get("source"), doc.metadata.get("fragmento"))
            if clave not in vistos:
                vistos.add(clave)
                documentos.append(doc)
    return documentos


def formatear_contexto(documentos: list[Document]) -> str:
    """Contexto para el prompt: cada fragmento numerado y con su procedencia."""
    if not documentos:
        return "No se ha recuperado documentación técnica."
    bloques = []
    for numero, doc in enumerate(documentos, 1):
        m = doc.metadata
        bloques.append(f"[{numero}] {m.get('documento', '')} · {m.get('seccion', '')} "
                       f"(fuente: {m.get('source', 'desconocida')})\n{doc.page_content}")
    return "\n\n".join(bloques)
