# Estándares Territoriales, Nomenclaturas y Ontologías para Datos de Bolivia

Para lograr interoperabilidad real (**I** en FAIR) al combinar datasets bolivianos con estándares científicos internacionales (y skills del plugin `science` como `embl-ebi-ols`), ancla los campos geográficos, económicos y clínicos mediante estos vocabularios:

---

## 1. Códigos Territoriales: ISO 3166-2:BO y Códigos INE

| Departamento | ISO 3166-2:BO | Código INE (2 dígitos) | Variantes comunes en datos crudos |
| :--- | :---: | :---: | :--- |
| Chuquisaca | `BO-H` | `01` | `CHUQUISACA`, `Chuquisaca` |
| La Paz | `BO-L` | `02` | `LA PAZ`, `La Paz` |
| Cochabamba | `BO-C` | `03` | `COCHABAMBA`, `Cochabamba` |
| Oruro | `BO-O` | `04` | `ORURO`, `Oruro` |
| Potosí | `BO-P` | `05` | `POTOSI`, `Potosí` |
| Tarija | `BO-T` | `06` | `TARIJA`, `Tarija` |
| Santa Cruz | `BO-S` | `07` | `SANTA CRUZ`, `Santa Cruz` |
| Beni | `BO-B` | `08` | `BENI`, `Beni` |
| Pando | `BO-N` | `09` | `PANDO`, `Pando` |

- **Jerarquía municipal INE (`CODIGO` de 6 dígitos en `censo-2024`):**
  - `BO`: Nacional
  - `DD` (2 dígitos): Departamento (`01`..`09`)
  - `DDPP` (4 dígitos): Provincia
  - `DDPPMM` (6 dígitos): Municipio (ej. `010101` = Sucre).
- **Normalización previa a `JOIN`:** Limpia espacios, pasa a minúsculas/sin tildes y mapea explícitamente hacia `ISO 3166-2:BO` o código INE de 2/6 dígitos antes de cruzar datasets heterogéneos (`censo-2024` × `cartera-creditos` × `snis`).

---

## 2. Anclajes Semánticos SKOS y Wikidata Frecuentes

| Concepto en Datos Bolivia | URI Semántica (Wikidata / W3C / OBO) |
| :--- | :--- |
| Bolivia (país) | `http://www.wikidata.org/entity/Q750` |
| Censo de población | `http://www.wikidata.org/entity/Q39825` |
| Índice de Calidad del Aire (ICA/AQI) | `http://www.wikidata.org/entity/Q2364111` |
| Material Particulado PM2.5 | `http://www.wikidata.org/entity/Q5624508` / `Q3243162` |
| Material Particulado PM10 | `http://www.wikidata.org/entity/Q207551` |
| Datos gubernamentales / DCAT | `https://schema.org/GovernmentData` |
| OKF / ODKF v0.2 | `https://openknowledge.org/okf/v0.2` |

---

## 3. Clasificadores Sectoriales y Puente con Antigravity `science`

- **CAEDEC (`cartera-creditos`):** Clasificación de Actividades Económicas de Bolivia (ASFI/BCB/INE), compatible con CIIU Rev. 4 / ISIC.
- **NANDINA (`bo-comex`):** Nomenclatura Arancelaria Común de los Países Miembros de la Comunidad Andina (basada en el Sistema Armonizado HS).
- **CIE-10 / ICD-10 (`snis`, `bo-mortalidad`):** Cuando analices causas de morbilidad o mortalidad del SNIS/SERECÍ, utiliza la skill `embl-ebi-ols` de Antigravity `science` para resolver términos hacia ontologías biomédicas (`DOID`, `HP`, `MONDO`, `GO`) y documentar esas URIs en `skos` dentro de `metadata.fair`.
- **Zona horaria estándar:** `America/La_Paz` (`UTC-04:00`). En metadatos OKF/FAIR (`generated.at`, `lineage.updated_at`), expresa siempre timestamps en UTC (`Z` o desplazamiento explícito).
