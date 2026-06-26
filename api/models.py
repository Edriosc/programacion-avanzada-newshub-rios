"""Modelos de dominio y schemas Pydantic de NewsHub & AI Chat.

- :class:`Noticia` es la clase de dominio: encapsula los datos de una noticia,
  expone propiedades de solo lectura y define métodos dunder relevantes.
- Las clases ``*Schema`` / ``*Request`` son modelos Pydantic usados por FastAPI
  para validar entradas y serializar salidas.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Noticia:
    """Representa una noticia con sus datos encapsulados.

    Los atributos son privados (prefijo ``_``) y se exponen mediante
    propiedades de solo lectura, cumpliendo el requisito de encapsulamiento.
    """

    def __init__(
        self,
        id: str,
        titulo: str,
        url: str,
        contenido: str,
        fecha: str,
    ) -> None:
        self._id: str = str(id)
        self._titulo: str = (titulo or "").strip()
        self._url: str = url or ""
        self._contenido: str = (contenido or "").strip()
        self._fecha: str = fecha or ""

    # --- Propiedades de solo lectura (encapsulamiento) ---------------------
    @property
    def id(self) -> str:
        return self._id

    @property
    def titulo(self) -> str:
        return self._titulo

    @property
    def url(self) -> str:
        return self._url

    @property
    def contenido(self) -> str:
        return self._contenido

    @property
    def fecha(self) -> str:
        return self._fecha

    def extracto(self, largo: int = 220) -> str:
        """Devuelve un extracto del contenido recortado a ``largo`` caracteres."""
        texto = self._contenido
        if len(texto) <= largo:
            return texto
        return texto[:largo].rsplit(" ", 1)[0] + "…"

    def to_dict(self) -> dict[str, str]:
        """Serializa la noticia al contrato de la API: id, titulo, url, contenido, fecha."""
        return {
            "id": self._id,
            "titulo": self._titulo,
            "url": self._url,
            "contenido": self._contenido,
            "fecha": self._fecha,
        }

    # --- Métodos dunder ----------------------------------------------------
    def __str__(self) -> str:
        return f"{self._titulo} ({self._fecha})"

    def __repr__(self) -> str:
        return f"Noticia(id={self._id!r}, titulo={self._titulo!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Noticia):
            return NotImplemented
        return self._id == other._id

    def __hash__(self) -> int:
        return hash(self._id)


# ---------------------------------------------------------------------------
# Schemas Pydantic (validación de entrada/salida en FastAPI)
# ---------------------------------------------------------------------------
class NoticiaSchema(BaseModel):
    """Schema de salida de una noticia."""

    id: str
    titulo: str
    url: str
    contenido: str
    fecha: str


class NoticiasResponse(BaseModel):
    """Respuesta paginada de un listado de noticias."""

    offset: int
    count: int
    resultados: list[NoticiaSchema]


class ChatMessage(BaseModel):
    """Un mensaje del historial de conversación."""

    role: str = Field(..., description="'user' o 'assistant'")
    content: str


class ChatRequest(BaseModel):
    """Cuerpo de la petición a POST /api/chat."""

    mensaje: str = Field(..., min_length=1, description="Mensaje del usuario")
    modelo: str = Field(..., description="ID del modelo de OpenRouter")
    historial: list[ChatMessage] = Field(default_factory=list)
    contexto: list[NoticiaSchema] = Field(
        default_factory=list,
        description="Noticias seleccionadas para usar como contexto",
    )


class ChatResponse(BaseModel):
    """Respuesta de POST /api/chat."""

    respuesta: str
    modelo: str


class ResumenRequest(BaseModel):
    """Cuerpo de la petición a POST /api/resumen (extensión)."""

    modelo: str
    noticias: list[NoticiaSchema] = Field(..., min_length=1)


class ResumenResponse(BaseModel):
    """Respuesta del resumen automático (extensión)."""

    resumen: str
    modelo: str


def noticia_to_schema(noticia: Noticia) -> NoticiaSchema:
    """Convierte un objeto de dominio :class:`Noticia` en su schema Pydantic."""
    data: dict[str, Any] = noticia.to_dict()
    return NoticiaSchema(**data)
