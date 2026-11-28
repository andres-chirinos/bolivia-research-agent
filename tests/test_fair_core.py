"""Unit tests for data_shield_mcp.fair (pure stdlib FAIR scaffolding, auditing, export, verification)."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from data_shield_mcp.fair import (
    OKF_CONFORMS_TO,
    audit_fair_notebook_dict,
    build_research_notebook_cells,
    export_fair_bundle_files,
    format_fair_audit_markdown,
    normalize_fair_metadata,
    verify_fair_bundle_dir,
)


def _build_passing_fair_notebook() -> dict:
    meta = normalize_fair_metadata(
        {
            "id": "bolivia-air-quality-study",
            "title": "Calidad del Aire en Bolivia (Red MoniCA)",
            "description": "Evaluación reproducible de mediciones ICA en estaciones de monitoreo bolivianas.",
            "authors": ["Andrés Chirinos"],
            "license": "CC-BY-4.0",
            "keywords": ["bolivia", "calidad-aire", "ica"],
            "research_question": "¿Cómo varía el ICA promedio entre estaciones de monitoreo de Bolivia?",
            "methodology": "Estudio observacional descriptivo con análisis SQL en DuckDB y verificación de esquema.",
            "spatial": {"country": "BO", "regions": ["BO-L", "BO-C", "BO-S"]},
            "temporal": {"start": "2024-01-01T00:00:00Z", "end": "2024-12-31T23:59:59Z"},
            "skos": ["http://www.wikidata.org/entity/Q2364111"],
            "sources": [
                {
                    "id": "air-quality",
                    "title": "Calidad del Aire — Mediciones ICA",
                    "triad": "bolivia:air_quality:calidad_aire",
                    "url": "https://datosbolivia.github.io/raw/nodes/air_quality/index.md",
                }
            ],
        }
    )
    cells = build_research_notebook_cells("fair_bolivia", meta)
    # Mark code cells cleanly executed and add a schema-check + data cell
    cells.append(
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": (
                "import pandas as pd\n"
                "df = pd.read_csv('../data/sample.csv')\n"
                "df.info()\n"
                "df.head()"
            ),
        }
    )
    exec_num = 1
    for cell in cells:
        if cell["cell_type"] == "code":
            cell["execution_count"] = exec_num
            cell["outputs"] = [{"output_type": "stream", "name": "stdout", "text": "OK\n"}]
            exec_num += 1
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"fair": meta},
        "cells": cells,
    }


class TestFairCore(unittest.TestCase):
    def test_templates_and_metadata_normalization(self) -> None:
        self.assertEqual(build_research_notebook_cells("blank", {}), [])
        bol_cells = build_research_notebook_cells("fair_bolivia", {"title": "Estudio Censo 2024"})
        imrad_cells = build_research_notebook_cells("imrad", {"title": "IMRaD Study"})
        self.assertGreaterEqual(len(bol_cells), 6)
        self.assertGreaterEqual(len(imrad_cells), 5)

        meta = normalize_fair_metadata({"title": "Estudio Calidad de Aire", "authors": "Alice, Bob"})
        self.assertEqual(meta["id"], "estudio-calidad-de-aire")
        self.assertEqual(meta["authors"], ["Alice", "Bob"])
        self.assertEqual(meta["conforms_to"], OKF_CONFORMS_TO)
        self.assertRegex(meta["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertRegex(meta["updated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_fair_audit_distinguishes_broken_vs_fair_notebooks(self) -> None:
        broken_nb = {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            "cells": [
                {
                    "cell_type": "code",
                    "execution_count": 2,
                    "metadata": {},
                    "outputs": [{"output_type": "error", "ename": "FileNotFoundError", "evalue": "missing", "traceback": []}],
                    "source": "import pandas as pd\ndf = pd.read_csv('/home/user/secret.csv')\nprint(df)",
                }
            ],
        }
        broken_report = audit_fair_notebook_dict(broken_nb, "broken.ipynb")
        self.assertFalse(broken_report.is_fair)
        self.assertLess(broken_report.score, 30)
        failed_codes = {c.code for c in broken_report.checks if not c.passed}
        self.assertIn("A1", failed_codes)
        self.assertIn("R2", failed_codes)
        self.assertIn("R3", failed_codes)

        good_nb = _build_passing_fair_notebook()
        good_report = audit_fair_notebook_dict(good_nb, "good.ipynb")
        self.assertTrue(good_report.is_fair)
        self.assertEqual(good_report.score, 100)
        md = format_fair_audit_markdown(good_report)
        self.assertIn("100/100", md)
        self.assertIn("PASS (FAIR)", md)

    def test_export_verify_tamper_and_path_traversal(self) -> None:
        good_nb = _build_passing_fair_notebook()
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            data_src = ws / "raw_input.csv"
            data_src.write_text("departamento,valor_ica\nBO-L,42.5\nBO-C,65.0\n", encoding="utf-8")

            bundle_dir = ws / "fair_bundles" / "air-study"
            export_res = export_fair_bundle_files(
                nb_dict=good_nb,
                nb_filename="air_study.ipynb",
                output_dir=bundle_dir,
                data_files=[data_src],
                environment_info={"python": "3.14.4", "packages": {"duckdb": "1.2.0"}},
                workspace_root=ws,
            )
            self.assertEqual(export_res.fair_score, 100)
            self.assertTrue(export_res.notebook_sha256.startswith("sha256:"))

            verif = verify_fair_bundle_dir(bundle_dir)
            self.assertTrue(verif.valid, msg=f"Errors: {verif.errors}")
            self.assertGreaterEqual(len(verif.verified_resources), 3)

            dp = json.loads((bundle_dir / "datapackage.json").read_text(encoding="utf-8"))
            csv_res = next(r for r in dp["resources"] if r["path"] == "data/raw_input.csv")
            field_types = {f["name"]: f["type"] for f in csv_res["schema"]["fields"]}
            self.assertEqual(field_types, {"departamento": "string", "valor_ica": "number"})

            # Tamper with packaged CSV and confirm SHA-256 mismatch is caught
            (bundle_dir / "data" / "raw_input.csv").write_text("departamento,valor_ica\nBO-L,999.9\n", encoding="utf-8")
            tampered = verify_fair_bundle_dir(bundle_dir)
            self.assertFalse(tampered.valid)
            self.assertTrue(any("SHA-256 mismatch" in err for err in tampered.errors))

            # Path traversal outside workspace_root must raise ValueError
            outside_dir = ws.parent / "escaped_bundle"
            with self.assertRaises(ValueError):
                export_fair_bundle_files(
                    nb_dict=good_nb,
                    nb_filename="air_study.ipynb",
                    output_dir=outside_dir,
                    workspace_root=ws,
                )


if __name__ == "__main__":
    unittest.main()
