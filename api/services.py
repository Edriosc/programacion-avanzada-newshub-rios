"""Servicios del backend NewsHub & AI Chat.

Contiene la lógica de negocio separada de las rutas de FastAPI:

- :class:`NewsSource`        -> clase base abstracta (jerarquía con herencia).
- :class:`BioBioChileSource` -> implementación concreta para BioBioChile.
- :class:`ChatClient`        -> cliente del LLM vía OpenRouter (API tipo OpenAI).
- :class:`ConversationHistory` -> gestiona el historial y arma el prompt.
"""
from __future__ import annotations

import re
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx

from exceptions import ChatServiceError, ConfigurationError, NewsAPIError
from models import ChatMessage, Noticia

# Campos candidatos en las respuestas de BioBioChile. El parseo es tolerante
# porque la API pública no garantiza un esquema estable.
_CAMPOS_ID = ("ID", "id", "post_id", "postId", "noticia_id")
_CAMPOS_TITULO = ("post_title", "titulo", "title", "titulo_html", "nombre", "titular")
_CAMPOS_URL = (
    "post_URL_https", "post_URL", "url", "link", "permalink",
    "post_url", "short_url", "enlace",
)
_CAMPOS_CONTENIDO = (
    "post_content", "contenido", "content", "post_excerpt", "extracto",
    "excerpt", "bajada", "resumen", "descripcion",
)
_CAMPOS_FECHA = (
    "post_date_txt", "post_date", "raw_post_date", "post_date_date",
    "fecha", "date", "fecha_publicacion", "created_at", "published",
)


def _primer_valor(item: dict[str, Any], claves: tuple[str, ...]) -> str:
    """Devuelve el primer valor no vacío entre ``claves`` del diccionario."""
    for clave in claves:
        valor = item.get(clave)
        if valor:
            return str(valor)
    return ""


_TAG_RE = re.compile(r"<[^>]+>")
_ENTIDADES = (
    ("&nbsp;", " "), ("&amp;", "&"), ("&quot;", '"'), ("&#039;", "'"),
    ("&#8217;", "'"), ("&lt;", "<"), ("&gt;", ">"), ("&hellip;", "…"),
)


def _limpiar_html(texto: str, max_len: int = 1500) -> str:
    """Quita etiquetas HTML, normaliza entidades y recorta el largo."""
    sin_tags = _TAG_RE.sub(" ", texto)
    for entidad, char in _ENTIDADES:
        sin_tags = sin_tags.replace(entidad, char)
    limpio = " ".join(sin_tags.split())
    return limpio[:max_len]


# ---------------------------------------------------------------------------
# Jerarquía de fuentes de noticias (herencia + polimorfismo)
# ---------------------------------------------------------------------------
class NewsSource(ABC):
    """Clase base abstracta para una fuente de noticias.

    Permite agregar nuevas fuentes (La Tercera, EMOL, etc.) sin tocar las
    rutas: basta heredar de esta clase e implementar los métodos abstractos.
    """

    def __init__(self, client: httpx.Client, timeout: float = 8.0) -> None:
        self._client: httpx.Client = client
        self._timeout: float = timeout

    @property
    @abstractmethod
    def nombre(self) -> str:
        """Nombre legible de la fuente."""

    @abstractmethod
    def fetch_ultimas(self, offset: int = 0) -> list[Noticia]:
        """Feed general con las últimas noticias (todas las secciones)."""

    @abstractmethod
    def buscar(self, query: str, offset: int = 0) -> list[Noticia]:
        """Busca noticias por término."""

    @abstractmethod
    def fetch_categoria(self, categoria: str, offset: int = 0) -> list[Noticia]:
        """Obtiene noticias de una categoría/tema dado."""

    def fetch_nacional(self, offset: int = 0) -> list[Noticia]:
        """Endpoint requerido. En BioBioChile el feed base es general (últimas)."""
        return self.fetch_ultimas(offset=offset)


