from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from esquemas import PRD
from exportadores import prd_a_markdown
from prompts import CONVERSACION_PRODUCTO_PROMPT, CONVERSACION_TECNICA_PROMPT, PRD_PROMPT


def responder_conversacion(mensaje: str, historial: list[BaseMessage], fase: str,
                            llm: ChatGoogleGenerativeAI) -> str:
    """Ejecuta la cadena de conversación adecuada para la fase controlada por Python."""
    prompt = CONVERSACION_PRODUCTO_PROMPT if fase == "producto" else CONVERSACION_TECNICA_PROMPT
    cadena = prompt | llm
    respuesta = cadena.invoke({"historial": historial, "mensaje": mensaje})
    return respuesta.text


def generar_prd(historial: list[BaseMessage], llm: ChatGoogleGenerativeAI,
                prd_actual: PRD | None = None) -> PRD:
    """Genera o actualiza el PRD. Sin RAG: solo usa la conversación.

    El modelo devuelve datos con la forma del esquema y Pydantic los valida;
    si no cumplen, lanza ValidationError y quien llama conserva la versión anterior.
    """
    cadena = PRD_PROMPT | llm.with_structured_output(PRD, method="json_schema")
    resultado = cadena.invoke({
        "historial": historial,
        "prd_actual": prd_a_markdown(prd_actual) if prd_actual else "",
    })
    if resultado is None:
        raise ValueError("El modelo no ha devuelto un PRD")
    return PRD.model_validate(resultado.model_dump() if isinstance(resultado, PRD) else resultado)


def generar_documento_tecnico(prd_markdown: str, preferencias: str, contexto: str, llm):
    pass
