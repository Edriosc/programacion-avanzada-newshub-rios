# NewsHub & AI Chat

Agregador de noticias con asistente conversacional. Consume la API pública de
**BioBioChile** y conversa con un LLM a través de **OpenRouter**. Backend en
**FastAPI** (orientado a objetos), frontend en **HTML + JavaScript vanilla +
Tailwind CSS (CDN)**, desplegado en **Vercel**.

> **URL del trabajo desplegado:** https://programacion-avanzada-newshub-rios.vercel.app

El presente repositorio constituye el entregable desarrollado para la Tarea 3 del curso
**EL-4203 Programación Avanzada**.

---

## Funcionalidades

- Feed de **últimas noticias** en tarjetas (título, fecha y extracto).
- Búsqueda de noticias por término con resultados paginados.
- Pestañas de **tema** (Deportes, Economía, Internacional, Tecnología, etc.).
- Paginación **Anterior / Siguiente** con indicador de página (en búsqueda y temas).
- **Checkbox** por noticia para enviarla como contexto al chat.
- Columna lateral de chat: selector de modelo, historial, input y botón de limpiar.
- Indicadores de carga: *skeleton* en el feed y *spinner* de "escribiendo" en el chat.
- Historial mantenido entre turnos; el contexto seleccionado se inyecta al prompt.
- Selector de modelos **dinámico**: se llena con los modelos gratuitos disponibles
  en OpenRouter en el momento (con una lista de respaldo si la consulta falla).

## Extensiones implementadas

1. **Endpoint de temas/categorías con polimorfismo** — `GET /api/noticias/{categoria}`,
   resuelto con la jerarquía `NewsSource` y el método polimórfico `fetch_categoria`.
2. **Resumen automático** — botón "Resumir selección" (`POST /api/resumen`) que envía
   las noticias seleccionadas al LLM con un prompt fijo de resumen estructurado.
3. **Exportación de la conversación a Markdown** — botón "Exportar .md".
4. **Tests unitarios con pytest** — 12 tests sobre las clases del backend
   (`tests/test_backend.py`).

---

## Estructura del proyecto

```
.
├── api/
│   ├── index.py        # SOLO rutas de FastAPI + cableado
│   ├── models.py       # Clase de dominio Noticia + schemas Pydantic
│   ├── services.py     # NewsSource (ABC) -> BioBioChileSource, ChatClient, ConversationHistory
│   ├── exceptions.py   # NewsHubError -> NewsAPIError, ChatServiceError, ConfigurationError
│   └── frontend.py     # HTML del frontend incrustado (respaldo para Vercel)
├── public/
│   └── index.html      # Frontend (HTML + JS vanilla + Tailwind CDN)
├── tests/
│   ├── conftest.py
│   └── test_backend.py # 12 tests con httpx.MockTransport (sin red)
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
| GET | `/api/noticias/nacional?offset=` | Feed general de últimas noticias |
| GET | `/api/noticias/buscar?q=&offset=` | Búsqueda paginada |
| GET | `/api/noticias/{categoria}?offset=` | Temas (extensión, polimorfismo) |
| POST | `/api/chat` | Conversa con el LLM (mensaje, modelo, historial, contexto) |
| POST | `/api/resumen` | Resumen estructurado (extensión) |
| GET | `/api/modelos` | Modelos gratuitos disponibles (dinámico) |
| GET | `/api/health` | Estado y si OpenRouter está configurado |

Cada noticia retorna: `id`, `titulo`, `url`, `contenido`, `fecha`.

---

## Ejecución local

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

export OPENROUTER_API_KEY="sk-or-..."   # Windows PowerShell: $env:OPENROUTER_API_KEY="sk-or-..."
uvicorn api.index:app --reload
```

Abre <http://localhost:8000>. Las noticias funcionan sin API key; el chat y el
resumen requieren `OPENROUTER_API_KEY` en el entorno.

## Tests

```bash
pip install pytest httpx
pytest -q
```

## Despliegue en Vercel

1. Repositorio (privado) importado en Vercel; framework **Other**.
2. En **Settings → Environment Variables** se define `OPENROUTER_API_KEY`
   (nunca en el código). Tras agregarla se hace **Redeploy**.
3. `vercel.json` enruta todo a `api/index.py`.

> Verificación rápida del despliegue: `/.../api/health` debe devolver
> `{"ok": true, "openrouter_configurado": true}`.

---

## Modelos (tier gratuito de OpenRouter)

El dropdown se llena dinámicamente con los modelos `:free` disponibles en
OpenRouter (`/api/modelos` consulta la API de OpenRouter). Si esa consulta falla,
se usa una lista de respaldo en `api/index.py` (`MODELOS_DISPONIBLES`). Los slugs
`:free` rotan y algunos pueden quedar temporalmente sin proveedor.

> **Timeout de Vercel (10 s):** el contexto se limita a 5 noticias y ~700
> caracteres por noticia (`ConversationHistory`). Conviene elegir modelos
> pequeños/rápidos para el chat y evitar modelos de razonamiento lentos.

---

## Notas y limitaciones de la fuente (BioBioChile)

Estas son limitaciones de la API pública de BioBioChile, no del diseño:

- El endpoint de lista (`get-todo-sin-robin`) **ignora el parámetro de categoría
  y el offset**: siempre devuelve el mismo feed de últimas noticias. Por eso el
  feed principal es un visualizador genérico "Últimas noticias" sin paginación.
- Las **categorías/temas** se resuelven a través del **buscador** (que sí filtra
  y pagina con offset); por eso son, en la práctica, búsquedas por palabra clave.
- Los resultados del buscador vienen bajo la clave `notas` de la respuesta.
- El parseo de campos es tolerante (`post_title`, `post_URL`, `post_content`,
  `post_date_txt`, etc.) y limpia el HTML del contenido.

## Sincronización del frontend

El frontend vive en `public/index.html` (usado en local) y, de forma idéntica,
incrustado en `api/frontend.py` como respaldo que sirve Vercel. Si se edita el
HTML, hay que regenerar `api/frontend.py` desde `public/index.html`.

## Variables de entorno

- `OPENROUTER_API_KEY` — API key de OpenRouter (obligatoria para el chat).
- `.env` nunca se versiona; solo `.env.example`.
