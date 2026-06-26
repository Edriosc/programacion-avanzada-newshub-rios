"""Excepciones personalizadas del backend NewsHub & AI Chat.

Todas heredan de :class:`NewsHubError`, que a su vez hereda de ``Exception``.
Esto permite capturar de forma genérica cualquier error propio del dominio
con ``except NewsHubError`` o de forma específica según el caso.
"""
from __future__ import annotations


class NewsHubError(Exception):
    """Excepción base para todos los errores del dominio NewsHub."""


class ConfigurationError(NewsHubError):
    """Se lanza cuando falta configuración requerida (p. ej. la API key)."""


class NewsAPIError(NewsHubError):
    """Se lanza cuando falla la obtención o el parseo de noticias externas."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code: int | None = status_code


class ChatServiceError(NewsHubError):
    """Se lanza cuando falla la comunicación con el servicio LLM (OpenRouter)."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code: int | None = status_code
