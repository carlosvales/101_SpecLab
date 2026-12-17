"""Pruebas de las cadenas con modelos falsos: reserva ante fallos y reintento con el error."""
import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

import cadenas
from esquemas import PRD


class ModeloSaturado(FakeListChatModel):
    """Simula un 503 de Google."""

    def _call(self, *args, **kwargs):
        raise RuntimeError("503 UNAVAILABLE")


def test_si_el_modelo_elegido_falla_responde_el_de_reserva():
    modelos = [ModeloSaturado(responses=["x"]), FakeListChatModel(responses=["hola"])]
    assert cadenas.responder_conversacion("hola", [], "producto", modelos) == "hola"


PROMPT = ChatPromptTemplate.from_messages([
    ("human", "{dato}"), MessagesPlaceholder("correccion", optional=True)])


def guion(monkeypatch, salidas):
    """Sustituye los modelos por salidas preparadas y registra lo que reciben."""
    recibido = []

    def responder(valor_prompt):
        recibido.append(valor_prompt.to_messages())
        return salidas.pop(0)

    monkeypatch.setattr(cadenas, "preparar_modelos", lambda modelos, esquema=None:
                        RunnableLambda(responder))
    return recibido


def error_de_validacion():
    try:
        PRD.model_validate({})
    except ValidationError as error:
        return error


def valida():
    return {"raw": AIMessage(content="{}"), "parsed": "PRD válido", "parsing_error": None}


def invalida():
    return {"raw": AIMessage(content='{"mal": 1}'), "parsed": None,
            "parsing_error": error_de_validacion()}


def test_una_salida_invalida_se_corrige_con_el_error(monkeypatch):
    recibido = guion(monkeypatch, [invalida(), valida()])
    assert cadenas.generar_estructurado(PROMPT, {"dato": "x"}, [], PRD) == "PRD válido"
    assert len(recibido) == 2
    aviso = recibido[1][-1].content
    assert "no cumple la estructura" in aviso and "introduccion" in aviso
    assert recibido[1][-2].content == '{"mal": 1}'


def test_dos_salidas_invalidas_lanzan_salida_no_valida(monkeypatch):
    guion(monkeypatch, [invalida(), invalida()])
    with pytest.raises(cadenas.SalidaNoValida, match="introduccion"):
        cadenas.generar_estructurado(PROMPT, {"dato": "x"}, [], PRD)
