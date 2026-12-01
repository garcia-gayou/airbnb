"""Paso 2: extrae los datos de las páginas HTML guardadas y arma la base ciudad x mes.

Qué trae cada página de ciudad en AirROI:
  - Una TABLA con los últimos 12 meses: ingreso por anuncio, ocupación, precio por noche (ADR), RevPAR.
  - GRÁFICAS de 24 meses de esas mismas variables. Los valores no vienen escritos, pero cada
    gráfica es un SVG cuyos puntos son coordenadas. La coordenada vertical es una función lineal
    del valor, así que la calibramos con los 12 meses que sí están en la tabla (regresión lineal)
    y con ella recuperamos los 12 meses anteriores. El error de la calibración se reporta en
    data/processed/validacion_extraccion.csv (es del tamaño del redondeo de la tabla).

Entrada : data/raw/html/<fecha>/*.html   (de 01_descargar_paginas.py; por omisión la fecha más reciente)
          data/raw/mercados.csv
Salida  : data/processed/airroi_panel.csv              base final: ciudad x mes
          data/processed/validacion_extraccion.csv     error de calibración por ciudad y variable
          data/processed/mercados_mexico_top100.csv    lista de los 100 mercados de México (evidencia)

Uso: python scripts/02_extraer_datos.py [AAAA-MM-DD]
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
nombre_archivo = import_module("01_descargar_paginas").nombre_archivo

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data" / "processed"

# variable -> (texto que identifica su gráfica, columna en la tabla, unidad de redondeo)
VARIABLES = {
    "adr_mxn":           (r"Average nightly rate \(ADR\), by month,", "Avg. Nightly Rate", 1),
    "ocupacion_pct":     (r"Share of open nights booked, by month,", "Occupancy", 0.1),
    "ingreso_mxn":       (r"Average revenue per active listing, by month,", "Avg. Revenue", 1),
    "revpar_mxn":        (r"Revenue per open night \(RevPAR\), by month,", "RevPAR", 1),
}
MESES_EN = r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})"


def numero(texto):
    """'MX$1,224' -> 1224.0 ; '43.6%' -> 43.6"""
    return float(re.sub(r"[^\d.\-]", "", texto))


def leer_tabla(soup):
    for t in soup.find_all("table"):
        enc = [c.get_text(" ", strip=True) for c in t.find("tr").find_all(["th", "td"])]
        if enc and enc[0] == "Month" and "Avg. Nightly Rate" in enc:
            filas = []
            for tr in t.find_all("tr")[1:]:
                celdas = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                filas.append(dict(zip(enc, celdas)))
            df = pd.DataFrame(filas)
            df.index = pd.PeriodIndex(pd.to_datetime(df["Month"], format="%b %Y"), freq="M")
            return df
    raise ValueError("No se encontró la tabla mensual")


def leer_graficas(soup):
    """Devuelve {variable: Serie con la coordenada vertical de cada mes}."""
    out = {}
    for fig in soup.find_all("figure"):
        texto = re.sub(r"\s+", " ", fig.get_text(" "))
        for var, (patron, _, _) in VARIABLES.items():
            m = re.search(patron + r" " + MESES_EN + r" to " + MESES_EN, texto)
            if var in out or not m:
                continue
            svg = next(s for s in fig.find_all("svg") if s.get("viewbox", s.get("viewBox")) == "0 0 1000 1000")
            d = svg.find("path")["d"]
            assert set(re.findall(r"[A-Za-z]", d)) <= {"M", "L"}, "la gráfica usa curvas, no líneas"
            y = [float(v) for v in re.findall(r"[ML][-\d.]+,([-\d.]+)", d)]
            meses = pd.period_range(f"{m.group(1)} {m.group(2)}", f"{m.group(3)} {m.group(4)}", freq="M")
            assert len(meses) == len(y), f"{var}: {len(meses)} meses vs {len(y)} puntos"
            out[var] = pd.Series(y, index=meses)
    return out


def procesar_ciudad(ruta, info):
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    tabla, graficas = leer_tabla(soup), leer_graficas(soup)
    m = re.search(r"Active Airbnb listings\s*([\d,]+)", soup.get_text(" "))
    anuncios = int(m.group(1).replace(",", "")) if m else np.nan

    datos, valid = {}, []
    for var, (_, col, unidad) in VARIABLES.items():
        obs = tabla[col].map(numero)
        y = graficas[var]
        comun = obs.index.intersection(y.index)
        b, a = np.polyfit(y[comun].values, obs[comun].values, 1)        # valor = a + b * y
        ajustado = a + b * y
        error = (ajustado[comun] - obs[comun]).abs().max()
        valid.append(dict(ciudad=info.ciudad, variable=var, meses_tabla=len(comun), meses_grafica=len(y),
                          error_max=round(error, 3), unidad_redondeo=unidad,
                          valor_en_y_1000=round(a + b * 1000, 3)))   # debe ser ~0: el eje empieza en cero
        serie = (ajustado / unidad).round() * unidad                   # reconstruido, al redondeo de la tabla
        serie[comun] = obs[comun]                                      # donde hay tabla, se usa la tabla
        datos[var] = serie
    df = pd.DataFrame(datos)
    df["fuente"] = np.where(df.index.isin(tabla.index), "tabla", "grafica")
    df.index.name = "mes"
    df = df.reset_index()
    df.insert(0, "ciudad", info.ciudad)
    df.insert(1, "estado", info.estado)
    df.insert(2, "grupo", info.grupo)
    df["anuncios_activos"] = anuncios
    return df, valid


def lista_mexico(ruta):
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    for t in soup.find_all("table"):
        enc = [c.get_text(" ", strip=True) for c in t.find("tr").find_all(["th", "td"])]
        if "Listings" in enc and any("Market" in e for e in enc):
            filas = []
            for tr in t.find_all("tr")[1:]:
                c = tr.find_all(["th", "td"])
                a = c[1].find("a")
                filas.append(dict(posicion=int(c[0].get_text(strip=True)), mercado=a.get_text(" ", strip=True),
                                  url="https://www.airroi.com" + a["href"],
                                  ingreso_anual_mxn=numero(c[2].get_text()), ocupacion_pct=numero(c[3].get_text()),
                                  adr_mxn=numero(c[4].get_text()), anuncios=int(numero(c[-1].get_text()))))
            return pd.DataFrame(filas)
    raise ValueError("No se encontró la tabla de mercados")


def main():
    base = RAIZ / "data" / "raw" / "html"
    fecha = sys.argv[1] if len(sys.argv) > 1 else sorted(p.name for p in base.iterdir() if p.is_dir())[-1]
    carpeta = base / fecha
    mercados = pd.read_csv(RAIZ / "data" / "raw" / "mercados.csv")

    paneles, valids = [], []
    for info in mercados.itertuples():
        df, v = procesar_ciudad(carpeta / nombre_archivo(info.url), info)
        paneles.append(df)
        valids += v
    panel = pd.concat(paneles, ignore_index=True)
    panel["mes"] = panel["mes"].astype(str)
    panel["fecha_descarga"] = fecha
    panel = panel[["ciudad", "estado", "grupo", "mes", "adr_mxn", "ocupacion_pct", "ingreso_mxn", "revpar_mxn",
                   "anuncios_activos", "fuente", "fecha_descarga"]]

    SALIDA.mkdir(parents=True, exist_ok=True)
    panel.to_csv(SALIDA / "airroi_panel.csv", index=False, encoding="utf-8")
    valid = pd.DataFrame(valids)
    valid.to_csv(SALIDA / "validacion_extraccion.csv", index=False, encoding="utf-8")
    top = lista_mexico(carpeta / nombre_archivo("https://www.airroi.com/airbnb-data/mexico"))
    top.to_csv(SALIDA / "mercados_mexico_top100.csv", index=False, encoding="utf-8")

    print(f"Base: {len(panel)} filas = {panel.ciudad.nunique()} ciudades x {panel.mes.nunique()} meses "
          f"({panel.mes.min()} a {panel.mes.max()})")
    print("Error máximo de calibración por variable (debe ser menor que el redondeo de la tabla):")
    print(valid.groupby("variable")[["error_max", "unidad_redondeo"]].max().to_string())
    malos = valid[valid.error_max > valid.unidad_redondeo]
    if len(malos):
        print("\nADVERTENCIA: calibración con error mayor al redondeo:\n", malos.to_string())
    print(f"Lista de mercados de México: {len(top)} filas")


if __name__ == "__main__":
    main()
