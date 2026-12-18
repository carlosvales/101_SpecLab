# 101_SpecLab

Asistente conversacional que convierte una idea en un documento de requisitos (PRD) y un documento técnico.

## Estado

- [x] Conversación con historial
- [x] Cambio de fase: producto y técnica
- [x] Generación y corrección del PRD, con validación y descarga en Markdown
- [x] Índice del corpus en ChromaDB, con la procedencia de cada fragmento, y recuperación
- [ ] Documento técnico con fuentes
- [ ] Exportación a Markdown y CSV
- [ ] Publicación en Streamlit

## Ejecutar

```bash
python -m venv .venv
.venv/Scripts/activate      # en Linux o macOS: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

La clave de la API de Google se escribe en la barra lateral. Solo vive en la sesión y no se guarda.

## Base documental

Antes de usar el documento técnico hay que indexar el corpus una vez, y otra vez cada vez que cambie:

```bash
python indexador.py   # pide la clave si no está en GOOGLE_API_KEY
```

Cada Markdown de `corpus/` se carga con Unstructured y se indexa entero, como un fragmento, con su procedencia (archivo, documento y categoría): 46 documentos, 46 fragmentos. Los embeddings son de `gemini-embedding-001` y la colección de ChromaDB usa distancia coseno. Con documentos tan cortos (unos 5 KB) no merece la pena trocearlos, y así al documento técnico le llega completa cada tecnología. Para documentos largos, `FRAGMENTAR = True` en `config.py` divide cada Markdown en un fragmento por sección (`## …`), con la sección en la procedencia.

Los embeddings se calculan antes de tocar la base: si el proveedor falla a mitad, la colección anterior sigue intacta. Si el plan gratuito limita las peticiones (error 429), el indexador espera y reintenta.

## Pruebas

Usan un modelo y unos embeddings simulados, así que no necesitan clave ni conexión:

```bash
pip install pytest
pytest
```

## Créditos

El corpus técnico, los esquemas, los prompts iniciales y la estructura parten de [101_SpecLab_template](https://github.com/RicardoMoya/101_SpecLab_template), de Ricardo Moya.
