"""Interfaz de SpecLab: estado de la sesión y coordinación de las acciones."""
import logging

import streamlit as st
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from cadenas import responder_conversacion
from config import ESPERA_MAXIMA, MODELOS, REINTENTOS, TEMPERATURE

SALUDO = ("Soy SpecLab, tu asistente para definir productos de software. "
          "Cuéntame qué aplicación quieres crear.")


def iniciar_estado() -> None:
    """Inicializa la información que vive solo durante esta sesión de Streamlit."""
    valores = {
        "mensajes": [{"rol": "assistant", "contenido": SALUDO, "fase": "producto"}],
        "fase": "producto",
        "error": None,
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


def mostrar_configuracion() -> ChatGoogleGenerativeAI | None:
    """Dibuja la barra lateral y devuelve el modelo, o None si falta la clave."""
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
    estado.error = None
    try:
        respuesta = responder_conversacion(
            texto, construir_historial(estado.mensajes), estado.fase, llm)
    except Exception as error:  # el proveedor lanza tipos distintos según el fallo
        logging.getLogger(__name__).warning("Fallo del modelo: %s", type(error).__name__)
        estado.error = ("No se ha podido obtener respuesta. Puede que el modelo esté "
                        "saturado: prueba con otro o revisa la API key. "
                        f"Tu mensaje no se ha enviado: «{texto}»")
        return
    estado.mensajes += [
        {"rol": "user", "contenido": texto, "fase": estado.fase},
        {"rol": "assistant", "contenido": respuesta, "fase": estado.fase},
    ]


def main() -> None:
    st.set_page_config(page_title="101_SpecLab", page_icon="🧭", layout="wide")
    st.title("101_SpecLab")
    st.caption("Asistente para definir productos de software")
    iniciar_estado()
    llm = mostrar_configuracion()

    texto = st.chat_input("Escribe tu mensaje", disabled=llm is None)
    if texto and llm is not None:
        with st.spinner("Pensando…"):
            atender_mensaje(texto, llm)

    for mensaje in st.session_state.mensajes:
        with st.chat_message(mensaje["rol"]):
            st.markdown(mensaje["contenido"])
    if llm is None:
        st.info("Escribe tu API key de Google en la barra lateral para empezar.")
    if st.session_state.error:
        st.error(st.session_state.error)


main()
