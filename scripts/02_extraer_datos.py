"""Paso 2: extrae el precio por noche de las páginas HTML guardadas y arma la base ciudad x mes.

Qué trae cada página de ciudad en AirROI:
  - Una TABLA con los últimos 12 meses (oct-2025 a sep-2026), que incluye el precio promedio por
    noche reservada (ADR).
  - Una GRÁFICA del ADR de 24 meses (oct-2024 a sep-2026). Los valores no vienen escritos con
    precisión, pero la gráfica es un SVG: su línea es una lista de coordenadas dentro del HTML, y
    la altura de cada punto es una función lineal del precio. Calibramos esa función con los 12
    meses que sí están en la tabla (regresión lineal) y con ella recuperamos los 12 meses anteriores.
    El error de la calibración se guarda en data/processed/validacion_extraccion.csv (menos de 1 peso).

Entrada : data/raw/html/<fecha>/*.html   (de 01_descargar_paginas.py; por omisión la fecha más reciente)
          data/raw/mercados.csv
Salida  : data/processed/airroi_panel.csv            base final: ciudad x mes
          data/processed/validacion_extraccion.csv   error de la calibración por ciudad

Uso: python scripts/02_extraer_datos.py [AAAA-MM-DD]
"""
import re
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
nombre_archivo = import_module("01_descargar_paginas").nombre_archivo

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data" / "processed"
TITULO_GRAFICA = r"Average nightly rate \(ADR\), by month,"
MESES_EN = r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})"


def leer_tabla(soup):
    """Precio por noche de la tabla mensual: Serie indexada por mes."""
    for t in soup.find_all("table"):
        enc = [c.get_text(" ", strip=True) for c in t.find("tr").find_all(["th", "td"])]
        if enc and enc[0] == "Month" and "Avg. Nightly Rate" in enc:
            col = enc.index("Avg. Nightly Rate")
            meses, precios = [], []
            for tr in t.find_all("tr")[1:]:
                celdas = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                meses.append(pd.Period(pd.to_datetime(celdas[0], format="%b %Y"), freq="M"))
                precios.append(float(re.sub(r"[^\d.]", "", celdas[col])))   # 'MX$1,224' -> 1224
            return pd.Series(precios, index=meses)
    raise ValueError("No se encontró la tabla mensual")


def leer_grafica(soup):
    """Altura (coordenada vertical del SVG) de cada mes en la gráfica del precio por noche."""
    for fig in soup.find_all("figure"):
        texto = re.sub(r"\s+", " ", fig.get_text(" "))
        m = re.search(TITULO_GRAFICA + " " + MESES_EN + " to " + MESES_EN, texto)
        if not m:
            continue
        svg = next(s for s in fig.find_all("svg") if s.get("viewbox", s.get("viewBox")) == "0 0 1000 1000")
        d = svg.find("path")["d"]                       # 'M0,678.69L43.47,675.57L...'
        assert set(re.findall(r"[A-Za-z]", d)) <= {"M", "L"}, "la gráfica usa curvas, no líneas rectas"
        alturas = [float(v) for v in re.findall(r"[ML][-\d.]+,([-\d.]+)", d)]
        meses = pd.period_range(f"{m.group(1)} {m.group(2)}", f"{m.group(3)} {m.group(4)}", freq="M")
        assert len(meses) == len(alturas), f"{len(meses)} meses vs {len(alturas)} puntos"
        return pd.Series(alturas, index=meses)
    raise ValueError("No se encontró la gráfica del precio por noche")


def procesar_ciudad(ruta, info):
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    tabla, altura = leer_tabla(soup), leer_grafica(soup)
    comun = tabla.index.intersection(altura.index)
    b, a = np.polyfit(altura[comun].values, tabla[comun].values, 1)   # precio = a + b * altura
    reconstruido = a + b * altura
    error = (reconstruido[comun] - tabla[comun]).abs().max()
    precio = reconstruido.round()                                      # meses viejos: de la gráfica
    precio[comun] = tabla[comun]                                       # meses con tabla: de la tabla
    base = pd.DataFrame({"ciudad": info.ciudad, "estado": info.estado, "grupo": info.grupo,
                         "mes": precio.index.astype(str), "adr_mxn": precio.values.astype(int)})
    valid = dict(ciudad=info.ciudad, meses_tabla=len(comun), meses_grafica=len(altura),
                 error_max_mxn=round(error, 2))
    return base, valid


def main():
    base_html = RAIZ / "data" / "raw" / "html"
    fecha = sys.argv[1] if len(sys.argv) > 1 else sorted(p.name for p in base_html.iterdir() if p.is_dir())[-1]
    carpeta = base_html / fecha
    mercados = pd.read_csv(RAIZ / "data" / "raw" / "mercados.csv")

    bases, valids = [], []
    for info in mercados.itertuples():
        b, v = procesar_ciudad(carpeta / nombre_archivo(info.url), info)
        bases.append(b)
        valids.append(v)
    panel = pd.concat(bases, ignore_index=True)
    valid = pd.DataFrame(valids)

    SALIDA.mkdir(parents=True, exist_ok=True)
    panel.to_csv(SALIDA / "airroi_panel.csv", index=False, encoding="utf-8")
    valid.to_csv(SALIDA / "validacion_extraccion.csv", index=False, encoding="utf-8")

    print(f"Páginas de {fecha}: {panel.ciudad.nunique()} ciudades x {panel.mes.nunique()} meses "
          f"({panel.mes.min()} a {panel.mes.max()}) = {len(panel)} filas")
    print(f"Error máximo de la reconstrucción: {valid.error_max_mxn.max():.2f} pesos")
    if valid.error_max_mxn.max() >= 1:
        print("ADVERTENCIA: la calibración tiene un error de 1 peso o más; revisar la página.")


if __name__ == "__main__":
    main()
