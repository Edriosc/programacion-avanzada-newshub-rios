"""Vuelca la respuesta completa del buscador de BioBioChile.

Uso: con el entorno virtual activado  ->  python debug_buscador.py
"""
import json

import httpx

data = httpx.get(
    "https://www.biobiochile.cl/lista/api/buscador",
    params={"offset": 0, "search": "chile", "intervalo": "", "orden": "ultimas", "t": 1},
    headers={"User-Agent": "NewsHub/1.0"},
    timeout=15,
).json()

print("total:", data.get("total"))
print("desde:", data.get("desde"), " hasta:", data.get("hasta"))

notas = data.get("notas")
print("\ntipo de 'notas':", type(notas).__name__)

if isinstance(notas, dict):
    print("claves de 'notas':", list(notas.keys())[:10])
    primera = next(iter(notas.values()), None)
    print("tipo del primer valor:", type(primera).__name__)
    print("\n--- primer valor (recortado) ---")
    print(json.dumps(primera, ensure_ascii=False, indent=2)[:1500])
elif isinstance(notas, list):
    print("largo:", len(notas))
    if notas:
        print("claves del primer item:", list(notas[0].keys())[:15])
        print("\n--- primer item (recortado) ---")
        print(json.dumps(notas[0], ensure_ascii=False, indent=2)[:1500])
else:
    print("valor:", repr(notas))
    print("\n--- respuesta completa (recortada) ---")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:2000])
