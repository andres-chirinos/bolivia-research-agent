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
        nb = {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {
                "fair": mcp_fair.normalize_fair_metadata(
                    {
                        "title": "Paridad FAIR",
                        "description": "Verificación de paridad entre MCP y CLI standalone.",
                        "keywords": ["bolivia", "fair"],
                        "research_question": "¿Son idénticos ambos motores?",
                        "spatial": {"country": "BO"},
                        "sources": ["bolivia:air_quality:calidad_aire"],
                    }
                )
            },
            "cells": mcp_fair.build_research_notebook_cells("fair_bolivia", {"title": "Paridad FAIR"}),
        }
        r1 = mcp_fair.audit_fair_notebook_dict(nb, "test.ipynb")
        r2 = fair_cli.audit_fair_notebook_dict(nb, "test.ipynb")
        self.assertEqual(r1.score, r2.score)
        self.assertEqual(r1.pillar_scores, r2.pillar_scores)
        self.assertEqual([c.code for c in r1.checks if c.passed], [c.code for c in r2.checks if c.passed])

    def test_end_to_end_cli_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nb_path = root / "notebooks" / "estudio.ipynb"
            data_path = root / "sample.csv"
            data_path.write_text("codigo,valor\nBO-L,10\n", encoding="utf-8")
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
                    "¿Cuál es la calidad del dato?",
                    "--author",
                    "Equipo Datos Bolivia",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            init_out = json.loads(p_init.stdout)
            self.assertEqual(init_out["status"], "created")
            self.assertTrue(nb_path.exists())

            # Enrich notebook so it clears 75/100 cleanly
            nb = json.loads(nb_path.read_text(encoding="utf-8"))
            nb["metadata"]["fair"]["description"] = "Estudio de prueba reproducible."
            nb["metadata"]["fair"]["keywords"] = ["bolivia", "fair", "test"]
            nb["metadata"]["fair"]["skos"] = ["http://www.wikidata.org/entity/Q750"]
            nb["metadata"]["fair"]["sources"] = [
                {"id": "air", "title": "Calidad del Aire", "triad": "bolivia:air_quality:calidad_aire"}
            ]
            nb["cells"].append(
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": "import pandas as pd\ndf = pd.read_csv('../sample.csv')\ndf.info()",
                }
            )
            ec = 1
            for cell in nb["cells"]:
                if cell["cell_type"] == "code":
                    cell["execution_count"] = ec
                    cell["outputs"] = [{"output_type": "stream", "name": "stdout", "text": "OK\n"}]
                    ec += 1
            nb_path.write_text(json.dumps(nb), encoding="utf-8")

            # 2. audit with --min-score 75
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

            # 3. export
            p_exp = subprocess.run(
                [sys.executable, str(CLI_PATH), "export", str(nb_path), "--out", str(bundle_dir), "--data", str(data_path), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            exp_out = json.loads(p_exp.stdout)
            self.assertTrue((bundle_dir / "ro-crate-metadata.json").exists())
            self.assertTrue((bundle_dir / "CITATION.cff").exists())
            self.assertTrue((bundle_dir / "index.md").exists())
            self.assertEqual(exp_out["fair_score"], 100)

            # 4. verify-bundle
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
