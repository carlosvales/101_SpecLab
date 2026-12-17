"""Estructuras de los dos documentos que genera SpecLab.

Las clases internas describen sus elementos. Los campos son obligatorios.
Las descripciones viajan al modelo dentro del esquema JSON y le dicen qué
va en cada campo. Pydantic comprueba los tipos y, en el PRD, también la
coherencia de los identificadores, que es lo que necesita la exportación a CSV.
"""
import re
from typing import Literal

from pydantic import BaseModel, Field, model_validator

FORMULA_HISTORIA = re.compile(r"^\s*como\b.+\bquiero\b.+\bpara\b", re.IGNORECASE | re.DOTALL)


class PRD(BaseModel):
    """Documento de requisitos del producto."""

    class CasoUso(BaseModel):
        identificador: str = Field(pattern=r"^CU-\d{2,}$",
                                   description="Identificador consecutivo: CU-01, CU-02...")
        nombre: str = Field(min_length=1, description="Nombre corto del caso de uso.")
        actor: str = Field(min_length=1, description="Tipo de usuario que lo realiza.")
        descripcion: str = Field(min_length=1, description="Qué hace el actor, en una o dos frases.")

    class HistoriaUsuario(BaseModel):
        identificador: str = Field(pattern=r"^HU-\d{2,}$",
                                   description="Identificador consecutivo: HU-01, HU-02...")
        titulo: str = Field(min_length=1, description="Título corto de la historia.")
        caso_uso_asociado: str = Field(
            description="Identificador de uno de los casos de uso de este PRD, como CU-01.")
        enunciado: str = Field(
            description="Frase con la forma «Como [usuario], quiero [acción], para [beneficio]».")
        criterios_aceptacion: list[str] = Field(
            min_length=1, description="Condiciones verificables, una frase cada una.")

        @model_validator(mode="after")
        def seguir_formula(self):
            if not FORMULA_HISTORIA.match(self.enunciado):
                raise ValueError(f"{self.identificador}: el enunciado no sigue "
                                 "«Como ..., quiero ..., para ...»")
            return self

    introduccion: str = Field(
        min_length=1, description="Qué es la aplicación, para qué sirve y a quién va dirigida.")
    objetivos: list[str] = Field(min_length=1, description="Resultados que se quieren conseguir.")
    casos_uso: list[CasoUso] = Field(min_length=1, description="Conjunto reducido de casos de uso.")
    historias_usuario: list[HistoriaUsuario] = Field(
        min_length=1, description="Historias ligadas a los casos de uso anteriores.")

    @model_validator(mode="after")
    def relacionar_identificadores(self):
        casos = [caso.identificador for caso in self.casos_uso]
        historias = [historia.identificador for historia in self.historias_usuario]
        if len(set(casos)) != len(casos) or len(set(historias)) != len(historias):
            raise ValueError("Hay identificadores repetidos")
        for historia in self.historias_usuario:
            if historia.caso_uso_asociado not in casos:
                raise ValueError(f"{historia.identificador} apunta a "
                                 f"{historia.caso_uso_asociado}, que no existe")
        return self


class DocumentoTecnico(BaseModel):
    """Tecnologías y criterios de desarrollo propuestos para el producto."""

    class TecnologiaSeleccionada(BaseModel):
        nombre: str = Field(description="Nombre de la tecnología, como PostgreSQL.")
        funcion: str = Field(description="Qué papel cumple en el producto.")
        justificacion: str = Field(description="Por qué encaja con el PRD y las preferencias.")
        estado: Literal["confirmada", "propuesta"] = Field(
            description="«confirmada» si la persona la eligió o la exigió; "
                        "«propuesta» si la sugiere el asistente.")

    class FuenteTecnica(BaseModel):
        fuente: str = Field(description="Ruta del documento del corpus del que sale la información.")
        uso: str = Field(description="Qué parte del documento técnico se apoya en esa fuente.")

    contexto_restricciones: str = Field(
        description="Resumen del producto y de las restricciones técnicas expresadas.")
    tecnologias: list[TecnologiaSeleccionada] = Field(
        description="Tecnologías seleccionadas, cada una con su estado.")
    organizacion_integracion: str = Field(
        description="Cómo se organizan e integran las piezas del sistema.")
    reglas_desarrollo: list[str] = Field(description="Reglas o recomendaciones de desarrollo.")
    fuentes: list[FuenteTecnica] = Field(
        description="Fragmentos del corpus usados. Vacía si el corpus no aportó nada.")
    decisiones_pendientes: list[str] = Field(
        description="Cuestiones sin decidir o que el corpus no cubre.")
