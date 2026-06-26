# NewsHub & AI Chat

Agregador de noticias con asistente conversacional. Consume la API pública de
**BioBioChile** y conversa con un LLM a través de **OpenRouter**. Backend en
**FastAPI** (orientado a objetos), frontend en **HTML + JavaScript vanilla +
Tailwind CSS (CDN)**, desplegable en **Vercel**.

> **URL del trabajo desplegado:** `https://TU-PROYECTO.vercel.app`
> _(reemplazar por la URL real tras desplegar en Vercel)_

---

## Funcionalidades

- Feed de noticias nacionales en tarjetas (título, fecha y extracto).
- Búsqueda de noticias por término con resultados paginados.
- Paginación **Anterior / Siguiente** con indicador de página.
- **Checkbox** por noticia para enviarla como contexto al chat.
- Columna lateral de chat: selector de modelo, historial, input y botón de limpiar.
- Indicadores de carga: *skeleton* en el feed y *spinner* de "escribiendo" en el chat.
- Historial mantenido entre turnos; el contexto seleccionado se inyecta al prompt.

## Extensiones implementadas

Se implementaron **cuatro** extensiones (mínimo exigido: 2):

1. **Endpoint de categorías con polimorfismo** — `GET /api/noticias/{categoria}`
   (deportes, economía, internacional, tendencias, espectáculos). Resuelto con la
   jerarquía `NewsSource` y el método polimórfico `fetch_categoria`.
2. **Resumen automático** — botón "Resumir selección" (`POST /api/resumen`) que envía
   las noticias seleccionadas al LLM con un prompt fijo de resumen estructurado.
3. **Exportación de la conversación a Markdown** — botón "Exportar .md" que descarga
   el historial del chat.
4. **Tests unitarios con pytest** — 10 tests sobre las clases del backend
   (`tests/test_backend.py`).

---

## Estructura del proyecto

```
.
├── api/
│   ├── index.py        # SOLO rutas de FastAPI + cableado
│   ├── models.py       # Clase de dominio Noticia + schemas Pydantic
│   ├── services.py     # NewsSource (ABC) -> BioBioChileSource, ChatClient, ConversationHistory
│   └── exceptions.py   # NewsHubError -> NewsAPIError, ChatServiceError, ConfigurationError
├── public/
│   └── index.html      # Frontend (HTML + JS vanilla + Tailwind CDN)
├── tests/
│   ├── conftest.py
│   └── test_backend.py # 10 tests con httpx.MockTransport (sin red)
├── requirements.txt
├── vercel.json
├── .gitignore
├── .env.example
└── README.md
```

## Diseño orientado a objetos (Parte 3)

| Requisito | Implementación |
|---|---|
| Jerarquía con herencia | `NewsSource` (ABC) → `BioBioChileSource` (extensible a otras fuentes) |
| Clase Noticia con encapsulamiento + dunder | `Noticia` (atributos privados, propiedades, `__str__`, `__repr__`, `__eq__`, `__hash__`) |
| Cliente de chat separado de las rutas | `ChatClient` (en `services.py`) |
| Gestión del historial | `ConversationHistory` (agregar, limpiar, cargar, `build_messages`) |
| Excepciones personalizadas | `NewsHubError` base → `NewsAPIError`, `ChatServiceError`, `ConfigurationError` |
| Type hints | En todos los métodos y atributos públicos |
| Separación en módulos | `index.py` solo rutas; clases en `models/services/exceptions` |
| Polimorfismo | `fetch_categoria` despachado por la subclase concreta |

---

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/noticias/nacional?offset=` | Hasta 15 noticias nacionales |
| GET | `/api/noticias/buscar?q=&offset=` | Búsqueda paginada |
| GET | `/api/noticias/{categoria}?offset=` | Categorías (extensión, polimorfismo) |
| POST | `/api/chat` | Conversa con el LLM (mensaje, modelo, historial, contexto) |
| POST | `/api/resumen` | Resumen estructurado (extensión) |
| GET | `/api/modelos` | Modelos disponibles para el dropdown |
| GET | `/api/health` | Estado y si OpenRouter está configurado |

Cada noticia retorna: `id`, `titulo`, `url`, `contenido`, `fecha`.

---

## Ejecución local

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # y completa OPENROUTER_API_KEY
export OPENROUTER_API_KEY="sk-or-..."   # o usa python-dotenv / variables del sistema

uvicorn api.index:app --reload
```

Abre <http://localhost:8000>.

> Las noticias funcionan sin API key. El chat y el resumen requieren
> `OPENROUTER_API_KEY` definida en el entorno.

## Tests

```bash
pip install pytest httpx
pytest -q
```

## Despliegue en Vercel

1. Sube el repositorio a GitHub (privado) e impórtalo en Vercel.
2. En **Project → Settings → Environment Variables** define
   `OPENROUTER_API_KEY` (y opcionalmente `APP_URL`). **Nunca** la pongas en el código.
3. Deploy. `vercel.json` enruta todo a `api/index.py` e incluye `public/`.

---

## Modelos (tier gratuito de OpenRouter)

El dropdown ofrece modelos `:free`. **Estos slugs rotan**, así que verifica los
vigentes en <https://openrouter.ai/models> (filtro `:free`) y ajústalos en
`MODELOS_DISPONIBLES` dentro de `api/index.py` si alguno deja de estar disponible.
Por defecto se incluyen Gemini 2.0 Flash, Llama 3.3 70B, DeepSeek V3 y Qwen 2.5 72B.

> **Timeout de Vercel (10 s):** se limita el contexto a 5 noticias y ~700
> caracteres por noticia (ver `ConversationHistory`). Prefiere modelos pequeños
> y rápidos para el chat.

---

## Notas

- `.env` nunca se versiona; solo `.env.example`.
- El parseo de BioBioChile es tolerante a variaciones del esquema JSON; si la API
  cambia los nombres de campos, ajusta las tuplas `_CAMPOS_*` en `services.py`.
