# El Mundial 2026 y los precios de hospedaje de estancia corta (Airbnb)

Data Challenge 2026-II · Equipo 4 · *Precios de hospedaje de estancia corta con aplicaciones*

**Pregunta:** ¿cuánto subió el precio por noche de Airbnb en las ciudades sede del Mundial 2026
(Ciudad de México, Guadalajara y Monterrey) por el torneo?
**Estrategia:** diferencia en diferencias mensual. Tratamiento: las 3 sedes. Control: las ciudades del
interior que usa Banxico como grupo de comparación.

**Reporte:** [`reporte/DataChallenge_Equipo4.pdf`](reporte/DataChallenge_Equipo4.pdf) ·
**Análisis:** [`notebooks/datachallenge.ipynb`](notebooks/datachallenge.ipynb)

## Datos

### Fuente
[AirROI](https://www.airroi.com), una empresa de analítica de rentas de corto plazo. AirROI recaba datos
públicos de Airbnb (anuncios, calendarios de disponibilidad y tarifas). A partir de ellos estima, para
cada mercado y mes, cuántas noches se reservaron y a qué precio. Publica una página gratuita por mercado,
por ejemplo: <https://www.airroi.com/airbnb-data/mexico/jalisco/guadalajara>

Las 18 ciudades que usamos y sus ligas están en [`data/raw/mercados.csv`](data/raw/mercados.csv).

### Base final: `data/processed/airroi_panel.csv`
18 ciudades × 24 meses (octubre 2024 a septiembre 2026) = 432 filas.

| Columna | Descripción |
|---|---|
| `ciudad` | Nombre de la ciudad. |
| `estado` | Entidad federativa. |
| `grupo` | `sede` (Ciudad de México, Guadalajara, Monterrey) o `control`. |
| `mes` | Año y mes, formato `AAAA-MM`. |
| `adr_mxn` | **Precio promedio por noche reservada** en Airbnb (ADR, *average daily rate*), en pesos. |

AirROI calcula el promedio por anuncio, mes por mes, y reporta los montos en pesos convertidos desde
dólares con un tipo de cambio fijo de 17.5 MXN/USD. Los meses de oct-2025 a sep-2026 vienen de la tabla
de cada página; los de oct-2024 a sep-2025 se reconstruyen de la gráfica (ver *Cómo se obtuvieron*).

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

1. **Descarga** (`scripts/01_descargar_paginas.py`): guarda el HTML de las 18 ciudades en
   `data/raw/html/<fecha de descarga>/`, sin modificarlo, junto con un `manifiesto.csv` (URL, hora, estatus y hash SHA-256 de cada
   página). Las páginas de este repositorio se descargaron el 2 de diciembre de 2026. La descarga corre en
   GitHub Actions (`.github/workflows/descargar_paginas.yml`), así que cualquiera puede repetirla desde la pestaña *Actions*.
2. **Extracción** (`scripts/02_extraer_datos.py`): lee los HTML y arma la base `data/processed/airroi_panel.csv`.
   - Los **últimos 12 meses** (oct-2025 a sep-2026) se toman de la **tabla** de cada página.
   - Los **12 meses anteriores** (oct-2024 a sep-2025) solo aparecen en la **gráfica** del precio por noche.
     La gráfica es una imagen vectorial (SVG): su línea es una lista de coordenadas escrita en el HTML, y la
     altura de cada punto es una función lineal del precio. Calibramos esa función con los 12 meses que sí están en la tabla (regresión lineal) y con ella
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
│   │   └── html/2026-12-02/         páginas de AirROI tal como se descargaron + manifiesto.csv
│   └── processed/
│       ├── airroi_panel.csv         BASE FINAL: ciudad × mes
│       └── validacion_extraccion.csv    error de la reconstrucción de los meses de la gráfica, por ciudad
├── scripts/
│   ├── 01_descargar_paginas.py      descarga de las páginas
│   └── 02_extraer_datos.py          extracción de la base
├── notebooks/
│   └── datachallenge.ipynb          análisis: DiD, supuestos, robustez y gráficas del reporte
└── reporte/
    └── DataChallenge_Equipo4.pdf    reporte final (5 páginas)
```

## Cómo replicar
Todos los comandos se corren **desde la carpeta del repositorio** (después de `cd airbnb`):
```bash
git clone https://github.com/garcia-gayou/airbnb
cd airbnb
pip install -r requirements.txt
python scripts/02_extraer_datos.py                # 1) arma la base a partir de los HTML guardados
jupyter notebook notebooks/datachallenge.ipynb    # 2) abre el análisis; correrlo de arriba a abajo
```
En Mac o Linux puede ser necesario escribir `python3` y `pip3` en lugar de `python` y `pip`.
El paso 1 reproduce exactamente `data/processed/airroi_panel.csv`; el notebook lee esa base y genera
todas las tablas y gráficas del reporte.

**Sin instalar nada:** en Google Colab, *Archivo → Abrir notebook → GitHub*, buscar `garcia-gayou/airbnb`
y abrir `notebooks/datachallenge.ipynb`. Su primera celda clona el repositorio y lee la base.

Para volver a descargar las páginas: `python scripts/01_descargar_paginas.py`, o en GitHub
*Actions → Descargar páginas de AirROI → Run workflow*.
