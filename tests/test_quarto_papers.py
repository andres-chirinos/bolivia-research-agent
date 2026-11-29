"""Unit & CLI tests for data_shield_mcp.quarto and quarto_paper_tools.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from data_shield_mcp import fair as mcp_fair
from data_shield_mcp import quarto as mcp_quarto
from tests.test_fair_core import _build_passing_fair_notebook

CLI_PATH = (
    Path(__file__).resolve().parents[1]
    / "plugin"
    / "skills"
    / "quarto-fair-papers"
    / "scripts"
    / "quarto_paper_tools.py"
)

spec = importlib.util.spec_from_file_location("quarto_paper_tools", CLI_PATH)
assert spec is not None and spec.loader is not None
quarto_cli = importlib.util.module_from_spec(spec)
sys.modules["quarto_paper_tools"] = quarto_cli
spec.loader.exec_module(quarto_cli)


class TestQuartoPapers(unittest.TestCase):
    def test_bibtex_generation(self) -> None:
        bib, keys = mcp_quarto.generate_bibtex(
            [
                {"title": "Sismos Bolivia", "triad": "bolivia:sismos:sismology", "doi": "10.1234/sismos.1"},
                {"title": "Sismos Bolivia", "url": "https://datosbolivia.github.io/raw/nodes/sismos/index.md"},
            ],
            fallback_title="Fallback",
            year="2026",
        )
        self.assertEqual(len(keys), 2)
        self.assertEqual(len(set(keys)), 2)
        self.assertIn("doi = {10.1234/sismos.1}", bib)
        self.assertIn("DataMesh triad: bolivia:sismos:sismology", bib)

    def test_scaffold_from_bundle_and_tamper_verification(self) -> None:
        nb = _build_passing_fair_notebook()
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            csv_out = ws / "agg_sismos.csv"
            csv_out.write_text("departamento,n\nBO-L,12\n", encoding="utf-8")
            bundle_dir = ws / "bundle"
            mcp_fair.export_fair_bundle_files(
                nb_dict=nb,
                nb_filename="estudio_sismos.ipynb",
                output_dir=bundle_dir,
                output_files=[csv_out],
                workspace_root=ws,
            )

            paper_dir = ws / "papers" / "estudio-plos"
            res = mcp_quarto.scaffold_quarto_manuscript(
                bundle_dir,
                paper_dir,
                journal="plos",
                include_ojs=True,
                workspace_root=ws,
            )
            self.assertEqual(res.journal, "plos")
            self.assertTrue((paper_dir / "_quarto.yml").exists())
            self.assertTrue((paper_dir / "index.qmd").exists())
            self.assertTrue((paper_dir / "references.bib").exists())
            self.assertTrue((paper_dir / "execution_manifest.json").exists())

            yml_text = (paper_dir / "_quarto.yml").read_text(encoding="utf-8")
            self.assertIn("type: manuscript", yml_text)
            self.assertIn("plos-pdf:", yml_text)

            qmd_text = (paper_dir / "index.qmd").read_text(encoding="utf-8")
            self.assertIn("{{< embed notebooks/estudio_sismos.ipynb", qmd_text)
            self.assertIn("```{ojs}", qmd_text)

            ver = mcp_quarto.verify_quarto_manuscript(paper_dir)
            self.assertTrue(ver.valid, msg=f"Errors: {ver.errors}")

            # Tamper 1: Inject orphan @citation
            (paper_dir / "index.qmd").write_text(qmd_text + "\nVer @hallucinated_2099.\n", encoding="utf-8")
            v_orphan = mcp_quarto.verify_quarto_manuscript(paper_dir)
            self.assertFalse(v_orphan.valid)
            self.assertTrue(any("Orphan citation" in e for e in v_orphan.errors))
            (paper_dir / "index.qmd").write_text(qmd_text, encoding="utf-8")

            # Tamper 2: Modify output CSV causing execution_manifest.json SHA-256 drift
            (paper_dir / "data" / "agg_sismos.csv").write_text("departamento,n\nBO-L,9999\n", encoding="utf-8")
            v_drift = mcp_quarto.verify_quarto_manuscript(paper_dir)
            self.assertFalse(v_drift.valid)
            self.assertTrue(any("SHA-256 drift" in e for e in v_drift.errors))

    def test_quarto_cli_subprocess_from_raw_notebook(self) -> None:
        nb = _build_passing_fair_notebook()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nb_path = root / "estudio.ipynb"
            nb_path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            paper_dir = root / "paper_arxiv"

            p_sc = subprocess.run(
                [sys.executable, str(CLI_PATH), "scaffold", str(nb_path), "--out", str(paper_dir), "--journal", "arxiv", "--include-ojs", "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            sc_out = json.loads(p_sc.stdout)
            self.assertEqual(sc_out["journal"], "arxiv")

            p_ver = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify-paper", str(paper_dir), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(json.loads(p_ver.stdout)["valid"])

            p_env = subprocess.run(
                [sys.executable, str(CLI_PATH), "check-env", "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            env_out = json.loads(p_env.stdout)
            self.assertIn("arxiv", env_out["supported_journals"])


if __name__ == "__main__":
    unittest.main()
