# Catálogo Federado de Datos Bolivia (`datosbolivia.github.io`)

Índice temático de los **27 nodos federados** publicados en `https://datosbolivia.github.io/llms.txt` (snapshot verificado el 2026-11-28). Ejecuta siempre `datamesh_discover_catalogs()` o `python3 scripts/datosbolivia_cli.py catalog` para obtener incorporaciones y esquemas actualizados.

---

## 1. Demografía, Censos, Salud y Sociedad

| Slug / Nodo | Título y Fuente | Recursos Principales |
| :--- | :--- | :--- |
| `censo-2024` | Censo de Población y Vivienda Bolivia 2024 (INE) | `preresultados`, `personas`, `vivienda`, `emigracion`, `mortalidad` |
| `elecciones-bolivia` | Atlas Electoral y Elecciones Generales de Bolivia (1979–2025) | `elecciones_generales_2020` |
| `snis` | Estadísticas del Sistema Nacional de Información en Salud (2001–2025, 601 datasets) | `raw_manifest` |
| `bo-mortalidad` | Mortalidad y Hechos Vitales de Bolivia (SERECÍ / SNIS) | `registro_civil`, `hechos_vitales_covid`, `sistema_informacion_salud` |
| `delitos-fiscalia` | Casos de Delitos de la Fiscalía General del Estado (JL2) | `delitos-robos`, `delitos-violencia-domestica` |

---

## 2. Economía, Moneda, Finanzas y Comercio

| Slug / Nodo | Título y Fuente | Recursos Principales |
| :--- | :--- | :--- |
| `bcb-semanal` | Reservas Internacionales y Reportes Semanales del BCB | `bcb_reservas`, `bcb_semanal` |
| `bcb-data` | Estadísticas Semanales del Banco Central de Bolivia (series normalizadas + API) | `raw_manifest` |
| `dolares` | Tipos de Cambio en Bolivia (Mercado Paralelo Binance P2P, Bancos, BCB) | `binance_compra`, `binance_venta`, `referencial_bcb_compra`, `referencial_bcb_venta`, `oficial_compra`, `oficial_venta`, `bancos_compra`, `bancos_venta` (14 recursos) |
| `p2p-bob-exchange` | Mercado Cambiario P2P BOB / USDT (Binance Bolivia) | `advertiser`, `advice` |
| `indicadores-inflacion` | Índice de Precios al Consumidor e Inflación (INE) | `ine_ipc_nacional`, `ine_ipc_nacional_divisiones`, `ine_ipc_producto_ciudad`, `ine_ipc_rapido` |
| `cartera-creditos` | Cartera de Créditos del Sistema Financiero Boliviano (ASFI, 2012–2021) | `creditos` |
| `bo-comex` | Comercio Exterior de Bolivia (1992–2026, partida NANDINA) | `exportaciones`, `importaciones` |
| `presupuesto-abierto` | Presupuesto Público del Estado Boliviano (MEFP / SIGEP, 2016–2025) | `ingreso`, `gasto` |
| `catalogo-ine` | Catálogo e Inventario Estadístico del INE Bolivia | `catalogo` |

---

## 3. Clima, Medio Ambiente y Geociencias

| Slug / Nodo | Título y Fuente | Recursos Principales |
| :--- | :--- | :--- |
| `air_quality` | Calidad del Aire — Mediciones ICA (Red MoniCA) | `calidad_aire` |
| `meteorologia-bolivia` | Red de Estaciones Meteorológicas de Bolivia (SENAMHI / Sociedatos) | `estaciones_meteorologicas` |
| `sismos` | Sismología de Bolivia — Observatorio San Calixto | `sismology`, `sismology-parquet` |

---

## 4. Infraestructura, Transporte y Energía

| Slug / Nodo | Título y Fuente | Recursos Principales |
| :--- | :--- | :--- |
| `despacho-carga` | Despacho de Carga y Operación Eléctrica Nacional (CNDC) | `eventos_mayores`, `fallas_durante_la_operacion`, `instalaciones_en_mantenimiento` |
| `anh-dispatch-reports` | Despacho y Distribución de Combustibles (ANH / YPFB) | `anh_dispatch` |
| `bo-combustible` | Monitoreo y Abastecimiento de Combustible en Bolivia (ANH / YPFB) | `saldos_abastecimiento`, `ypfb_despachos`, `ypfb_programacion`, `ypfb_resumen`, `saldos_discretos`, `saldos_historicos`, `estaciones` |
| `oil_stations` | Estaciones de Gasolina en Bolivia | `stations`, `supply` |

---

## 5. Institucionales, Gubernamentales y Transversales

| Slug / Nodo | Título y Fuente | Recursos Principales |
| :--- | :--- | :--- |
| `agetic-data` | Estadísticas AGETIC (ciudadanía digital, interoperabilidad, facturas, pagos) | `Estadisticas Ciudadania Digital`, `Estadisticas Interoperabilidad`, `Estadisticas Emision Facturas`, `Estadisticas Pasarela de Pagos` |
| `tramites-bo` | Directorio de Trámites del Estado Boliviano (`gob.bo`) | `tramites`, `adiciones`, `modificaciones` |
| `universities-institutes` | Catálogo de Universidades, Institutos, Sedes y Carreras | `universidades_carreras`, `institutos_carreras` |
| `financial_entities` | Entidades Financieras y Puntos de Atención | `financial_entities_places` |
| `monitorbolivia` | Monitor de Disponibilidad de Portales Web del Estado | `uptime_summary` |
| `geodatos` | Geodatos Bolivia — Geoservidores, STAC, GeoParquet y PMTiles | `raw_manifest` |
