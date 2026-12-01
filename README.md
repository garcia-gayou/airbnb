# El Mundial 2026 y los precios de hospedaje de estancia corta (Airbnb)

Data Challenge 2026-II · Equipo 4 · *Precios de hospedaje de estancia corta con aplicaciones*

**Pregunta:** ¿cuánto subió el precio por noche de Airbnb en las ciudades sede del Mundial 2026
(Ciudad de México, Guadalajara y Monterrey) por el torneo?
**Estrategia:** diferencia en diferencias mensual. Tratamiento: las 3 sedes. Control: las ciudades del
interior que usa Banxico como grupo de comparación.

> Este README se irá completando conforme avance el análisis.

## Datos

### Fuente
[AirROI](https://www.airroi.com), una empresa de analítica de rentas de corto plazo. AirROI recaba datos
públicos de Airbnb (anuncios, calendarios de disponibilidad y tarifas). A partir de ellos estima, para
cada mercado y mes, cuántas noches se reservaron y a qué precio. Publica una página gratuita por mercado:

- Lista de los 100 mercados más grandes de México: <https://www.airroi.com/airbnb-data/mexico>
- Página de cada ciudad, por ejemplo: <https://www.airroi.com/airbnb-data/mexico/jalisco/guadalajara>

Las 18 ciudades que usamos y sus ligas están en [`data/raw/mercados.csv`](data/raw/mercados.csv).

### Variables (unidad: ciudad × mes, octubre 2024 a septiembre 2026)
| Variable | Descripción |
|---|---|
| `adr_mxn` | **Precio promedio por noche reservada** (ADR, *average daily rate*), en pesos. Variable principal. |
| `ocupacion_pct` | Porcentaje de las noches disponibles que se reservaron. |
| `ingreso_mxn` | Ingreso mensual promedio por anuncio activo, en pesos. |
| `revpar_mxn` | Ingreso por noche disponible (= ADR × ocupación), en pesos. |
| `anuncios_activos` | Anuncios activos en el mercado (último año, un solo valor por ciudad). |
| `fuente` | `tabla` si el valor viene de la tabla de la página; `grafica` si se reconstruyó de la gráfica (ver abajo). |

AirROI calcula los promedios por anuncio, mes por mes, y reporta los montos en pesos convertidos desde
dólares con un tipo de cambio fijo de 17.5 MXN/USD.

### Ciudades
- **Sedes (tratamiento):** Ciudad de México, Guadalajara, Monterrey.
- **Control:** las 18 ciudades del interior del recuadro de Banxico sobre Airbnb y el Mundial
  ([Reporte sobre las Economías Regionales](https://www.banxico.org.mx/publicaciones-y-prensa/reportes-sobre-las-economias-regionales/recuadros/%7B9E318964-8333-596C-1812-4C14D34BB044%7D.pdf)),
  excepto 3 sin datos completos en AirROI: Culiacán y Zacatecas (solo 12 meses) y Toluca (sin página).
  Quedan 15: Aguascalientes, Campeche, Chihuahua, Ciudad Juárez, Colima, Hermosillo, León, Mérida,
  Morelia, Oaxaca, Puebla, Querétaro, San Luis Potosí, Tijuana y Tuxtla Gutiérrez.

### Cómo se obtuvieron
AirROI no ofrece un archivo para descargar, así que se guarda cada página web completa y luego se extraen
los datos de ella:

1. **Descarga** (`scripts/01_descargar_paginas.py`): guarda el HTML de la lista de mercados de México y de
   las 18 ciudades en `data/raw/html/<fecha de descarga>/`, sin modificarlo, junto con un `manifiesto.csv`
   (URL, hora, estatus y hash SHA-256 de cada página). La descarga corre en GitHub Actions
   (`.github/workflows/descargar_paginas.yml`), así que cualquiera puede repetirla desde la pestaña *Actions*.
2. **Extracción** (`scripts/02_extraer_datos.py`): lee los HTML y arma la base `data/processed/airroi_panel.csv`.
   - Los **últimos 12 meses** (oct-2025 a sep-2026) se toman de la **tabla** de cada página.
   - Los **12 meses anteriores** (oct-2024 a sep-2025) solo aparecen en las **gráficas**. Cada gráfica es una
     imagen vectorial (SVG) cuyos puntos son coordenadas, y la altura de cada punto es una función lineal del
     valor. Calibramos esa función con los 12 meses que sí están en la tabla (regresión lineal) y con ella
     recuperamos los meses anteriores. El error de la calibración se guarda en
     `data/processed/validacion_extraccion.csv` y es del tamaño del redondeo de la tabla (menos de 1 peso).

**Importante:** AirROI actualiza sus páginas cada mes y su ventana de 24 meses se recorre. Si se descargan
de nuevo, los meses disponibles cambian. Por eso el análisis usa los HTML guardados en este repositorio.

## Estructura del repositorio
```
├── README.md
├── requirements.txt                 paquetes de Python
├── .github/workflows/               descarga automática de las páginas (GitHub Actions)
├── data/
│   ├── raw/
│   │   ├── mercados.csv             las 18 ciudades: grupo (sede/control) y URL
│   │   └── html/<fecha>/            páginas de AirROI tal como se descargaron + manifiesto.csv
│   └── processed/
│       ├── airroi_panel.csv         BASE FINAL: ciudad × mes
│       ├── validacion_extraccion.csv
│       └── mercados_mexico_top100.csv   lista de los 100 mercados de México (evidencia de la fuente)
└── scripts/
    ├── 01_descargar_paginas.py
    └── 02_extraer_datos.py
```

## Cómo replicar
```bash
pip install -r requirements.txt
python scripts/02_extraer_datos.py      # usa los HTML guardados en data/raw/html/
```
Para volver a descargar las páginas: `python scripts/01_descargar_paginas.py`, o en GitHub
*Actions → Descargar páginas de AirROI → Run workflow*.
