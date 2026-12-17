"""Estructuras de los dos documentos que genera SpecLab.

Las clases internas describen sus elementos. Los campos son obligatorios;
Pydantic comprueba los tipos y, en el PRD, también la coherencia de los
identificadores, que es lo que necesita la exportación a CSV.
"""
import re

from pydantic import BaseModel, Field, model_validator

FORMULA_HISTORIA = re.compile(r"^\s*como\b.+\bquiero\b.+\bpara\b", re.IGNORECASE | re.DOTALL)


class PRD(BaseModel):
    """Documento de requisitos del producto."""

    class CasoUso(BaseModel):
        identificador: str = Field(pattern=r"^CU-\d{2,}$")
        nombre: str = Field(min_length=1)
        actor: str = Field(min_length=1)
        descripcion: str = Field(min_length=1)

    class HistoriaUsuario(BaseModel):
        identificador: str = Field(pattern=r"^HU-\d{2,}$")
        titulo: str = Field(min_length=1)
        caso_uso_asociado: str
        enunciado: str
        criterios_aceptacion: list[str] = Field(min_length=1)

        @model_validator(mode="after")
        def seguir_formula(self):
            if not FORMULA_HISTORIA.match(self.enunciado):
                raise ValueError(f"{self.identificador}: el enunciado no sigue "
                                 "«Como ..., quiero ..., para ...»")
            return self

    introduccion: str = Field(min_length=1)
    objetivos: list[str] = Field(min_length=1)
    casos_uso: list[CasoUso] = Field(min_length=1)
    historias_usuario: list[HistoriaUsuario] = Field(min_length=1)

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
        nombre: str
        funcion: str
        justificacion: str
        estado: str

    class FuenteTecnica(BaseModel):
        fuente: str
        uso: str

    contexto_restricciones: str
    tecnologias: list[TecnologiaSeleccionada]
    organizacion_integracion: str
    reglas_desarrollo: list[str]
    fuentes: list[FuenteTecnica]
    decisiones_pendientes: list[str]
