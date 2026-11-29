"""Unit tests for data_shield_mcp.fair (AST anti-gaming, x-policy, execution_manifest, Tamper D)."""

from __future__ import annotations

import json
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
            "authors": ["Andrés Chirinos", {"name": "Datos Bolivia Org"}],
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
                    "triad": "bolivia:sismos:sismology",
                    "url": "https://datosbolivia.github.io/raw/nodes/sismos/index.md",
                }
            ],
        }
    )
    cells = build_research_notebook_cells("fair_bolivia", meta)
    cells.append(
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": (
                "import csv, pathlib\n"
                "SEED = 42\n"
                "src = '../data/sample.csv'\n"
                "with open(src, 'r', encoding='utf-8') as fh:\n"
                "    reader = csv.DictReader(fh)\n"
                "    print(reader.fieldnames)\n"
                "    rows = list(reader)\n"
                "len(rows)"
            ),
        }
    )
    cells.append(
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": (
                "## Resultados Observados y Control de Validez\n\n"
                "Se analizó la serie temporal departamental con códigos ISO 3166-2:BO validados.\n"
                "Los controles negativos no evidenciaron desvíos sistemáticos tras normalizar por estación.\n"
                "Limitaciones y validez: la cobertura censal puede presentar sesgo de muestreo urbano en estaciones."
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

    def test_anti_gaming_and_ast_checks(self) -> None:
        # 1. Untouched boilerplate fair_bolivia template MUST NOT pass >= 75
        boilerplate_nb = {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {"fair": normalize_fair_metadata({"title": "Solo Plantilla"})},
            "cells": build_research_notebook_cells("fair_bolivia", {"title": "Solo Plantilla"}),
        }
        bp_report = audit_fair_notebook_dict(boilerplate_nb, "boilerplate.ipynb")
        self.assertFalse(bp_report.is_fair)
        self.assertLess(bp_report.score, 40)

        # 2. String-concatenation path evasion, comment-spoofing, and silent except:pass
        evasive_nb = _build_passing_fair_notebook()
        evasive_nb["cells"] = [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": (
                    "# Evasive Study\n\n## Design\n\nSubstantive study design description for test.\n\n"
                    "## Validity\n\nDiscussion of validity threats and confounding limitations in sample."
                ),
            },
            {
                "cell_type": "code",
                "execution_count": 1,
                "metadata": {},
                "outputs": [],
                "source": (
                    "# df.info() in a comment should NOT satisfy I3\n"
                    "# /home/commented/path should NOT trigger A1\n"
                    "SEED = 42\n"
                    "bad_path = '/ho' + 'me/user/secret.csv'\n"
                    "try:\n"
                    "    x = 1 / 0\n"
                    "except Exception:\n"
                    "    pass\n"
                ),
            },
        ]
        ev_report = audit_fair_notebook_dict(evasive_nb, "evasive.ipynb")
        failed = {c.code for c in ev_report.checks if not c.passed}
        self.assertIn("A1", failed)
        self.assertIn("I3", failed)
        self.assertIn("R2", failed)
        self.assertFalse(ev_report.is_fair)

        # 3. Clean hardened FAIR notebook scores 100/100
        good_nb = _build_passing_fair_notebook()
        good_report = audit_fair_notebook_dict(good_nb, "good.ipynb")
        self.assertTrue(good_report.is_fair)
        self.assertEqual(good_report.score, 100, msg=f"Failed checks: {[c for c in good_report.checks if not c.passed]}")
        md = format_fair_audit_markdown(good_report)
        self.assertIn("100/100", md)
        self.assertIn("PASS (FAIR)", md)

    def test_export_xpolicy_manifest_tamper_d_and_org_cff(self) -> None:
        good_nb = _build_passing_fair_notebook()
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            restricted_in = ws / "raw_microdata.csv"
            restricted_in.write_text("ci,ingreso\n123,5000\n", encoding="utf-8")
            agg_out = ws / "agg_summary.csv"
            agg_out.write_text("departamento,valor_ica\nBO-L,42.5\nBO-C,65.0\n", encoding="utf-8")

            bundle_dir = ws / "fair_bundles" / "air-study"
            export_res = export_fair_bundle_files(
                nb_dict=good_nb,
                nb_filename="air_study.ipynb",
                output_dir=bundle_dir,
                input_files=[restricted_in],
                output_files=[agg_out],
                resource_policies={"raw_microdata.csv": "zero_microdata", "agg_summary.csv": "allow_all"},
                falsification_report={"verdict": "VERIFIED", "finding_counts": {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0}},
                environment_info={"python": "3.14.4", "packages": {"duckdb": "1.2.0"}},
                workspace_root=ws,
            )
            self.assertEqual(export_res.fair_score, 100)
            self.assertTrue(export_res.notebook_sha256.startswith("sha256:"))

            # x-policy protection: restricted microdata MUST NOT be copied physically
            self.assertFalse((bundle_dir / "data" / "raw_microdata.csv").exists())
            self.assertTrue((bundle_dir / "data" / "agg_summary.csv").exists())

            # execution_manifest.json verifies inputs -> notebook -> outputs + falsification
            em = json.loads((bundle_dir / "execution_manifest.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(em["notebook"]["code_cells"], 1)
            self.assertEqual(em["notebook"]["code_cells"], em["notebook"]["executed_cells"])
            self.assertTrue(em["notebook"]["monotonic_execution"])
            self.assertEqual(em["falsification"]["verdict"], "VERIFIED")
            restricted_entries = [x for x in em["inputs"] if x.get("name") == "raw_microdata.csv"]
            self.assertEqual(len(restricted_entries), 1)
            self.assertFalse(restricted_entries[0]["bundled"])
            self.assertEqual(restricted_entries[0]["x-policy"], "zero_microdata")

            # Organizational author renders as CITATION.cff `name:`, not broken family-names
            cff_text = (bundle_dir / "CITATION.cff").read_text(encoding="utf-8")
            self.assertIn("name: Datos Bolivia Org", cff_text)
            self.assertIn("family-names: Chirinos", cff_text)

            verif = verify_fair_bundle_dir(bundle_dir)
            self.assertTrue(verif.valid, msg=f"Errors: {verif.errors}")

            dp = json.loads((bundle_dir / "datapackage.json").read_text(encoding="utf-8"))
            csv_res = next(r for r in dp["resources"] if r["path"] == "data/agg_summary.csv")
            self.assertEqual({f["name"]: f["type"] for f in csv_res["schema"]["fields"]}, {"departamento": "string", "valor_ica": "number"})

            # Tamper D1: corrupt datapackage.yaml hash while keeping data intact
            dp_yaml = (bundle_dir / "datapackage.yaml").read_text(encoding="utf-8")
            (bundle_dir / "datapackage.yaml").write_text(
                dp_yaml.replace("sha256:", "sha256:0000", 1), encoding="utf-8"
            )
            t1 = verify_fair_bundle_dir(bundle_dir)
            self.assertFalse(t1.valid)
            self.assertTrue(any("datapackage.yaml" in e for e in t1.errors))
            (bundle_dir / "datapackage.yaml").write_text(dp_yaml, encoding="utf-8")

            # Tamper D2: corrupt ro-crate-metadata.json sha256
            ro_orig = (bundle_dir / "ro-crate-metadata.json").read_text(encoding="utf-8")
            ro_obj = json.loads(ro_orig)
            first_file = next(n for n in ro_obj["@graph"] if n.get("@type") == "File")
            first_file["sha256"] = "deadbeef"
            (bundle_dir / "ro-crate-metadata.json").write_text(json.dumps(ro_obj), encoding="utf-8")
            t2 = verify_fair_bundle_dir(bundle_dir)
            self.assertFalse(t2.valid)
            self.assertTrue(any("RO-Crate" in e for e in t2.errors))
            (bundle_dir / "ro-crate-metadata.json").write_text(ro_orig, encoding="utf-8")

            # Tamper D3: inflate fair_score inside index.md
            idx_orig = (bundle_dir / "index.md").read_text(encoding="utf-8")
            (bundle_dir / "index.md").write_text(idx_orig.replace("fair_score: 100", "fair_score: 42"), encoding="utf-8")
            t3 = verify_fair_bundle_dir(bundle_dir)
            self.assertFalse(t3.valid)
            self.assertTrue(any("fair_score" in e for e in t3.errors))
            (bundle_dir / "index.md").write_text(idx_orig, encoding="utf-8")

            # Tamper D4: alter execution_manifest.json hash
            em_orig = (bundle_dir / "execution_manifest.json").read_text(encoding="utf-8")
            em_obj = json.loads(em_orig)
            em_obj["notebook"]["sha256"] = "sha256:bad"
            (bundle_dir / "execution_manifest.json").write_text(json.dumps(em_obj), encoding="utf-8")
            t4 = verify_fair_bundle_dir(bundle_dir)
            self.assertFalse(t4.valid)
            self.assertTrue(any("execution_manifest.json" in e for e in t4.errors))
            (bundle_dir / "execution_manifest.json").write_text(em_orig, encoding="utf-8")

            # Tamper A: alter packaged CSV data
            (bundle_dir / "data" / "agg_summary.csv").write_text("departamento,valor_ica\nBO-L,999.9\n", encoding="utf-8")
            ta = verify_fair_bundle_dir(bundle_dir)
            self.assertFalse(ta.valid)
            self.assertTrue(any("SHA-256 mismatch" in e for e in ta.errors))

            # Path traversal outside workspace_root must raise ValueError
            with self.assertRaises(ValueError):
                export_fair_bundle_files(
                    nb_dict=good_nb,
                    nb_filename="air_study.ipynb",
                    output_dir=ws.parent / "escaped_bundle",
                    workspace_root=ws,
                )


if __name__ == "__main__":
    unittest.main()
