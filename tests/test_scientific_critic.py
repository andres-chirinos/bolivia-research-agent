"""Unit & subprocess CLI tests for scientific-critic/scripts/critic_audit.py."""

from __future__ import annotations

import importlib.util
import json
import math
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
    / "scientific-critic"
    / "scripts"
    / "critic_audit.py"
)

spec = importlib.util.spec_from_file_location("critic_audit", CLI_PATH)
assert spec is not None and spec.loader is not None
critic_mod = importlib.util.module_from_spec(spec)
sys.modules["critic_audit"] = critic_mod
spec.loader.exec_module(critic_mod)


class TestScientificCritic(unittest.TestCase):
    def test_audit_notebook_verified_vs_rejected(self) -> None:
        good_nb = _build_passing_fair_notebook()
        bad_nb = {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {"fair": {"license": "PROPRIETARY", "sources": []}},
            "cells": [
                {"cell_type": "markdown", "metadata": {}, "source": "# Borrador sin analisis ni cierre metodologico"},
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [{"output_type": "error", "ename": "RuntimeError", "evalue": "boom", "traceback": []}],
                    "source": "p = '/ho' + 'me/alice/secret.csv'\ntry:\n    pass\nexcept Exception:\n    pass\n",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            good_p = ws / "good.ipynb"
            bad_p = ws / "bad.ipynb"
            good_p.write_text(json.dumps(good_nb), encoding="utf-8")
            bad_p.write_text(json.dumps(bad_nb), encoding="utf-8")

            p_ok = subprocess.run(
                [sys.executable, str(CLI_PATH), "audit-notebook", str(good_p), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            ok_res = json.loads(p_ok.stdout)
            self.assertEqual(ok_res["verdict"], "VERIFIED")
            self.assertEqual(ok_res["finding_counts"], {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0})

            p_bad = subprocess.run(
                [sys.executable, str(CLI_PATH), "audit-notebook", str(bad_p), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_bad.returncode, 1)
            bad_res = json.loads(p_bad.stdout)
            self.assertEqual(bad_res["verdict"], "REJECT")
            codes = {f["code"] for f in bad_res["findings"]}
            for expected in ("UNEXECUTED_CELL", "CELL_ERROR", "SILENT_EXCEPT", "NON_PORTABLE_PATH", "INVALID_LICENSE", "UNVERIFIABLE_SOURCES", "MISSING_CONTROLS_OR_VALIDITY"):
                self.assertIn(expected, codes)

    def test_audit_paper_catches_orphan_citation_and_hash_drift(self) -> None:
        nb = _build_passing_fair_notebook()
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            csv_out = ws / "metrics.csv"
            csv_out.write_text("dept,val\nBO-L,1\n", encoding="utf-8")
            bundle = ws / "bundle"
            mcp_fair.export_fair_bundle_files(nb_dict=nb, nb_filename="nb.ipynb", output_dir=bundle, output_files=[csv_out], workspace_root=ws)
            paper = ws / "paper"
            mcp_quarto.scaffold_quarto_manuscript(bundle, paper, journal="joss", workspace_root=ws)

            p_ok = subprocess.run(
                [sys.executable, str(CLI_PATH), "audit-paper", str(paper), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(json.loads(p_ok.stdout)["verdict"], "VERIFIED")

            # Introduce orphan citation + tamper output
            qmd = paper / "index.qmd"
            qmd.write_text(qmd.read_text(encoding="utf-8") + "\nSegún @fake_author_2029.\n", encoding="utf-8")
            (paper / "data" / "metrics.csv").write_text("dept,val\nBO-L,999\n", encoding="utf-8")

            p_fail = subprocess.run(
                [sys.executable, str(CLI_PATH), "audit-paper", str(paper), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_fail.returncode, 1)
            fail_res = json.loads(p_fail.stdout)
            self.assertEqual(fail_res["verdict"], "REJECT")
            codes = {f["code"] for f in fail_res["findings"]}
            self.assertIn("ORPHAN_CITATION", codes)
            self.assertIn("OUTPUT_HASH_DRIFT", codes)

    def test_vovk_wang_evalue_calibrator(self) -> None:
        # e(p) = 0.5 * p^(-0.5); for [0.001, 0.002], E_1 ~ 15.81, E_2 ~ 11.18 -> E_cum ~ 176.78 >= 20
        strong = critic_mod.compute_vovk_wang_evalue([0.001, 0.002], alpha=0.05, kappa=0.5)
        expected_e = (0.5 * (0.001 ** -0.5)) * (0.5 * (0.002 ** -0.5))
        self.assertAlmostEqual(strong["e_cumulative"], expected_e, places=3)
        self.assertTrue(strong["reject_h0_anytime_valid"])
        self.assertAlmostEqual(strong["ville_threshold"], 20.0)

        weak = critic_mod.compute_vovk_wang_evalue([0.4, 0.5], alpha=0.05, kappa=0.5)
        self.assertFalse(weak["reject_h0_anytime_valid"])
        self.assertTrue(math.isfinite(weak["log10_e"]))

        with self.assertRaises(ValueError):
            critic_mod.compute_vovk_wang_evalue([])
        with self.assertRaises(ValueError):
            critic_mod.compute_vovk_wang_evalue([1.2])

        p_cli = subprocess.run(
            [sys.executable, str(CLI_PATH), "evalue-check", "--pvalues", "0.001,0.002", "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertTrue(json.loads(p_cli.stdout)["reject_h0_anytime_valid"])


if __name__ == "__main__":
    unittest.main()
