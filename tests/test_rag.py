"""Indexador y recuperación sin llamar al proveedor: embeddings por palabras clave."""
from pathlib import Path

import pytest
from langchain_core.embeddings import Embeddings

import indexador
import rag

MARKDOWN = """# Flask

| Campo | Información |
|---|---|
| Categoría | Backend |

## 1. Definición y características

Flask es un microframework web de Python.

## 2. Capacidades y papel en una solución

- Rutas y plantillas.
- Extensiones para bases de datos.
"""

VOCABULARIO = ["flask", "python", "postgresql", "sql", "react", "componentes", "rutas"]


class PorPalabras(Embeddings):
    """Un eje por palabra del vocabulario: basta para comprobar qué se recupera."""

    def _vector(self, texto):
        texto = texto.lower()
        return [float(texto.count(p)) + 0.01 for p in VOCABULARIO]

    def embed_documents(self, textos):
        return [self._vector(t) for t in textos]

    def embed_query(self, texto):
        return self._vector(texto)


@pytest.fixture
def markdown(tmp_path):
    ruta = tmp_path / "02_backend" / "flask.md"
    ruta.parent.mkdir()
    ruta.write_text(MARKDOWN, encoding="utf-8")
    return ruta


def test_fragmenta_por_seccion_y_guarda_procedencia(markdown):
    fragmentos = indexador.cargar_fragmentos([markdown], por_secciones=True)

    assert [f.metadata["seccion"] for f in fragmentos] == [
        "Presentación", "1. Definición y características", "2. Capacidades y papel en una solución"]
    primero, segundo = fragmentos[0], fragmentos[1]
    assert primero.metadata["documento"] == "Flask"
    assert primero.metadata["categoria"] == "02_backend"
    assert segundo.metadata["source"].endswith("02_backend/flask.md")
    assert segundo.id.endswith("flask.md#1")
    assert segundo.page_content.startswith("Flask · 1. Definición y características")
    assert "microframework" in segundo.page_content


def test_por_defecto_cada_documento_es_un_fragmento(markdown):
    fragmentos = indexador.cargar_fragmentos([markdown])

    assert len(fragmentos) == 1
    unico = fragmentos[0]
    assert unico.metadata["seccion"] == "Documento completo"
    assert unico.metadata["source"].endswith("02_backend/flask.md")
    assert "1. Definición y características" in unico.page_content
    assert "microframework" in unico.page_content and "Extensiones" in unico.page_content


def _base(tmp_path, textos):
    from langchain_core.documents import Document
    fragmentos = [Document(id=f"doc{i}#0", page_content=t,
                           metadata={"source": f"corpus/doc{i}.md", "documento": f"Doc {i}",
                                     "seccion": "1. Definición", "categoria": "x", "fragmento": 0})
                  for i, t in enumerate(textos)]
    emb = PorPalabras()
    indexador.guardar(fragmentos, indexador.calcular_vectores([f.page_content for f in fragmentos], emb),
                      ruta_base=tmp_path / "db", coleccion="prueba")
    return rag.abrir_base(emb, ruta_base=tmp_path / "db", coleccion="prueba")


def test_recupera_lo_pertinente_con_su_fuente(tmp_path):
    base = _base(tmp_path, ["Flask y Python para rutas", "PostgreSQL y SQL", "React y componentes"])

    docs = rag.recuperar_documentos("¿Qué base SQL uso? PostgreSQL", "sin-clave", k=1, base=base)

    assert docs[0].metadata["source"] == "corpus/doc1.md"
    assert "distancia" in docs[0].metadata
    contexto = rag.formatear_contexto(docs)
    assert contexto.startswith("[1] Doc 1 · 1. Definición (fuente: corpus/doc1.md)")


def test_varias_consultas_sin_repetidos(tmp_path):
    base = _base(tmp_path, ["Flask y Python para rutas", "PostgreSQL y SQL", "React y componentes"])

    docs = rag.recuperar_varias(["Flask Python", "Python rutas", "React componentes"], "sin-clave", k=1, base=base)

    assert [d.metadata["source"] for d in docs] == ["corpus/doc0.md", "corpus/doc2.md"]


def test_reindexar_sustituye_la_coleccion(tmp_path):
    _base(tmp_path, ["uno", "dos", "tres"])
    base = _base(tmp_path, ["solo uno"])

    assert base._collection.count() == 1


def test_base_vacia_avisa_de_ejecutar_el_indexador(tmp_path):
    with pytest.raises(rag.BaseNoPreparada, match="indexador"):
        rag.abrir_base(PorPalabras(), ruta_base=tmp_path / "vacia", coleccion="nada")


def test_consulta_vacia_no_busca():
    assert rag.recuperar_documentos("   ", "sin-clave") == []


def test_limite_del_proveedor_reintenta(monkeypatch):
    llamadas = []

    class Limitado(PorPalabras):
        def embed_documents(self, textos):
            llamadas.append(1)
            if len(llamadas) == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return super().embed_documents(textos)

    monkeypatch.setattr(indexador.time, "sleep", lambda s: None)
    vectores = indexador.calcular_vectores(["flask", "react"], Limitado(), lote=16)

    assert len(vectores) == 2 and len(llamadas) == 2
