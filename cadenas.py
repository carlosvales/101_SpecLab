"""Cadenas de LangChain del único asistente. Python decide cuál se ejecuta y cuándo."""
import logging

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ValidationError

from esquemas import PRD
from exportadores import prd_a_markdown
from prompts import CONVERSACION_PRODUCTO_PROMPT, CONVERSACION_TECNICA_PROMPT, PRD_PROMPT

log = logging.getLogger(__name__)


class SalidaNoValida(ValueError):
    """El modelo no ha devuelto datos que cumplan el esquema, ni al reintentar."""


def preparar_modelos(modelos: list[ChatGoogleGenerativeAI], esquema: type[BaseModel] | None = None):
    """Encadena los modelos: el primero es el elegido y los demás solo entran si el
    proveedor falla (saturación, límite de cuota, tiempo agotado).

    Con esquema, cada modelo devuelve {raw, parsed, parsing_error}: un fallo de
    validación no se trata como fallo del proveedor y no salta al siguiente modelo.
    """
    if esquema is not None:
        modelos = [m.with_structured_output(esquema, method="json_schema", include_raw=True)
                   for m in modelos]
    principal, *reserva = modelos
    return principal.with_fallbacks(reserva) if reserva else principal


def describir_error(error: Exception | None) -> str:
    """Primer problema de validación en una línea, sin volcar la salida del modelo."""
    causa = getattr(error, "__cause__", None) or error
    if isinstance(causa, ValidationError):
        detalle = causa.errors()[0]
        lugar = ".".join(str(parte) for parte in detalle["loc"])
        return f"{lugar}: {detalle['msg']}" if lugar else detalle["msg"]
    return str(causa).splitlines()[0][:200] if causa else "respuesta vacía"


def generar_estructurado(prompt: ChatPromptTemplate, datos: dict,
                         modelos: list[ChatGoogleGenerativeAI], esquema: type[BaseModel]):
    """Invoca la cadena y valida la salida. Si no cumple el esquema, se lo dice al
    modelo una vez, con el error concreto, para que la corrija."""
    cadena = prompt | preparar_modelos(modelos, esquema)
    salida = cadena.invoke(datos)
    if salida["parsed"] is not None and salida["parsing_error"] is None:
        return salida["parsed"]

    problema = describir_error(salida["parsing_error"])
    log.warning("Salida no válida, se reintenta: %s", problema)
    correccion = [AIMessage(content=salida["raw"].text or ""),
                  HumanMessage(content=f"Tu respuesta no cumple la estructura: {problema}. "
                               "Devuélvela completa y corregida.")]
    salida = cadena.invoke({**datos, "correccion": correccion})
    if salida["parsed"] is not None and salida["parsing_error"] is None:
        return salida["parsed"]
    raise SalidaNoValida(describir_error(salida["parsing_error"]))


def responder_conversacion(mensaje: str, historial: list[BaseMessage], fase: str,
                           modelos: list[ChatGoogleGenerativeAI]) -> str:
    """Ejecuta la cadena de conversación adecuada para la fase controlada por Python."""
    prompt = CONVERSACION_PRODUCTO_PROMPT if fase == "producto" else CONVERSACION_TECNICA_PROMPT
    cadena = prompt | preparar_modelos(modelos)
    respuesta = cadena.invoke({"historial": historial, "mensaje": mensaje})
    log.info("Respondió %s", respuesta.response_metadata.get("model_name"))
    return respuesta.text


def generar_prd(historial: list[BaseMessage], modelos: list[ChatGoogleGenerativeAI],
                prd_actual: PRD | None = None) -> PRD:
    """Genera o actualiza el PRD. Sin RAG: solo usa la conversación y el PRD vigente."""
    return generar_estructurado(PRD_PROMPT, {
        "historial": historial,
        "prd_actual": prd_a_markdown(prd_actual) if prd_actual else "",
    }, modelos, PRD)


def generar_documento_tecnico(prd_markdown: str, preferencias: str, contexto: str, llm):
    pass
