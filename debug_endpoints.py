"""Inspecciona el buscador y el comportamiento del offset de BioBioChile.

Uso: con el entorno virtual activado  ->  python debug_endpoints.py
"""
import json

import httpx

H = {"User-Agent": "NewsHub/1.0"}
BUS = "https://www.biobiochile.cl/lista/api/buscador"
TODO = "https://www.biobiochile.cl/lista/api/get-todo-sin-robin"


def inspeccionar(label: str, url: str, params: dict, dump: bool = False) -> None:
    try:
        data = httpx.get(url, params=params, headers=H, timeout=15).json()
    except Exception as e:  # noqa: BLE001
        print(f"\n[{label}] ERROR: {e}")
        return

    if isinstance(data, list):
        shape, items = "list", data
    elif isinstance(data, dict):
        shape = "dict -> keys: " + str(list(data.keys()))
        items = next((v for v in data.values() if isinstance(v, list)), [])
    else:
        shape, items = type(data).__name__, []

    print(f"\n[{label}]")
    print(f"  shape: {shape}")
    print(f"  count: {len(items)}")
    if items and isinstance(items[0], dict):
        primero = items[0]
        print(f"  claves: {list(primero.keys())[:15]}")
        titulo = primero.get("post_title") or primero.get("title") or "??"
        print(f"  primer titular: {str(titulo)[:60]}")
        if dump:
            print("  primer item completo:")
            print(json.dumps(primero, ensure_ascii=False, indent=2)[:1500])


# 1) Buscador: ¿qué forma y campos devuelve?
inspeccionar("BUSCADOR search='chile'", BUS,
             {"offset": 0, "search": "chile", "intervalo": "", "orden": "ultimas", "t": 1},
             dump=True)
inspeccionar("BUSCADOR search='deportes'", BUS,
             {"offset": 0, "search": "deportes", "intervalo": "", "orden": "ultimas", "t": 1})

# 2) Offset en el feed general: ¿cambian las noticias al avanzar?
inspeccionar("TODO offset=0", TODO, {"offset": 0, "categorias": "group-nacional", "t": 1})
inspeccionar("TODO offset=20", TODO, {"offset": 20, "categorias": "group-nacional", "t": 1})
inspeccionar("TODO offset=40", TODO, {"offset": 40, "categorias": "group-nacional", "t": 1})
