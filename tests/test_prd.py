"""Pruebas del PRD: esquema, Markdown y flujo en la interfaz con un modelo simulado."""
from pathlib import Path

import pytest
from pydantic import ValidationError
from streamlit.testing.v1 import AppTest

import cadenas
from esquemas import PRD
from exportadores import prd_a_markdown

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def datos_prd(historias=1):
    return {
        "introduccion": "Reservas de la pista de pádel de una comunidad.",
        "objetivos": ["Evitar reservas solapadas"],
        "casos_uso": [{"identificador": "CU-01", "nombre": "Reservar", "actor": "Vecino",
                       "descripcion": "Reserva un turno | de una hora"}],
        "historias_usuario": [
            {"identificador": f"HU-0{n}", "titulo": f"Historia {n}",
             "caso_uso_asociado": "CU-01",
             "enunciado": "Como vecino, quiero reservar, para jugar.",
             "criterios_aceptacion": ["Una reserva por vivienda y día"]}
            for n in range(1, historias + 1)],
    }


def test_el_esquema_acepta_un_prd_coherente():
    assert PRD.model_validate(datos_prd()).casos_uso[0].identificador == "CU-01"


@pytest.mark.parametrize("cambio", [
    lambda d: d["historias_usuario"][0].update(caso_uso_asociado="CU-09"),
    lambda d: d["historias_usuario"][0].update(enunciado="Reservar la pista"),
    lambda d: d["historias_usuario"][0].update(criterios_aceptacion=[]),
    lambda d: d["casos_uso"][0].update(identificador="caso 1"),
    lambda d: d.update(historias_usuario=d["historias_usuario"] * 2),
])
def test_el_esquema_rechaza_un_prd_incoherente(cambio):
    datos = datos_prd()
    cambio(datos)
    with pytest.raises(ValidationError):
        PRD.model_validate(datos)


def test_markdown_tiene_las_cuatro_secciones_y_no_rompe_la_tabla():
    md = prd_a_markdown(PRD.model_validate(datos_prd()))
    for seccion in ("## 1. Introducción", "## 2. Objetivos", "## 3. Casos de uso",
                    "## 4. Historias de usuario", "### HU-01. Historia 1"):
        assert seccion in md
    assert "Reserva un turno \\| de una hora" in md


@pytest.fixture
def modelo_simulado(monkeypatch):
    """Conversación y PRD simulados. Cada llamada a generar_prd consume una respuesta."""
    respuestas = []
    recibido = []

    def prd_simulado(historial, llm, prd_actual=None):
        recibido.append(prd_actual)
        respuesta = respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return PRD.model_validate(respuesta)

    monkeypatch.setattr(cadenas, "responder_conversacion",
                        lambda mensaje, historial, fase, llm: f"[{fase}] ok")
    monkeypatch.setattr(cadenas, "generar_prd", prd_simulado)
    return respuestas, recibido


def abrir():
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.text_input[0].set_value("clave-de-prueba").run()
    return app


def boton_prd(app):
    return next(b for b in app.sidebar.button if "PRD" in b.label)


def test_generar_corregir_y_conservar_el_prd(modelo_simulado):
    respuestas, recibido = modelo_simulado
    app = abrir()
    assert boton_prd(app).disabled  # sin conversación no hay PRD que generar

    app.chat_input[0].set_value("Quiero una app de reservas").run()
    respuestas.append(datos_prd(1))
    boton_prd(app).click().run()
    assert app.session_state["prd_version"] == 1
    assert app.session_state["fase"] == "tecnica"
    assert boton_prd(app).label == "Actualizar PRD"
    assert not app.warning

    # Una corrección posterior deja el PRD marcado como pendiente.
    app.chat_input[0].set_value("Añade cancelar reservas").run()
    assert app.warning
    assert app.chat_message[-1].markdown[0].value == "[tecnica] ok"

    # Una salida inválida no borra la versión 1.
    respuestas.append(cadenas.SalidaNoValida("historias_usuario.0: falta la fórmula"))
    boton_prd(app).click().run()
    assert app.session_state["prd_version"] == 1
    assert "Se conserva la versión 1" in app.error[0].value

    respuestas.append(datos_prd(2))
    boton_prd(app).click().run()
    assert app.session_state["prd_version"] == 2
    assert recibido[-1] is not None  # la corrección parte del PRD vigente
    assert "HU-02" in app.session_state["prd_markdown"]
    assert not app.warning
