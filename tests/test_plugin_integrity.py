"""Structural & portability tests for the Antigravity plugin bundle."""

from __future__ import annotations

import json
import os
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = REPO_ROOT / "plugin"
SCIENCE_SKILLS_DIR = Path("/workspace/.gemini-cfg/.gemini/config/plugins/science/skills")

MAX_CONTEXT_BYTES = 24000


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

        # Verify all 20 data-shield-mcp tools are listed
        ds_tools = set(servers["data-shield-mcp"]["tools"].keys()) - {"*"}
        self.assertEqual(len(ds_tools), 20)
        for fair_tool in ("set_fair_metadata", "audit_fair_notebook", "export_fair_bundle", "verify_reproducibility"):
            self.assertIn(fair_tool, ds_tools)

    def test_skills_under_budget_and_no_science_collision(self) -> None:
        skills_root = PLUGIN_DIR / "skills"
        skill_dirs = [p for p in skills_root.iterdir() if p.is_dir()]
        self.assertGreaterEqual(len(skill_dirs), 17)

        science_names: set[str] = set()
        if SCIENCE_SKILLS_DIR.exists():
            for p in SCIENCE_SKILLS_DIR.iterdir():
                if p.is_dir():
                    science_names.add(p.name)
                    science_names.add(p.name.replace("_", "-"))

        for sdir in skill_dirs:
            skill_md = sdir / "SKILL.md"
            self.assertTrue(skill_md.exists(), msg=f"Missing SKILL.md in {sdir}")
            size = skill_md.stat().st_size
            self.assertLess(size, MAX_CONTEXT_BYTES, msg=f"{skill_md} exceeds {MAX_CONTEXT_BYTES} bytes ({size})")
            fm = _parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            self.assertEqual(fm.get("name"), sdir.name, msg=f"Frontmatter name mismatch in {skill_md}")
            self.assertNotIn(sdir.name, science_names, msg=f"Skill '{sdir.name}' collides with science plugin")

        rules_size = (PLUGIN_DIR / "rules" / "AGENTS.md").stat().st_size
        self.assertLess(rules_size, MAX_CONTEXT_BYTES)

    def test_agent_skill_references_resolve_and_no_hardcoded_user_paths(self) -> None:
        for agent_file in (PLUGIN_DIR / "agents").glob("*.md"):
            fm = _parse_frontmatter(agent_file.read_text(encoding="utf-8"))
            skills = fm.get("skills", [])
            self.assertIsInstance(skills, list)
            for rel in skills:  # type: ignore[union-attr]
                self.assertTrue((PLUGIN_DIR / str(rel) / "SKILL.md").exists(), msg=f"{agent_file.name} missing skill {rel}")

        forbidden_prefix = "/home/" + "andreschirinos"
        for fpath in REPO_ROOT.rglob("*"):
            if ".git" in fpath.parts or "__pycache__" in fpath.parts or not fpath.is_file():
                continue
            if fpath.suffix in (".md", ".json", ".sh", ".py", ".toml"):
                text = fpath.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn(forbidden_prefix, text, msg=f"Hardcoded path left in {fpath}")


if __name__ == "__main__":
    unittest.main()
