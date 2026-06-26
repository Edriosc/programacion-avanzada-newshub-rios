"""Inspecciona la respuesta cruda de BioBioChile para ver los nombres de campos.

Uso: con el entorno virtual activado, ejecutar  ->  python debug_api.py
"""
import json

import httpx

url = "https://www.biobiochile.cl/lista/api/get-todo-sin-robin"
params = {"offset": 0, "categorias": "group-nacional", "t": 1}

data = httpx.get(
    url, params=params, headers={"User-Agent": "NewsHub/1.0"}, timeout=15
).json()

if isinstance(data, list):
    items = data
elif isinstance(data, dict):
    items = next((v for v in data.values() if isinstance(v, list)), [])
else:
    items = []

print("Tipo de respuesta:", type(data).__name__)
print("Cantidad de items:", len(items))

if items:
    print("\n--- Claves del primer item ---")
    print(list(items[0].keys()))
    print("\n--- Primer item completo (recortado) ---")
    print(json.dumps(items[0], ensure_ascii=False, indent=2)[:2000])
else:
    print("\nNo se encontró una lista de items. Respuesta cruda (recortada):")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:2000])
