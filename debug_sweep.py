"""Prueba combinaciones de parámetros del buscador de BioBioChile.

Uso: con el entorno virtual activado  ->  python debug_sweep.py
Busca la fila con total > 0.
"""
import httpx

H = {"User-Agent": "NewsHub/1.0"}
BUS = "https://www.biobiochile.cl/lista/api/buscador"
TERM = "chile"


def probar(label: str, params: dict) -> None:
    try:
        d = httpx.get(BUS, params=params, headers=H, timeout=15).json()
        total = d.get("total")
        eco = d.get("busqueda")
        iv = d.get("intervalo")
        print(f"{label:42} total={str(total):>5}  busqueda={eco!r}  intervalo={iv!r}")
    except Exception as e:  # noqa: BLE001
        print(f"{label:42} ERROR: {e}")


# Nombre del parámetro de búsqueda
probar("search=", {"offset": 0, "search": TERM, "intervalo": "", "orden": "ultimas", "t": 1})
probar("busqueda=", {"offset": 0, "busqueda": TERM, "intervalo": "", "orden": "ultimas", "t": 1})
probar("q=", {"offset": 0, "q": TERM, "intervalo": "", "orden": "ultimas", "t": 1})
probar("buscar=", {"offset": 0, "buscar": TERM, "intervalo": "", "orden": "ultimas", "t": 1})

# Variantes de 'orden'
probar("search + orden=relevancia", {"offset": 0, "search": TERM, "intervalo": "", "orden": "relevancia", "t": 1})
probar("search + orden=''", {"offset": 0, "search": TERM, "intervalo": "", "orden": "", "t": 1})

# Variantes de 'intervalo'
for iv in ["0", "7", "30", "365", "semana", "mes", "anio", "todo"]:
    probar(f"search + intervalo={iv}", {"offset": 0, "search": TERM, "intervalo": iv, "orden": "ultimas", "t": 1})

# Combinaciones mixtas
probar("busqueda + intervalo=365", {"offset": 0, "busqueda": TERM, "intervalo": "365", "orden": "ultimas", "t": 1})
probar("search sin 't'", {"offset": 0, "search": TERM, "intervalo": "", "orden": "ultimas"})
