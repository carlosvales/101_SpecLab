"""Interfaz de SpecLab: estado de la sesión y coordinación de las acciones."""
import logging

import streamlit as st
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError

from cadenas import generar_prd, responder_conversacion
from config import ESPERA_MAXIMA, MODELOS, REINTENTOS, TEMPERATURE
from exportadores import prd_a_markdown

SALUDO = ("Soy SpecLab, tu asistente para definir productos de software. "
          "Cuéntame qué aplicación quieres crear.")
ERROR_MODELO = ("No se ha podido obtener respuesta. Puede que el modelo esté saturado: "
                "prueba con otro o revisa la API key.")
log = logging.getLogger(__name__)


def iniciar_estado() -> None:
    """Inicializa la información que vive solo durante esta sesión de Streamlit."""
    valores = {
        "mensajes": [{"rol": "assistant", "contenido": SALUDO, "fase": "producto"}],
        "fase": "producto",
        "error": None,
        "mensaje_exito": None,
        "prd": None,             # última versión válida (objeto Pydantic)
        "prd_markdown": "",      # lo que se muestra y se descarga
        "prd_version": 0,
        "prd_mensajes": 0,       # mensajes que conocía la última versión
    }
    for clave, valor in valores.items():
        st.session_state.setdefault(clave, valor)


def construir_historial(mensajes: list[dict]) -> list[BaseMessage]:
    """Convierte los mensajes guardados al formato de LangChain.

    El saludo inicial es texto fijo de la interfaz: se omite para que el
    historial que recibe el modelo empiece siempre por el usuario.
    """
    clases = {"user": HumanMessage, "assistant": AIMessage}
    return [clases[m["rol"]](content=m["contenido"]) for m in mensajes[1:]]


def prd_pendiente() -> bool:
    """Hay conversación posterior a la última versión del PRD."""
    estado = st.session_state
    return estado.prd is not None and len(estado.mensajes) > estado.prd_mensajes


def mostrar_configuracion() -> ChatGoogleGenerativeAI | None:
    """Dibuja la configuración de la barra lateral y devuelve el modelo, o None si falta la clave."""
    with st.sidebar:
        st.header("Configuración")
        api_key = st.text_input("API key de Google", type="password",
                                help="Solo se usa en esta sesión. No se guarda.")
        modelo = st.selectbox("Modelo", MODELOS)
        temperatura = st.slider("Temperatura", 0.0, 1.0, TEMPERATURE, 0.1)
    if not api_key.strip():
        return None
    return ChatGoogleGenerativeAI(model=modelo, google_api_key=api_key.strip(),
                                  temperature=temperatura, timeout=ESPERA_MAXIMA,
                                  max_retries=REINTENTOS)


def atender_mensaje(texto: str, llm: ChatGoogleGenerativeAI) -> None:
    """Envía un mensaje y guarda el turno completo solo si el modelo responde."""
    estado = st.session_state
    estado.error = estado.mensaje_exito = None
    try:
        respuesta = responder_conversacion(
            texto, construir_historial(estado.mensajes), estado.fase, llm)
    except Exception as error:  # el proveedor lanza tipos distintos según el fallo
        log.warning("Fallo del modelo: %s", type(error).__name__)
        estado.error = f"{ERROR_MODELO} Tu mensaje no se ha enviado: «{texto}»"
        return
    estado.mensajes += [
        {"rol": "user", "contenido": texto, "fase": estado.fase},
        {"rol": "assistant", "contenido": respuesta, "fase": estado.fase},
    ]


def actualizar_prd(llm: ChatGoogleGenerativeAI) -> None:
    """Genera o corrige el PRD. Si falla, la versión anterior sigue intacta."""
    estado = st.session_state
    estado.error = estado.mensaje_exito = None
    try:
        prd = generar_prd(construir_historial(estado.mensajes), llm, estado.prd)
    except (ValidationError, OutputParserException, ValueError) as error:
        log.warning("PRD no válido: %s", error)
        estado.error = ("El modelo ha devuelto un PRD que no cumple la estructura "
                        f"({resumir_error(error)}). {conservada('PRD', estado.prd_version)}")
        return
    except Exception as error:
        log.warning("Fallo del modelo: %s", type(error).__name__)
        estado.error = f"{ERROR_MODELO} {conservada('PRD', estado.prd_version)}"
        return
    estado.prd = prd
    estado.prd_markdown = prd_a_markdown(prd)
    estado.prd_version += 1
    estado.prd_mensajes = len(estado.mensajes)
    estado.fase = "tecnica"
    estado.mensaje_exito = (f"PRD versión {estado.prd_version} listo. Puedes corregirlo en el "
                            "chat y pulsar «Actualizar PRD», o seguir con las preferencias técnicas.")


def resumir_error(error: Exception) -> str:
    """Primer problema de validación, sin volcar la salida completa del modelo."""
    if isinstance(error, ValidationError):
        detalle = error.errors()[0]
        lugar = ".".join(str(parte) for parte in detalle["loc"])
        return f"{lugar}: {detalle['msg']}" if lugar else detalle["msg"]
    return str(error).splitlines()[0][:200]


def conservada(documento: str, version: int) -> str:
    if version:
        return f"Se conserva la versión {version} del {documento}."
    return f"Todavía no hay ningún {documento} generado."


def mostrar_acciones(llm: ChatGoogleGenerativeAI | None) -> None:
    """Botones de la barra lateral. El código decide qué acción está disponible."""
    estado = st.session_state
    hay_conversacion = len(estado.mensajes) > 1
    with st.sidebar:
        st.header("Documentos")
        etiqueta = "Actualizar PRD" if estado.prd else "Generar PRD"
        if st.button(etiqueta, icon=":material/description:", use_container_width=True,
                     disabled=llm is None or not hay_conversacion):
            with st.spinner("Generando el PRD…"):
                actualizar_prd(llm)
            st.rerun()  # vuelve a dibujar botones y pestañas con el PRD nuevo


def mostrar_prd() -> None:
    estado = st.session_state
    if estado.prd is None:
        st.info("El PRD aparecerá aquí cuando lo generes desde la barra lateral.")
        return
    st.caption(f"Versión {estado.prd_version}")
    if prd_pendiente():
        st.warning("Hay mensajes posteriores a esta versión. Pulsa «Actualizar PRD» "
                   "si incluyen cambios del producto.")
    st.download_button("Descargar PRD (.md)", estado.prd_markdown, file_name="PRD.md",
                       mime="text/markdown", icon=":material/download:")
    st.markdown(estado.prd_markdown)


def main() -> None:
    st.set_page_config(page_title="101_SpecLab", page_icon="🧭", layout="wide")
    st.title("101_SpecLab")
    st.caption("Asistente para definir productos de software")
    iniciar_estado()
    estado = st.session_state
    llm = mostrar_configuracion()

    # El mensaje se procesa antes de dibujar los botones para que reflejen el estado nuevo.
    texto = st.chat_input("Escribe tu mensaje", disabled=llm is None)
    if texto and llm is not None:
        with st.spinner("Pensando…"):
            atender_mensaje(texto, llm)
    mostrar_acciones(llm)

    if llm is None:
        st.info("Escribe tu API key de Google en la barra lateral para empezar.")
    if estado.error:
        st.error(estado.error)
    if estado.mensaje_exito:
        st.success(estado.mensaje_exito)

    conversacion, prd = st.tabs(["Conversación", "PRD"])
    with conversacion:
        for mensaje in estado.mensajes:
            with st.chat_message(mensaje["rol"]):
                st.markdown(mensaje["contenido"])
    with prd:
        mostrar_prd()


main()