class BioBioChileSource(NewsSource):
    """Fuente de noticias concreta basada en la API pública de BioBioChile."""

    LISTA_URL = "https://www.biobiochile.cl/lista/api/get-todo-sin-robin"
    BUSCAR_URL = "https://www.biobiochile.cl/lista/api/buscador"
    MAX_RESULTADOS = 15

    # Importante: el endpoint de lista de BioBioChile IGNORA el parámetro de
    # categoría (siempre devuelve el feed general). Por eso las "categorías" se
    # resuelven vía el buscador, que sí filtra. Cada clave mapea al término de
    # búsqueda que mejor representa la sección.
    CATEGORIAS: dict[str, str] = {
        "deportes": "deportes",
        "economia": "economía",
        "internacional": "internacional",
        "tecnologia": "tecnología",
        "tendencias": "tendencias",
        "espectaculos": "espectáculos",
    }

    @property
    def nombre(self) -> str:
        return "BioBioChile"

    def _get_json(self, url: str, params: dict[str, Any]) -> Any:
        """Realiza el GET y devuelve el JSON, traduciendo fallos a NewsAPIError."""
        try:
            resp = self._client.get(url, params=params, timeout=self._timeout)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            raise NewsAPIError(
                f"La fuente {self.nombre} respondió con error HTTP.",
                status_code=exc.response.status_code,
            ) from exc
        except httpx.HTTPError as exc:
            raise NewsAPIError(
                f"No se pudo contactar a {self.nombre}: {exc}"
            ) from exc
        except ValueError as exc:  # json() inválido
            raise NewsAPIError(
                f"Respuesta no válida (no JSON) desde {self.nombre}."
            ) from exc

    @staticmethod
    def _extraer_lista(data: Any) -> list[dict[str, Any]]:
        """Extrae la lista de items desde respuestas con forma variable."""
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for clave in ("notas", "data", "posts", "noticias", "results", "items", "lista"):
                valor = data.get(clave)
                if isinstance(valor, list):
                    return [x for x in valor if isinstance(x, dict)]
            # Último recurso: primera lista que aparezca en el dict.
            for valor in data.values():
                if isinstance(valor, list):
                    return [x for x in valor if isinstance(x, dict)]
        return []

    def _parse_noticia(self, item: dict[str, Any]) -> Noticia:
        return Noticia(
            id=_primer_valor(item, _CAMPOS_ID) or _primer_valor(item, _CAMPOS_URL),
            titulo=_primer_valor(item, _CAMPOS_TITULO),
            url=_primer_valor(item, _CAMPOS_URL),
            contenido=_limpiar_html(_primer_valor(item, _CAMPOS_CONTENIDO)),
            fecha=_primer_valor(item, _CAMPOS_FECHA),
        )

    def _parse_lista(self, data: Any) -> list[Noticia]:
        items = self._extraer_lista(data)
        noticias = [self._parse_noticia(it) for it in items]
        # Solo noticias con título; recorta al máximo permitido.
        return [n for n in noticias if n.titulo][: self.MAX_RESULTADOS]

    def fetch_ultimas(self, offset: int = 0) -> list[Noticia]:
        """Feed general de últimas noticias (el parámetro de categoría se ignora)."""
        params = {
            "offset": offset,
            "categorias": "group-nacional",
            "t": int(time.time()),
        }
        return self._parse_lista(self._get_json(self.LISTA_URL, params))

    def fetch_categoria(self, categoria: str, offset: int = 0) -> list[Noticia]:
        """Resuelve una categoría/tema reutilizando el buscador (polimorfismo)."""
        termino = self.CATEGORIAS.get(categoria.lower())
        if termino is None:
            raise NewsAPIError(
                f"Categoría no soportada: '{categoria}'. "
                f"Opciones: {', '.join(self.CATEGORIAS)}."
            )
        return self.buscar(termino, offset=offset)

    def buscar(self, query: str, offset: int = 0) -> list[Noticia]:
        params = {
            "offset": offset,
            "search": query,
            "intervalo": "",
            "orden": "ultimas",
            "t": int(time.time()),
        }
        return self._parse_lista(self._get_json(self.BUSCAR_URL, params))


