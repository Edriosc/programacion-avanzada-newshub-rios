"""NewsHub & AI Chat — Punto de entrada de FastAPI.

Este archivo contiene EXCLUSIVAMENTE las rutas y el cableado de la aplicación.
Toda la lógica vive en módulos aparte: ``models.py``, ``services.py`` y
``exceptions.py``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Permite importar los módulos hermanos tanto en local (uvicorn api.index:app)
# como en el entorno serverless de Vercel.
sys.path.insert(0, os.path.dirname(__file__))

import httpx  # noqa: E402
from fastapi import FastAPI, Query, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse  # noqa: E402

from exceptions import ChatServiceError, ConfigurationError, NewsAPIError  # noqa: E402
from frontend import HTML  # noqa: E402  (respaldo del frontend incrustado)
from models import (  # noqa: E402
    ChatRequest,
    ChatResponse,
    Noticia,
    NoticiasResponse,
    ResumenRequest,
    ResumenResponse,
    noticia_to_schema,
)
from services import (  # noqa: E402
    BioBioChileSource,
    ChatClient,
    ConversationHistory,
)

app = FastAPI(title="NewsHub & AI Chat", version="1.0.0")

# --- Dependencias / configuración ------------------------------------------
_http_client = httpx.Client(headers={"User-Agent": "NewsHub/1.0"})
_news_source = BioBioChileSource(_http_client)
_chat_client = ChatClient(
    api_key=os.environ.get("OPENROUTER_API_KEY"),
    client=_http_client,
    referer=os.environ.get("APP_URL", "https://newshub.vercel.app"),
)

# Listado de respaldo (solo se usa si la consulta dinámica a OpenRouter falla).
# Los slugs ":free" rotan; verifícalos en https://openrouter.ai/models
MODELOS_DISPONIBLES: list[dict[str, str]] = [
    {"id": "meta-llama/llama-3.3-70b-instruct:free", "nombre": "Llama 3.3 70B (free)"},
    {"id": "deepseek/deepseek-chat-v3-0324:free", "nombre": "DeepSeek V3 (free)"},
    {"id": "qwen/qwen-2.5-72b-instruct:free", "nombre": "Qwen 2.5 72B (free)"},
    {"id": "google/gemma-3-12b-it:free", "nombre": "Gemma 3 12B (free)"},
]

def _find_frontend() -> Path | None:
    """Busca public/index.html en las ubicaciones posibles (local y Vercel)."""
    candidatos = [
        Path(__file__).resolve().parent.parent / "public" / "index.html",
        Path(__file__).resolve().parent / "public" / "index.html",
        Path.cwd() / "public" / "index.html",
        Path("/var/task/public/index.html"),
    ]
    for c in candidatos:
        if c.exists():
            return c
    base = Path(__file__).resolve().parent
    for _ in range(5):
        cand = base / "public" / "index.html"
        if cand.exists():
            return cand
        base = base.parent
    return None


# --- Manejadores de errores -------------------------------------------------
@app.exception_handler(NewsAPIError)
async def _news_error_handler(_: Request, exc: NewsAPIError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code or 502, content={"detail": str(exc)})


@app.exception_handler(ChatServiceError)
async def _chat_error_handler(_: Request, exc: ChatServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code or 502, content={"detail": str(exc)})


@app.exception_handler(ConfigurationError)
async def _config_error_handler(_: Request, exc: ConfigurationError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(exc)})


# --- Rutas de noticias ------------------------------------------------------
@app.get("/api/noticias/nacional", response_model=NoticiasResponse)
def noticias_nacional(offset: int = Query(0, ge=0)) -> NoticiasResponse:
    noticias = _news_source.fetch_nacional(offset=offset)
    return NoticiasResponse(
        offset=offset,
        count=len(noticias),
        resultados=[noticia_to_schema(n) for n in noticias],
    )


@app.get("/api/noticias/buscar", response_model=NoticiasResponse)
def noticias_buscar(
    q: str = Query(..., min_length=1),
    offset: int = Query(0, ge=0),
) -> NoticiasResponse:
    noticias = _news_source.buscar(q, offset=offset)
    return NoticiasResponse(
        offset=offset,
        count=len(noticias),
        resultados=[noticia_to_schema(n) for n in noticias],
    )


@app.get("/api/noticias/{categoria}", response_model=NoticiasResponse)
def noticias_categoria(categoria: str, offset: int = Query(0, ge=0)) -> NoticiasResponse:
    """EXTENSIÓN: consulta otras categorías mediante polimorfismo de NewsSource."""
    noticias = _news_source.fetch_categoria(categoria, offset=offset)
    return NoticiasResponse(
        offset=offset,
        count=len(noticias),
        resultados=[noticia_to_schema(n) for n in noticias],
    )


# --- Rutas de chat ----------------------------------------------------------
@app.get("/api/modelos")
def modelos() -> dict[str, list[dict[str, str]]]:
    disponibles = _chat_client.listar_modelos()
    return {"modelos": disponibles or MODELOS_DISPONIBLES}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    history = ConversationHistory()
    history.load(req.historial)
    history.add_user(req.mensaje)

    contexto = [
        Noticia(n.id, n.titulo, n.url, n.contenido, n.fecha) for n in req.contexto
    ]
    messages = history.build_messages(contexto=contexto)
    respuesta = _chat_client.complete(req.modelo, messages)
    return ChatResponse(respuesta=respuesta, modelo=req.modelo)


@app.post("/api/resumen", response_model=ResumenResponse)
def resumen(req: ResumenRequest) -> ResumenResponse:
    """EXTENSIÓN: resumen automático estructurado de las noticias seleccionadas."""
    contexto = [
        Noticia(n.id, n.titulo, n.url, n.contenido, n.fecha) for n in req.noticias
    ]
    history = ConversationHistory()
    history.add_user(
        "Genera un resumen estructurado de las noticias entregadas. Usa este formato:\n"
        "1. Titular general (una frase).\n"
        "2. Puntos clave (3 a 5 viñetas).\n"
        "3. Contexto o implicancias (2 a 3 líneas).\n"
        "Responde solo con el resumen, en español."
    )
    messages = history.build_messages(contexto=contexto)
    texto = _chat_client.complete(req.modelo, messages, max_tokens=600, temperature=0.3)
    return ResumenResponse(resumen=texto, modelo=req.modelo)


# --- Frontend ---------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    frontend = _find_frontend()
    if frontend is not None:
        return HTMLResponse(frontend.read_text(encoding="utf-8"))
    return HTMLResponse(HTML)  # respaldo incrustado (p. ej. en Vercel)


@app.get("/api/health")
def health() -> dict[str, bool]:
    return {"ok": True, "openrouter_configurado": bool(os.environ.get("OPENROUTER_API_KEY"))}
