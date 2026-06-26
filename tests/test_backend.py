"""Tests unitarios de las clases del backend (extensión: pytest, >= 5 tests).

Se usa ``httpx.MockTransport`` para simular las respuestas HTTP externas,
de modo que los tests no dependen de la red.
"""
import httpx
import pytest

from exceptions import ChatServiceError, ConfigurationError, NewsAPIError
from models import ChatMessage, Noticia
from services import BioBioChileSource, ChatClient, ConversationHistory


# --------------------------- Noticia ---------------------------------------
def test_noticia_encapsulamiento_y_dunders():
    a = Noticia("1", "  Titular  ", "http://x", "Cuerpo largo de la noticia", "2026-01-01")
    b = Noticia("1", "Otro título", "http://y", "Otro cuerpo", "2026-02-02")
    c = Noticia("2", "Tercero", "http://z", "Tercer cuerpo", "2026-03-03")

    assert a.titulo == "Titular"          # se hace strip
    assert a == b                          # __eq__ por id
    assert a != c
    assert hash(a) == hash(b)              # __hash__ coherente con __eq__
    assert "Titular" in str(a)             # __str__
    assert "Noticia(" in repr(a)           # __repr__


def test_noticia_extracto_y_to_dict():
    n = Noticia("9", "T", "http://u", "palabra " * 100, "2026-01-01")
    assert n.extracto(50).endswith("…")
    assert len(n.extracto(50)) <= 51
    d = n.to_dict()
    assert set(d) == {"id", "titulo", "url", "contenido", "fecha"}


# --------------------------- BioBioChileSource -----------------------------
def _source_con_respuesta(payload):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return BioBioChileSource(client)


def test_fetch_nacional_parsea_y_limita():
    items = [
        {"post_id": i, "title": f"Noticia {i}", "url": f"http://n/{i}",
         "excerpt": "texto", "date": "2026-01-01"}
        for i in range(30)
    ]
    src = _source_con_respuesta({"data": items})
    noticias = src.fetch_nacional()
    assert len(noticias) == BioBioChileSource.MAX_RESULTADOS  # recorta a 15
    assert isinstance(noticias[0], Noticia)
    assert noticias[0].titulo == "Noticia 0"


def test_categoria_no_soportada_lanza_error():
    src = _source_con_respuesta({"data": []})
    with pytest.raises(NewsAPIError):
        src.fetch_categoria("categoria-inexistente")


def test_error_http_se_traduce_a_newsapierror():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    src = BioBioChileSource(client)
    with pytest.raises(NewsAPIError) as exc:
        src.fetch_nacional()
    assert exc.value.status_code == 500


# --------------------------- ConversationHistory ---------------------------
def test_historial_agrega_carga_y_limpia():
    h = ConversationHistory()
    h.load([ChatMessage(role="user", content="hola"),
            ChatMessage(role="assistant", content="qué tal")])
    h.add_user("nueva pregunta")
    assert len(h.messages) == 3
    h.clear()
    assert h.messages == []


def test_build_messages_incluye_system_y_contexto():
    h = ConversationHistory()
    h.add_user("¿De qué trata?")
    noticia = Noticia("1", "Inflación sube", "http://x", "Detalle económico", "2026-01-01")
    msgs = h.build_messages(contexto=[noticia])
    assert msgs[0]["role"] == "system"
    assert "Inflación sube" in msgs[0]["content"]   # el contexto se inyecta
    assert msgs[-1]["content"] == "¿De qué trata?"


# --------------------------- ChatClient ------------------------------------
def test_chatclient_sin_apikey_lanza_configuration_error():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    cc = ChatClient(api_key=None, client=client)
    with pytest.raises(ConfigurationError):
        cc.complete("modelo", [{"role": "user", "content": "hola"}])


def test_chatclient_complete_devuelve_texto():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "respuesta del modelo"}}]
        })

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cc = ChatClient(api_key="sk-test", client=client)
    out = cc.complete("modelo", [{"role": "user", "content": "hola"}])
    assert out == "respuesta del modelo"


def test_chatclient_error_de_openrouter():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate limit"}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cc = ChatClient(api_key="sk-test", client=client)
    with pytest.raises(ChatServiceError) as exc:
        cc.complete("modelo", [{"role": "user", "content": "hola"}])
    assert exc.value.status_code == 429
