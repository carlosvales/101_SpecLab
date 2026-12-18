"""Prepara la base documental: carga cada Markdown con Unstructured y lo indexa en
ChromaDB con su procedencia, entero o dividido por secciones (FRAGMENTAR en config.py)."""
import os
import time
from getpass import getpass
from pathlib import Path

import chromadb
from langchain_community.document_loaders import UnstructuredMarkdownLoader
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from config import (BATCH_SIZE, CHROMA_DB_PATH, COLLECTION_NAME, CORPUS_PATH,
                    DIRECTORIO, FRAGMENTAR)
from rag import crear_embeddings

ESPERAS_429 = (20, 40, 60)  # segundos entre reintentos si el plan gratuito limita


def fragmentar(elementos: list[Document], ruta: Path, por_secciones: bool = FRAGMENTAR) -> list[Document]:
    """Agrupa los elementos de Unstructured de un Markdown en fragmentos.

    Cada título de nivel 1 (las secciones «## …») abre un fragmento nuevo; lo
    anterior a la primera sección forma el fragmento «Presentación». Cada
    fragmento guarda de qué archivo, documento y sección procede.
    """
    try:
        relativa = ruta.resolve().relative_to(DIRECTORIO).as_posix()
    except ValueError:
        relativa = ruta.as_posix()
    documento = next((e.page_content for e in elementos
                      if e.metadata.get("category") == "Title" and e.metadata.get("category_depth") == 0),
                     ruta.stem)

    secciones = [["Presentación" if por_secciones else "Documento completo", []]]
    for elemento in elementos:
        categoria, nivel = elemento.metadata.get("category"), elemento.metadata.get("category_depth")
        if categoria == "Title" and nivel == 0:
            continue
        if por_secciones and categoria == "Title" and nivel == 1:
            secciones.append([elemento.page_content, []])
        else:
            secciones[-1][1].append(elemento.page_content)

    fragmentos = []
    for titulo, textos in secciones:
        if not textos:
            continue
        numero = len(fragmentos)
        fragmentos.append(Document(
            id=f"{relativa}#{numero}",
            page_content=f"{documento} · {titulo}\n\n" + "\n".join(textos),
            metadata={"source": relativa, "documento": documento, "seccion": titulo,
                      "categoria": ruta.parent.name, "fragmento": numero},
        ))
    return fragmentos


def cargar_fragmentos(archivos: list[Path], por_secciones: bool = FRAGMENTAR) -> list[Document]:
    """Carga cada Markdown elemento a elemento y devuelve todos sus fragmentos."""
    fragmentos = []
    for ruta in archivos:
        elementos = UnstructuredMarkdownLoader(str(ruta), mode="elements").load()
        fragmentos.extend(fragmentar(elementos, ruta, por_secciones))
    return fragmentos


def calcular_vectores(textos: list[str], embeddings: Embeddings, lote: int = BATCH_SIZE) -> list[list[float]]:
    """Calcula los embeddings en lotes; si el proveedor limita (429), espera y reintenta."""
    vectores = []
    for inicio in range(0, len(textos), lote):
        parte = textos[inicio:inicio + lote]
        for espera in (*ESPERAS_429, None):
            try:
                vectores.extend(embeddings.embed_documents(parte))
                break
            except Exception as error:
                if espera is None or "429" not in str(error):
                    raise
                print(f"  Límite del proveedor; espero {espera} s y reintento…")
                time.sleep(espera)
        print(f"  {min(inicio + lote, len(textos))}/{len(textos)} fragmentos")
    return vectores


def guardar(fragmentos: list[Document], vectores: list[list[float]], ruta_base: Path = CHROMA_DB_PATH,
            coleccion: str = COLLECTION_NAME) -> chromadb.Collection:
    """Sustituye la colección por una nueva con los fragmentos y sus vectores."""
    cliente = chromadb.PersistentClient(path=str(ruta_base))
    if coleccion in [c.name for c in cliente.list_collections()]:
        cliente.delete_collection(coleccion)
    destino = cliente.create_collection(coleccion, metadata={"hnsw:space": "cosine"})
    for inicio in range(0, len(fragmentos), 500):
        parte = fragmentos[inicio:inicio + 500]
        destino.add(ids=[f.id for f in parte], documents=[f.page_content for f in parte],
                    metadatas=[f.metadata for f in parte], embeddings=vectores[inicio:inicio + 500])
    return destino


def resumir(destino: chromadb.Collection) -> None:
    """Muestra cuántos fragmentos hay por documento y un ejemplo con su procedencia."""
    datos = destino.get(include=["metadatas", "documents"])
    por_fuente = {}
    for meta in datos["metadatas"]:
        por_fuente[meta["source"]] = por_fuente.get(meta["source"], 0) + 1
    print(f"\nColección «{destino.name}»: {destino.count()} fragmentos de {len(por_fuente)} documentos.")
    for fuente, total in sorted(por_fuente.items()):
        print(f"  {total:>2}  {fuente}")
    if datos["ids"]:
        print(f"\nEjemplo · {datos['ids'][0]}\n{datos['documents'][0][:300]}…")


def indexar() -> None:
    """Carga los Markdown, los fragmenta, los indexa y muestra lo almacenado."""
    # 1. Obtenemos la clave del proveedor.
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        api_key = getpass("Introduce tu API key de Google (entrada oculta): ").strip()
    if not api_key:
        raise ValueError("La API key no puede estar vacía. No se ha modificado la base.")

    # 2. Cargamos los Markdown con Unstructured; enteros o por secciones, según FRAGMENTAR.
    archivos = sorted(archivo for archivo in CORPUS_PATH.rglob("*")
                      if archivo.is_file() and archivo.suffix.lower() == ".md")
    if not archivos:
        raise ValueError(f"No hay documentos Markdown en {CORPUS_PATH}")
    fragmentos = cargar_fragmentos(archivos)
    print(f"{len(archivos)} documentos → {len(fragmentos)} fragmentos")

    # 3. Calculamos los embeddings antes de tocar la base: si falla, la anterior sigue intacta.
    vectores = calcular_vectores([f.page_content for f in fragmentos], crear_embeddings(api_key))

    # 4. Sustituimos la colección y mostramos lo guardado.
    resumir(guardar(fragmentos, vectores))


if __name__ == "__main__":
    indexar()
