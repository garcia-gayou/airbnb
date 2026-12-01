"""Paso 1: descarga las páginas públicas de AirROI y las guarda tal cual (HTML).

Descarga:
  - la lista de los 100 mercados de Airbnb más grandes de México
    (https://www.airroi.com/airbnb-data/mexico), como evidencia de dónde salen las ciudades;
  - la página de cada ciudad listada en data/raw/mercados.csv (3 sedes + 15 controles).

Salida:
  data/raw/html/AAAA-MM-DD/*.html          una página por archivo, sin modificar
  data/raw/html/AAAA-MM-DD/manifiesto.csv  URL, archivo, hora de descarga, estatus, tamaño y hash SHA-256

Uso (desde la raíz del repositorio):
  python scripts/01_descargar_paginas.py

Importante: AirROI actualiza sus páginas cada mes y su ventana de 24 meses se recorre.
Por eso el análisis usa los HTML guardados en el repositorio y no vuelve a descargar.
"""
import csv
import hashlib
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import requests

RAIZ = Path(__file__).resolve().parents[1]
LISTA_MEXICO = "https://www.airroi.com/airbnb-data/mexico"
HEADERS = {"User-Agent": "Mozilla/5.0 (proyecto academico ITAM; datos publicos de AirROI)",
           "Accept-Language": "en-US,en;q=0.9"}


def nombre_archivo(url: str) -> str:
    """'.../mexico/nuevo-león/monterrey' -> 'nuevo-leon__monterrey.html' (sin acentos)."""
    ruta = urlsplit(url).path.replace("/airbnb-data/", "").strip("/")
    ruta = unicodedata.normalize("NFKD", ruta).encode("ascii", "ignore").decode()
    partes = ruta.split("/")
    return ("__".join(partes[1:]) if len(partes) > 1 else partes[0] + "_lista_mercados") + ".html"


def url_segura(url: str) -> str:
    """Codifica los acentos de la ruta (ñ, é, ...) para la petición HTTP."""
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, quote(p.path), p.query, p.fragment))


def main():
    fecha = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    destino = RAIZ / "data" / "raw" / "html" / fecha
    destino.mkdir(parents=True, exist_ok=True)

    with open(RAIZ / "data" / "raw" / "mercados.csv", encoding="utf-8") as f:
        urls = [LISTA_MEXICO] + [r["url"] for r in csv.DictReader(f)]

    filas, errores = [], 0
    for url in urls:
        archivo = nombre_archivo(url)
        r = requests.get(url_segura(url), headers=HEADERS, timeout=60)
        ok = r.status_code == 200 and "<table" in r.text
        if ok:
            (destino / archivo).write_bytes(r.content)
        else:
            errores += 1
        filas.append(dict(url=url, archivo=archivo, descargado_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          estatus_http=r.status_code, bytes=len(r.content),
                          sha256=hashlib.sha256(r.content).hexdigest() if ok else ""))
        print(f"{r.status_code}  {len(r.content):>8,} bytes  {archivo}")
        time.sleep(2)  # una petición cada 2 segundos, para no saturar el sitio

    with open(destino / "manifiesto.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=filas[0].keys())
        w.writeheader()
        w.writerows(filas)
    print(f"\n{len(urls) - errores} de {len(urls)} páginas guardadas en {destino.relative_to(RAIZ)}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