# ---------------------------------------------------------------------------
# Historial de conversación
# ---------------------------------------------------------------------------
class ConversationHistory:
    """Gestiona los mensajes de una conversación y arma el prompt para el LLM."""

    SYSTEM_PROMPT = (
        "Eres un asistente conversacional integrado en un agregador de noticias "
        "chilenas. Respondes en español, de forma clara y concisa. Cuando el "
        "usuario adjunta noticias como contexto, basas tus respuestas en ellas y "
        "señalas si la información solicitada no aparece en el material entregado."
    )
    # Límites para no exceder el timeout de 10 s de Vercel.
    MAX_NOTICIAS_CONTEXTO = 5
    MAX_CHARS_POR_NOTICIA = 700

    def __init__(self) -> None:
        self._messages: list[dict[str, str]] = []

    @property
    def messages(self) -> list[dict[str, str]]:
        return list(self._messages)

    def add_user(self, content: str) -> None:
        self._messages.append({"role": "user", "content": content})

    def add_assistant(self, content: str) -> None:
        self._messages.append({"role": "assistant", "content": content})

    def clear(self) -> None:
        self._messages.clear()

    def load(self, historial: list[ChatMessage]) -> None:
        """Carga un historial previo (validado por Pydantic)."""
        for m in historial:
            role = "assistant" if m.role == "assistant" else "user"
            self._messages.append({"role": role, "content": m.content})

    def _bloque_contexto(self, noticias: list[Noticia]) -> str:
        partes: list[str] = []
        for i, n in enumerate(noticias[: self.MAX_NOTICIAS_CONTEXTO], start=1):
            cuerpo = n.contenido[: self.MAX_CHARS_POR_NOTICIA]
            partes.append(f"[{i}] {n.titulo}\n{cuerpo}\nFuente: {n.url}")
        return "\n\n".join(partes)

    def build_messages(self, contexto: list[Noticia] | None = None) -> list[dict[str, str]]:
        """Construye la lista de mensajes en formato OpenAI/OpenRouter."""
        system = self.SYSTEM_PROMPT
        if contexto:
            system += (
                "\n\nNOTICIAS SELECCIONADAS COMO CONTEXTO:\n"
                + self._bloque_contexto(contexto)
            )
        return [{"role": "system", "content": system}, *self._messages]


# ---------------------------------------------------------------------------
# Cliente de chat (OpenRouter)
# ---------------------------------------------------------------------------
class ChatClient:
    """Encapsula la comunicación con OpenRouter (API compatible con OpenAI)."""

    BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
    MODELS_URL = "https://openrouter.ai/api/v1/models"

    def __init__(
        self,
        api_key: str | None,
        client: httpx.Client,
        referer: str = "https://newshub.vercel.app",
        title: str = "NewsHub & AI Chat",
        timeout: float = 9.0,
    ) -> None:
        self._api_key: str | None = api_key
        self._client: httpx.Client = client
        self._referer: str = referer
        self._title: str = title
        self._timeout: float = timeout

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise ConfigurationError(
                "Falta la API key de OpenRouter. Configura OPENROUTER_API_KEY."
            )
        return {
            "Authorization": f"Bearer {self._api_key}",
            "HTTP-Referer": self._referer,
            "X-Title": self._title,
            "Content-Type": "application/json",
        }

    def listar_modelos(self, limite: int = 12) -> list[dict[str, str]]:
        """Lista modelos del tier gratuito disponibles ahora en OpenRouter.

        Devuelve ``[]`` si la llamada falla, para que la ruta pueda usar un
        listado de respaldo.
        """
        try:
            resp = self._client.get(self.MODELS_URL, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json().get("data", [])
        except (httpx.HTTPError, ValueError, AttributeError):
            return []
        modelos: list[dict[str, str]] = []
        for m in data:
            mid = str(m.get("id", ""))
            if mid.endswith(":free"):
                modelos.append({"id": mid, "nombre": str(m.get("name", mid))})
            if len(modelos) >= limite:
                break
        return modelos

    def complete(
        self,
        modelo: str,
        messages: list[dict[str, str]],
        max_tokens: int = 800,
        temperature: float = 0.7,
    ) -> str:
        """Envía la conversación y devuelve el texto de la respuesta del LLM."""
        payload: dict[str, Any] = {
            "model": modelo,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        try:
            resp = self._client.post(
                self.BASE_URL,
                headers=self._headers(),
                json=payload,
                timeout=self._timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as exc:
            detalle = ""
            try:
                detalle = exc.response.json().get("error", {}).get("message", "")
            except Exception:  # noqa: BLE001 - el detalle es best-effort
                detalle = exc.response.text[:200]
            raise ChatServiceError(
                f"OpenRouter respondió con error: {detalle or exc}",
                status_code=exc.response.status_code,
            ) from exc
        except httpx.HTTPError as exc:
            raise ChatServiceError(f"No se pudo contactar a OpenRouter: {exc}") from exc
        except ValueError as exc:
            raise ChatServiceError("Respuesta no válida (no JSON) de OpenRouter.") from exc

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ChatServiceError(
                "La respuesta de OpenRouter no tiene el formato esperado."
            ) from exc
