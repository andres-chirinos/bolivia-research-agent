"""Structural, portability, agentskills.io hygiene & multi-harness config tests."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = REPO_ROOT / "plugin"
SCIENCE_SKILLS_DIR = Path("/workspace/.gemini-cfg/.gemini/config/plugins/science/skills")

MAX_CONTEXT_BYTES = 24000
MAX_SKILL_LINES = 500


def _parse_frontmatter(md_text: str) -> dict[str, object]:
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}
    fm: dict[str, object] = {}
    current_list_key: str | None = None
    for ln in lines[1:end]:
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key:
            lst = fm.setdefault(current_list_key, [])
            assert isinstance(lst, list)
            lst.append(stripped[2:].strip())
            continue
        if ln.startswith((" ", "\t")):
            continue
        if ":" in ln:
            k, _, v = ln.partition(":")
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if not val:
                current_list_key = key
                fm.setdefault(key, [])
            else:
                current_list_key = None
                fm[key] = val
    return fm


class TestPluginIntegrity(unittest.TestCase):
    def test_plugin_manifest_and_logo(self) -> None:
        pj = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(pj["name"], "bolivia-research-agent")
        self.assertEqual(pj["version"], "1.3.0")
        self.assertTrue(pj.get("logo"))
        self.assertTrue((PLUGIN_DIR / pj["logo"]).exists())

    def test_mcp_config_portable_and_launchers_executable(self) -> None:
        raw = (PLUGIN_DIR / "mcp_config.json").read_text(encoding="utf-8")
        self.assertNotIn("/home/", raw)
        self.assertNotIn("/Users/", raw)
        cfg = json.loads(raw)
        servers = cfg.get("mcpServers", {})
        self.assertEqual(set(servers.keys()), {"data-shield-mcp", "datamesh-mcp", "notebooklm-mcp"})
        for name, spec in servers.items():
            self.assertEqual(spec["command"], "sh", msg=f"{name} must use portable 'sh' launcher")
            launcher = PLUGIN_DIR / spec["args"][0]
            self.assertTrue(launcher.exists(), msg=f"Missing launcher for {name}: {launcher}")
            self.assertTrue(os.access(launcher, os.X_OK), msg=f"Launcher not executable: {launcher}")

        # Verify all 22 data-shield-mcp tools are listed
        ds_tools = set(servers["data-shield-mcp"]["tools"].keys()) - {"*"}
        self.assertEqual(len(ds_tools), 22)
        for fair_tool in (
            "set_fair_metadata",
            "audit_fair_notebook",
            "export_fair_bundle",
            "verify_reproducibility",
            "inspect_notebook_for_critic",
            "export_quarto_manuscript",
        ):
            self.assertIn(fair_tool, ds_tools)

    def test_skills_under_budget_hygiene_and_no_science_collision(self) -> None:
        skills_root = PLUGIN_DIR / "skills"
        skill_dirs = [p for p in skills_root.iterdir() if p.is_dir()]
        self.assertGreaterEqual(len(skill_dirs), 20)
        for expected in (
            "fair-deep-research",
            "quarto-fair-papers",
            "scientific-critic",
            "datosbolivia-datamesh",
            "fair-research-notebooks",
        ):
            self.assertTrue((skills_root / expected / "SKILL.md").exists(), msg=f"Missing expected skill {expected}")

        for script_rel in (
            "fair-deep-research/scripts/deep_research_dossier.py",
            "quarto-fair-papers/scripts/quarto_paper_tools.py",
            "scientific-critic/scripts/critic_audit.py",
        ):
            spath = skills_root / script_rel
            self.assertTrue(spath.exists(), msg=f"Missing script {spath}")
            self.assertTrue(os.access(spath, os.X_OK), msg=f"Script not executable: {spath}")

        science_names: set[str] = set()
        if SCIENCE_SKILLS_DIR.exists():
            for p in SCIENCE_SKILLS_DIR.iterdir():
                if p.is_dir():
                    science_names.add(p.name)
                    science_names.add(p.name.replace("_", "-"))

        for sdir in skill_dirs:
            skill_md = sdir / "SKILL.md"
            self.assertTrue(skill_md.exists(), msg=f"Missing SKILL.md in {sdir}")
            raw_md = skill_md.read_text(encoding="utf-8")
            size = skill_md.stat().st_size
            line_count = len(raw_md.splitlines())
            self.assertLess(size, MAX_CONTEXT_BYTES, msg=f"{skill_md} exceeds {MAX_CONTEXT_BYTES} bytes ({size})")
            self.assertLessEqual(line_count, MAX_SKILL_LINES, msg=f"{skill_md} exceeds {MAX_SKILL_LINES} lines ({line_count})")

            fm = _parse_frontmatter(raw_md)
            self.assertEqual(fm.get("name"), sdir.name, msg=f"Frontmatter name mismatch in {skill_md}")
            self.assertNotIn("tools", fm, msg=f"Non-spec top-level 'tools' field in {skill_md}")
            self.assertNotIn("type", fm, msg=f"Non-spec top-level 'type' field in {skill_md}")
            self.assertNotIn(sdir.name, science_names, msg=f"Skill '{sdir.name}' collides with science plugin")

            # agentskills.io hygiene: no auxiliary .md files sitting directly at skill root
            extra_mds = [p.name for p in sdir.glob("*.md") if p.name != "SKILL.md"]
            self.assertEqual(extra_mds, [], msg=f"Stray markdown files in skill root {sdir}: {extra_mds}")

        rules_size = (PLUGIN_DIR / "rules" / "AGENTS.md").stat().st_size
        self.assertLess(rules_size, MAX_CONTEXT_BYTES)

    def test_agents_and_critic_separation(self) -> None:
        agent_files = list((PLUGIN_DIR / "agents").glob("*.md"))
        self.assertGreaterEqual(len(agent_files), 6)
        critic_file = PLUGIN_DIR / "agents" / "scientific-critic-agent.md"
        self.assertTrue(critic_file.exists())
        critic_text = critic_file.read_text(encoding="utf-8")
        self.assertIn("solo lectura", critic_text.lower())

        for agent_file in agent_files:
            fm = _parse_frontmatter(agent_file.read_text(encoding="utf-8"))
            skills = fm.get("skills", [])
            self.assertIsInstance(skills, list)
            for rel in skills:  # type: ignore[union-attr]
                self.assertTrue((PLUGIN_DIR / str(rel) / "SKILL.md").exists(), msg=f"{agent_file.name} missing skill {rel}")

    def test_multi_harness_configs_and_no_stale_references(self) -> None:
        claude_pj = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(claude_pj["name"], "bolivia-research-agent")

        codex_pj = json.loads((REPO_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        cursor_pj = json.loads((REPO_ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
        for pj in (codex_pj, cursor_pj):
            self.assertEqual(pj["name"], "bolivia-research-agent")
            self.assertEqual(pj["skills"], "./plugin/skills")

        mkt = json.loads((REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(mkt["name"], "bolivia-research-agent")
        self.assertEqual(mkt["plugins"][0]["source"]["path"], "./")
        self.assertFalse((REPO_ROOT / "plugin.json").exists(), msg="Root plugin.json would collide with plugin/plugin.json")

        mcp_root = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(set(mcp_root["mcpServers"].keys()), {"data-shield-mcp", "datamesh-mcp", "notebooklm-mcp"})
        for spec in mcp_root["mcpServers"].values():
            self.assertNotIn("tools", spec)
            self.assertIn("${CLAUDE_PLUGIN_ROOT}", spec["args"][0])

        gem_ext = json.loads((REPO_ROOT / "gemini-extension.json").read_text(encoding="utf-8"))
        self.assertEqual(gem_ext["contextFileName"], "GEMINI.md")
        for spec in gem_ext["mcpServers"].values():
            self.assertIn("${extensionPath}", spec["args"][0])

        opencode_cfg = json.loads((REPO_ROOT / "opencode.json").read_text(encoding="utf-8"))
        for spec in opencode_cfg["mcp"].values():
            self.assertEqual(spec["type"], "local")
            self.assertIsInstance(spec["command"], list)

        cursor_mcp = json.loads((REPO_ROOT / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(set(cursor_mcp["mcpServers"].keys()), {"data-shield-mcp", "datamesh-mcp", "notebooklm-mcp"})
        self.assertTrue((REPO_ROOT / ".cursor" / "rules" / "bolivia-fair-research.mdc").exists())
        self.assertTrue((REPO_ROOT / ".codex" / "config.toml.example").exists())
        for doc in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
            self.assertTrue((REPO_ROOT / doc).exists())

        setup_sh = REPO_ROOT / "scripts" / "setup.sh"
        self.assertTrue(setup_sh.exists())

        forbidden_prefix = "/home/" + "andreschirinos"
        for fpath in REPO_ROOT.rglob("*"):
            if ".git" in fpath.parts or "__pycache__" in fpath.parts or not fpath.is_file():
                continue
            if fpath.suffix in (".md", ".json", ".sh", ".py", ".toml", ".mdc"):
                text = fpath.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn(forbidden_prefix, text, msg=f"Hardcoded path left in {fpath}")
                if fpath.parent.name != "tests" and "tests" not in fpath.parts:
                    self.assertNotIn("literature-search-pubmed", text, msg=f"Stale skill name in {fpath}")


if __name__ == "__main__":
    unittest.main()
