"""Unit tests for plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

CLI_PATH = (
    Path(__file__).resolve().parents[1]
    / "plugin"
    / "skills"
    / "datosbolivia-datamesh"
    / "scripts"
    / "datosbolivia_cli.py"
)

spec = importlib.util.spec_from_file_location("datosbolivia_cli", CLI_PATH)
assert spec is not None and spec.loader is not None
datosbolivia_cli = importlib.util.module_from_spec(spec)
sys.modules["datosbolivia_cli"] = datosbolivia_cli
spec.loader.exec_module(datosbolivia_cli)


SAMPLE_LLMS_TXT = """# Datos Bolivia
> Portal catálogo de Datos Abiertos de Bolivia

## Información y Documentación del Proyecto
- [Especificación ODKF v0.2](/raw/docs/especificacion_knowledge.md): Estándar normativo.

## Catálogo de Datasets Federados (Open Knowledge Format v0.2)
- [Calidad del Aire — Mediciones ICA](/raw/nodes/air_quality/index.md): Mediciones del Índice de Calidad del Aire (ICA). (Dominio: Clima, Medio Ambiente y Geociencias. Recursos: calidad_aire)
- [Censo de Población y Vivienda Bolivia 2024](/raw/nodes/censo-2024/index.md): Microdatos oficiales del CPV 2024. (Dominio: General. Recursos: preresultados, personas, vivienda)
- [Sismología de Bolivia — Observatorio San Calixto](https://raw.githubusercontent.com/andres-chirinos/sismos/refs/heads/main/knowledge/index.md): Catálogo oficial de sismos. (Dominio: Clima, Medio Ambiente y Geociencias. Recursos: sismology, sismology-parquet)
"""

SAMPLE_INDEX_MD = """---
type: dataset
title: "Censo de Población y Vivienda Bolivia 2024"
contracts:
  - type: datapackage
    path: ./datapackage.yaml
---

# Censo 2024
Contenido descriptivo.
"""

SAMPLE_DP_YAML = """name: censo-2024
title: Censo 2024
description: Resultados oficiales y microdatos del Censo 2024
  provistos por el INE.
spatial:
  country: Bolivia
resources:
- name: resumen_dept
  format: csv
  path: ./resumen_dept.csv
- name: preresultados_zip
  path: https://example.org/preresultados_csv.zip
  mediatype: zip
  resources:
  - name: preresultados
    title: Base de Datos del Conteo
    format: csv
    path: preresultados.csv
    x-policy: zero_microdata
    schema:
      fields:
      - name: CODIGO
        type: string
      - name: POB
        type: integer
"""


class TestDatosBoliviaCli(unittest.TestCase):
    def test_parse_llms_txt_and_slugs(self) -> None:
        cat = datosbolivia_cli.parse_llms_txt(SAMPLE_LLMS_TXT)
        self.assertEqual(cat["count"], 3)
        self.assertEqual(len(cat["docs"]), 1)

        air = cat["entries"][0]
        self.assertEqual(air["slug"], "air_quality")
        self.assertEqual(air["resolved_url"], "https://datosbolivia.github.io/raw/nodes/air_quality/index.md")
        self.assertEqual(air["triads"], ["bolivia:air_quality:calidad_aire"])

        sismos = cat["entries"][2]
        self.assertEqual(sismos["slug"], "sismos")
        self.assertEqual(sismos["resources"], ["sismology", "sismology-parquet"])

    def test_accent_insensitive_search_helper(self) -> None:
        self.assertIn("poblacion", datosbolivia_cli.strip_accents("Población"))
        self.assertIn("indice", datosbolivia_cli.strip_accents("Índice"))

    def test_parse_okf_markdown_and_resolved_paths(self) -> None:
        parsed = datosbolivia_cli.parse_okf_markdown(SAMPLE_INDEX_MD)
        self.assertEqual(parsed["frontmatter"]["type"], "dataset")
        self.assertEqual(parsed["frontmatter"]["contracts"][0]["path"], "./datapackage.yaml")

        dp = datosbolivia_cli.parse_simple_yaml(SAMPLE_DP_YAML)
        contract_url = "https://datosbolivia.github.io/raw/nodes/censo-2024/datapackage.yaml"
        summary = datosbolivia_cli.extract_datapackage_summary(dp, contract_url=contract_url)
        self.assertEqual(len(summary["resources"]), 2)

        rel_res = summary["resources"][0]
        self.assertEqual(rel_res["name"], "resumen_dept")
        self.assertEqual(
            rel_res["resolved_path"],
            "https://datosbolivia.github.io/raw/nodes/censo-2024/resumen_dept.csv",
        )

        zip_res = summary["resources"][1]
        self.assertEqual(zip_res["name"], "preresultados")
        self.assertEqual(zip_res["x_policy"], "zero_microdata")
        self.assertEqual(zip_res["container_path"], "https://example.org/preresultados_csv.zip")
        self.assertEqual(zip_res["resolved_path"], "https://example.org/preresultados_csv.zip")
        self.assertEqual([f["name"] for f in zip_res["fields"]], ["CODIGO", "POB"])

    def test_ssrf_url_guard(self) -> None:
        self.assertEqual(
            datosbolivia_cli.validate_public_http_url("https://datosbolivia.github.io/llms.txt"),
            "https://datosbolivia.github.io/llms.txt",
        )
        for bad in (
            "file:///etc/passwd",
            "http://localhost:8000/secret",
            "http://127.0.0.1/admin",
            "http://169.254.169.254/latest/meta-data",
            "http://10.0.0.5/internal",
            "http://192.168.1.1/",
        ):
            with self.assertRaises(ValueError, msg=f"Expected SSRF error for {bad}"):
                datosbolivia_cli.validate_public_http_url(bad)


if __name__ == "__main__":
    unittest.main()
