"""Subprocess & parity tests for fair-research-notebooks/scripts/fair_notebook_tools.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from data_shield_mcp import fair as mcp_fair

CLI_PATH = (
    Path(__file__).resolve().parents[1]
    / "plugin"
    / "skills"
    / "fair-research-notebooks"
    / "scripts"
    / "fair_notebook_tools.py"
)

spec = importlib.util.spec_from_file_location("fair_notebook_tools", CLI_PATH)
assert spec is not None and spec.loader is not None
fair_cli = importlib.util.module_from_spec(spec)
sys.modules["fair_notebook_tools"] = fair_cli
spec.loader.exec_module(fair_cli)


class TestFairNotebookCli(unittest.TestCase):
    def test_parity_with_data_shield_mcp_fair(self) -> None:
        meta = mcp_fair.normalize_fair_metadata(
            {
                "title": "Paridad FAIR",
                "description": "Verificación de paridad entre MCP y CLI standalone.",
                "keywords": ["bolivia", "fair"],
                "research_question": "¿Son idénticos ambos motores?",
                "spatial": {"country": "BO", "regions": ["BO-L"]},
                "sources": [{"title": "Sismos", "triad": "bolivia:sismos:sismology"}],
            }
        )
        cells = mcp_fair.build_research_notebook_cells("fair_bolivia", meta)
        cells.append(
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": (
                    "## Interpretación y Control de Validez\n\n"
                    "Resultados verificados de manera reproducible sin sesgos locales.\n"
                    "Limitaciones: muestra de ejemplo acotada a verificación de paridad."
                ),
            }
        )
        nb = {"nbformat": 4, "nbformat_minor": 5, "metadata": {"fair": meta}, "cells": cells}
        r1 = mcp_fair.audit_fair_notebook_dict(nb, "test.ipynb")
        r2 = fair_cli.audit_fair_notebook_dict(nb, "test.ipynb")
        self.assertEqual(r1.score, r2.score)
        self.assertEqual(r1.pillar_scores, r2.pillar_scores)
        self.assertEqual([c.code for c in r1.checks if c.passed], [c.code for c in r2.checks if c.passed])

    def test_end_to_end_cli_init_set_metadata_execute_audit_export_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nb_path = root / "notebooks" / "estudio.ipynb"
            raw_in = root / "raw_in.csv"
            raw_in.write_text("id,val\n1,10\n", encoding="utf-8")
            agg_out = root / "data" / "agg_out.csv"
            agg_out.parent.mkdir(parents=True, exist_ok=True)
            agg_out.write_text("codigo,valor\nBO-L,10\n", encoding="utf-8")
            bundle_dir = root / "bundle"

            # 1. init
            p_init = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "init",
                    str(nb_path),
                    "--template",
                    "fair_bolivia",
                    "--title",
                    "Estudio Demo Bolivia",
                    "--question",
                    "¿Cuál es la calidad del dato en La Paz?",
                    "--author",
                    "Equipo Datos Bolivia",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(json.loads(p_init.stdout)["status"], "created")

            # 2. set-metadata
            p_meta = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "set-metadata",
                    str(nb_path),
                    "--description",
                    "Estudio de prueba reproducible sobre indicadores en Bolivia.",
                    "--keywords",
                    "bolivia,fair,censo",
                    "--spatial",
                    '{"country":"BO","regions":["BO-L"]}',
                    "--skos",
                    "http://www.wikidata.org/entity/Q750",
                    "--source",
                    "bolivia:sismos:sismology",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            meta_out = json.loads(p_meta.stdout)
            self.assertEqual(meta_out["status"], "updated")

            # Add deterministic Python-only analysis cells (stdlib execute compatible) and prose
            nb = json.loads(nb_path.read_text(encoding="utf-8"))
            nb["cells"] = [
                c for c in nb["cells"]
                if not (c["cell_type"] == "code" and "datamesh" in "".join(c.get("source", [])))
            ]
            nb["cells"].append(
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": (
                        "import csv, sys\n"
                        "SEED = 42\n"
                        "with open('../data/agg_out.csv', 'r', encoding='utf-8') as fh:\n"
                        "    r = csv.DictReader(fh)\n"
                        "    print('cols:', r.fieldnames)\n"
                        "    rows = list(r)\n"
                        "assert len(rows) == 1\n"
                    ),
                }
            )
            nb["cells"].append(
                {
                    "cell_type": "markdown",
                    "metadata": {},
                    "source": (
                        "## Resultados y Amenazas a la Validez\n\n"
                        "Se observó exactamente un registro departamental validado (`BO-L`, valor 10).\n"
                        "Los controles positivos y negativos confirmaron consistencia del esquema CSV.\n"
                        "Limitaciones: conjunto sintético mínimo utilizado para validación de flujo."
                    ),
                }
            )
            nb_path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

            # 3. execute in fresh Python subprocess
            p_exec = subprocess.run(
                [sys.executable, str(CLI_PATH), "execute", str(nb_path), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            exec_out = json.loads(p_exec.stdout)
            self.assertTrue(exec_out["reproducible"])
            self.assertEqual(exec_out["failed"], 0)
            self.assertGreaterEqual(exec_out["passed"], 2)

            # 4. audit
            p_audit = subprocess.run(
                [sys.executable, str(CLI_PATH), "audit", str(nb_path), "--min-score", "75", "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            audit_out = json.loads(p_audit.stdout)
            self.assertTrue(audit_out["is_fair"])
            self.assertEqual(audit_out["score"], 100)

            # audit failing threshold returns exit code 2
            p_fail = subprocess.run(
                [sys.executable, str(CLI_PATH), "audit", str(nb_path), "--min-score", "101", "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_fail.returncode, 2)

            # 5. export with verifiable inputs/outputs + x-policy
            p_exp = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "export",
                    str(nb_path),
                    "--out",
                    str(bundle_dir),
                    "--input",
                    str(raw_in),
                    "--output",
                    str(agg_out),
                    "--policy",
                    "raw_in.csv=zero_microdata",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            exp_out = json.loads(p_exp.stdout)
            self.assertTrue((bundle_dir / "ro-crate-metadata.json").exists())
            self.assertTrue((bundle_dir / "execution_manifest.json").exists())
            self.assertTrue((bundle_dir / "CITATION.cff").exists())
            self.assertTrue((bundle_dir / "index.md").exists())
            self.assertFalse((bundle_dir / "data" / "raw_in.csv").exists())
            self.assertTrue((bundle_dir / "data" / "agg_out.csv").exists())
            self.assertEqual(exp_out["fair_score"], 100)

            # 6. verify-bundle
            p_ver = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify-bundle", str(bundle_dir), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            ver_out = json.loads(p_ver.stdout)
            self.assertTrue(ver_out["valid"])


if __name__ == "__main__":
    unittest.main()
