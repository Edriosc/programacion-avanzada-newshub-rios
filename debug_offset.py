"""Verifica la paginación (offset) del buscador de BioBioChile.

Uso: con el entorno virtual activado  ->  python debug_offset.py
"""
import httpx

H = {"User-Agent": "NewsHub/1.0"}
BUS = "https://www.biobiochile.cl/lista/api/buscador"


def pagina(off: int):
    d = httpx.get(
        BUS,
        params={"offset": off, "search": "deportes", "intervalo": "", "orden": "ultimas", "t": 1},
        headers=H, timeout=15,
    ).json()
    notas = d.get("notas") or []
    primero = notas[0].get("post_title", "")[:50] if notas else "—"
    return d.get("total"), d.get("desde"), d.get("hasta"), len(notas), primero


print(f"{'offset':>6}  {'total':>6}  desde-hasta  {'notas':>5}  primer titular")
for off in (0, 10, 15, 20, 30):
    total, desde, hasta, n, titulo = pagina(off)
    print(f"{off:>6}  {str(total):>6}  {str(desde):>3}-{str(hasta):<3}      {n:>5}  {titulo}")
