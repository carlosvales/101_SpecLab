# 101_SpecLab

Asistente conversacional que convierte una idea en un documento de requisitos (PRD) y un documento técnico.

## Estado

- [x] Conversación con historial
- [x] Cambio de fase: producto y técnica
- [x] Generación y corrección del PRD, con validación y descarga en Markdown
- [ ] Índice del corpus en ChromaDB y recuperación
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

## Pruebas

Usan un modelo simulado, así que no necesitan clave ni conexión:

```bash
pip install pytest
pytest
```

## Créditos

El corpus técnico, los esquemas, los prompts iniciales y la estructura parten de [101_SpecLab_template](https://github.com/RicardoMoya/101_SpecLab_template), de Ricardo Moya.
