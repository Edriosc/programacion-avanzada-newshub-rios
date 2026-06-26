"""Descubre los slugs reales de categorías de BioBioChile.

Uso: con el entorno virtual activado  ->  python debug_categorias.py
"""
import json

import httpx

URL = "https://www.biobiochile.cl/lista/api/get-todo-sin-robin"
HEADERS = {"User-Agent": "NewsHub/1.0"}


def primer_item(slug: str):
    params = {"offset": 0, "categorias": slug, "t": 1}
    data = httpx.get(URL, params=params, headers=HEADERS, timeout=15).json()
    items = data if isinstance(data, list) else []
    return (len(items), items[0]["post_title"] if items else "—")


# 1) Campos de categoría del primer item nacional (revela los slugs reales)
data = httpx.get(
    URL, params={"offset": 0, "categorias": "group-nacional", "t": 1},
    headers=HEADERS, timeout=15,
).json()
item = data[0]
print("=== Campos de categoría del primer item NACIONAL ===")
for campo in ("post_categories", "post_category_primary",
              "post_category_secondary", "primary", "secondary"):
    print(f"{campo}: {json.dumps(item.get(campo), ensure_ascii=False)}")

# 2) Probar varios slugs candidatos y ver qué titular devuelve cada uno
print("\n=== Prueba de slugs candidatos (count, primer titular) ===")
candidatos = [
    "group-nacional",
    "group-deportes", "deportes", "group-deporte",
    "group-economia", "economia",
    "group-internacional", "internacional",
    "group-tendencias", "tendencias",
    "group-espectaculos", "espectaculos",
]
for slug in candidatos:
    try:
        n, titulo = primer_item(slug)
        print(f"{slug:24} -> {n:2}  {titulo[:60]}")
    except Exception as e:  # noqa: BLE001
        print(f"{slug:24} -> ERROR {e}")
