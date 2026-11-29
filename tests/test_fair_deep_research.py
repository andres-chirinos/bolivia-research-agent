"""Unit & CLI tests for plugin/skills/fair-deep-research/scripts/deep_research_dossier.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI_PATH = (
    Path(__file__).resolve().parents[1]
    / "plugin"
    / "skills"
    / "fair-deep-research"
    / "scripts"
    / "deep_research_dossier.py"
)


class TestFairDeepResearch(unittest.TestCase):
    def test_init_merge_verify_and_security_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            res_dir = ws / "research"
            dossier_dir = ws / "dossier"

            # 1. init-tracks
            p_init = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "init-tracks",
                    str(res_dir),
                    "--topic",
                    "Sismos y vulnerabilidad urbana en La Paz",
                    "--track",
                    "datamesh:Datos sísmicos y censales",
                    "--track",
                    "literatura:Literatura sismológica en OpenAlex",
                    "--track",
                    "normativa:Boletines y normativa municipal",
                    "--budget",
                    "10",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            init_out = json.loads(p_init.stdout)
            self.assertEqual(len(init_out["tracks"]), 3)
            self.assertTrue((res_dir / "research_plan.json").is_file())

            tracks_dir = res_dir / "tracks"
            # Populate track 1: empirical + restricted x-policy payload + duplicate URL
            t1 = {
                "slug": "datamesh",
                "angle": "Datos sísmicos y censales",
                "budget_max_calls": 10,
                "status": "completed",
                "empirical": True,
                "sources": [
                    {
                        "id": "sismos-bo",
                        "title": "Observatorio San Calixto",
                        "triad": "bolivia:sismos:sismology",
                        "url": "https://datosbolivia.github.io/raw/nodes/sismos/index.md",
                        "x-policy": "allow_all",
                    },
                    {
                        "id": "censo-priv",
                        "title": "Censo 2024 Microdatos",
                        "triad": "bolivia:censo-2024:personas",
                        "x-policy": "zero_microdata",
                        "microdata_rows": [{"ci": "99999", "edad": 33}],
                    },
                ],
                "findings": [
                    {
                        "claim": "Se registraron 142 eventos históricos catalogados en región andina",
                        "quote": "COUNT(*) = 142",
                        "quantitative": True,
                        "source": "bolivia:sismos:sismology",
                    }
                ],
                "unresolved": [],
            }
            # Populate track 2: duplicate URL deduplication + DOI
            t2 = {
                "slug": "literatura",
                "angle": "Literatura sismológica en OpenAlex",
                "budget_max_calls": 10,
                "status": "completed",
                "empirical": False,
                "sources": [
                    {
                        "id": "obs-dup",
                        "title": "Observatorio San Calixto (mirror)",
                        "url": "https://datosbolivia.github.io/raw/nodes/sismos/index.md/",
                    },
                    {
                        "id": "andes-2023",
                        "title": "Andean Seismic Hazard Analysis",
                        "doi": "10.1000/andes.2023",
                        "author": "Quispe, M.",
                        "year": "2023",
                    },
                ],
                "findings": [
                    {
                        "claim": "La atenuación sísmica varía entre Altiplano y Subandino",
                        "source": "10.1000/andes.2023",
                    }
                ],
                "unresolved": [],
            }
            # Populate track 3: cancelled_straggler -> auto Unresolved
            t3 = {
                "slug": "normativa",
                "angle": "Boletines y normativa municipal",
                "budget_max_calls": 10,
                "status": "cancelled_straggler",
                "empirical": False,
                "sources": [],
                "findings": [],
                "unresolved": ["Ordenanza municipal 2025 pendiente de verificación en gaceta oficial."],
            }
            (tracks_dir / "datamesh.json").write_text(json.dumps(t1), encoding="utf-8")
            (tracks_dir / "literatura.json").write_text(json.dumps(t2), encoding="utf-8")
            (tracks_dir / "normativa.json").write_text(json.dumps(t3), encoding="utf-8")

            # 2. merge
            p_merge = subprocess.run(
                [
                    sys.executable,
                    str(CLI_PATH),
                    "merge",
                    str(tracks_dir),
                    "--out",
                    str(dossier_dir),
                    "--title",
                    "Riesgo Sísmico en La Paz",
                    "--summary",
                    "Síntesis multi-pista sobre registros sísmicos históricos y restricciones censales. Se requiere revisión estadística antes de modelar.",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            merge_out = json.loads(p_merge.stdout)
            # 4 raw sources -> deduplicated to 3
            self.assertEqual(merge_out["sources"], 3)
            self.assertTrue(merge_out["requires_critic_review"])
            self.assertGreaterEqual(merge_out["unresolved"], 2)

            # Restricted microdata payload stripped cleanly
            fair_sources_text = (dossier_dir / "fair_sources.json").read_text(encoding="utf-8")
            self.assertNotIn("99999", fair_sources_text)
            self.assertNotIn("microdata_rows", fair_sources_text)

            # 3. verify passes without --strict-critic when critic_verdict is PENDING
            p_ver = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify", str(dossier_dir), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(json.loads(p_ver.stdout)["valid"])

            # With --strict-critic it MUST fail while critic_verdict is PENDING
            p_strict_fail = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify", str(dossier_dir), "--strict-critic", "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_strict_fail.returncode, 1)

            # Approve critic_verdict in dossier_manifest.json -> --strict-critic passes
            manifest_p = dossier_dir / "dossier_manifest.json"
            manifest_obj = json.loads(manifest_p.read_text(encoding="utf-8"))
            manifest_obj["critic_verdict"] = "VERIFIED"
            manifest_p.write_text(json.dumps(manifest_obj, indent=2), encoding="utf-8")
            p_strict_ok = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify", str(dossier_dir), "--strict-critic", "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(json.loads(p_strict_ok.stdout)["valid"])

            # 4. Tamper tests: orphan citation + missing Unresolved + SHA drift
            md_p = dossier_dir / "dossier.md"
            orig_md = md_p.read_text(encoding="utf-8")
            md_p.write_text(orig_md + "\nVer @inventado_9999.\n", encoding="utf-8")
            p_tamper = subprocess.run(
                [sys.executable, str(CLI_PATH), "verify", str(dossier_dir), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_tamper.returncode, 1)
            errs = json.loads(p_tamper.stdout)["errors"]
            self.assertTrue(any("Orphan citation" in e for e in errs))
            self.assertTrue(any("SHA-256 mismatch" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
