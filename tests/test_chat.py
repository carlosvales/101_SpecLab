"""Pruebas del chat con un modelo simulado: no necesitan API key ni conexión."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import cadenas

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def llamadas(monkeypatch):
    """Sustituye la cadena y registra lo que recibe en cada turno."""
    registro = []

    def simulada(mensaje, historial, fase, llm):
        registro.append({"mensaje": mensaje, "fase": fase,
                         "historial": [(m.type, m.content) for m in historial]})
        if mensaje == "falla":
            raise RuntimeError("detalle interno")
        return f"respuesta a {mensaje}"

    monkeypatch.setattr(cadenas, "responder_conversacion", simulada)
    return registro


def abrir(clave="clave-de-prueba"):
    app = AppTest.from_file(APP, default_timeout=60).run()
    if clave:
        app.sidebar.text_input[0].set_value(clave).run()
    return app


def test_sin_clave_el_chat_esta_bloqueado():
    app = abrir(clave="")
    assert not app.exception
    assert app.chat_input[0].disabled
    assert app.info


def test_cada_turno_recibe_el_historial_anterior(llamadas):
    app = abrir()
    app.chat_input[0].set_value("uno").run()
    app.chat_input[0].set_value("dos").run()
    assert not app.exception
    assert llamadas[0]["historial"] == []
    assert llamadas[1]["historial"] == [("human", "uno"), ("ai", "respuesta a uno")]
    assert llamadas[1]["fase"] == "producto"


def test_un_fallo_conserva_la_conversacion(llamadas):
    app = abrir()
    app.chat_input[0].set_value("uno").run()
    app.chat_input[0].set_value("falla").run()
    assert len(app.session_state["mensajes"]) == 3
    assert "falla" in app.error[0].value
    assert "detalle interno" not in app.error[0].value
    app.chat_input[0].set_value("dos").run()
    assert not app.error
    assert len(app.session_state["mensajes"]) == 5
