#!/usr/bin/env python3
"""Standalone pure-stdlib Scientific Critic CLI for notebooks, Quarto papers, and POPPER e-values."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import re
import sys
import tokenize
import io
from pathlib import Path
from typing import Any

_HARDCODED_PATH_STR_RE = re.compile(r"^(?:/home/[^/\s]+/|/Users/[^/\s]+/|[A-Za-z]:\\Users\\[^\\\s]+\\|/tmp/)")
_DF_NAME_RE = re.compile(r"^(?:df|data|frame|table)(?:$|_)|_(?:df|data|frame|table)$", re.IGNORECASE)
_OPEN_LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "MIT", "Apache-2.0", "BSD-3-Clause", "BSD-2-Clause", "ODbL-1.0", "GPL-3.0", "LGPL-3.0", "MPL-2.0"}
_DOI_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_TRIAD_3_RE = re.compile(r"^[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$")
_CITEKEY_IN_QMD_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z][A-Za-z0-9_:-]*)")
_CROSSREF_PREFIXES = ("fig-", "tbl-", "eq-", "sec-", "lst-", "thm-", "lem-", "cor-", "prp-", "cnj-", "def-", "exm-", "exr-")
_EMBED_SHORTCODE_RE = re.compile(r"\{\{<\s*embed\s+([^\s#>]+)")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def _strip_ipython_magics(code: str) -> str:
    return "\n".join(
        (line[: len(line) - len(line.lstrip())] + "# __magic__: " + line.lstrip())
        if line.lstrip().startswith(("%", "!"))
        else line
        for line in code.splitlines()
    )


def _eval_str_concat(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        l = _eval_str_concat(node.left)
        r = _eval_str_concat(node.right)
        if l is not None and r is not None:
            return l + r
    return None


def _is_silent_except(handler: ast.ExceptHandler) -> bool:
    for stmt in handler.body:
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
            continue
        return False
    return True


def audit_notebook_critic(nb_path: Path) -> dict[str, Any]:
    """Run adversarial forensic review on a Jupyter notebook and emit structured findings."""
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cells = nb.get("cells", [])
    fair = (nb.get("metadata") or {}).get("fair") or {}
    findings: list[dict[str, str]] = []

    def add(severity: str, code: str, message: str, fix: str) -> None:
        findings.append({"severity": severity, "code": code, "message": message, "fix": fix})

    # 1. Execution & AST forensics
    exec_counts: list[int] = []
    non_empty_code = 0
    md_all: list[str] = []

    for idx, cell in enumerate(cells):
        src = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else str(cell.get("source") or "")
        if cell.get("cell_type") == "markdown":
            md_all.append(src)
            continue
        if cell.get("cell_type") != "code" or not src.strip():
            continue

        non_empty_code += 1
        ec = cell.get("execution_count")
        if not isinstance(ec, int) or ec <= 0:
            add("BLOCKER", "UNEXECUTED_CELL", f"Code cell {idx} has no execution_count.", "Run full top-to-bottom execution (verify_reproducibility / execute).")
        else:
            exec_counts.append(ec)

        for out in cell.get("outputs", []):
            if isinstance(out, dict) and out.get("output_type") == "error":
                add("BLOCKER", "CELL_ERROR", f"Code cell {idx} recorded error '{out.get('ename')}'.", "Fix exception and re-execute cleanly.")

        try:
            tree = ast.parse(_strip_ipython_magics(src))
        except SyntaxError as exc:
            add("BLOCKER", "SYNTAX_ERROR", f"Code cell {idx} has invalid Python syntax: {exc.msg}.", "Fix syntax error.")
            continue

        for node in ast.walk(tree):
            sval = _eval_str_concat(node)
            if sval is not None and _HARDCODED_PATH_STR_RE.search(sval):
                add("MAJOR", "NON_PORTABLE_PATH", f"Code cell {idx} references local path '{sval[:50]}'.", "Use '../data/...', HTTPS URL, or DataMesh triad.")
            if isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Name) and fn.id == "print":
                    for arg in node.args:
                        if isinstance(arg, ast.Name) and _DF_NAME_RE.match(arg.id):
                            add("MINOR", "RAW_DF_PRINT", f"Code cell {idx} calls print({arg.id}).", "Leave DataFrame variable as last expression instead of print().")
                if isinstance(fn, ast.Attribute) and fn.attr == "expanduser":
                    add("MAJOR", "NON_PORTABLE_PATH", f"Code cell {idx} uses expanduser().", "Avoid user home directory dependencies.")
            if isinstance(node, ast.ExceptHandler) and _is_silent_except(node) and "get_ipython" not in src:
                add("BLOCKER", "SILENT_EXCEPT", f"Code cell {idx} swallows exceptions via silent except:pass.", "Log or surface errors explicitly instead of swallowing them.")

    if non_empty_code == 0:
        add("BLOCKER", "NO_CODE_CELLS", "Notebook contains zero non-empty code cells.", "Add reproducible analysis code cells.")
    elif exec_counts != sorted(exec_counts) or len(set(exec_counts)) != len(exec_counts):
        add("BLOCKER", "NON_MONOTONIC_EXECUTION", f"Execution counts are non-monotonic: {exec_counts}.", "Restart kernel and re-run all cells sequentially 1..N.")

    # 2. Metadata, Controls & Provenance checks
    lic = str(fair.get("license", "")).strip()
    if lic not in _OPEN_LICENSES:
        add("BLOCKER", "INVALID_LICENSE", f"License '{lic or '<missing>'}' is not an approved open SPDX license.", "Set an approved SPDX license (e.g. CC-BY-4.0, MIT).")

    sources = fair.get("sources") if isinstance(fair.get("sources"), list) else []
    valid_sources = [
        s for s in sources
        if isinstance(s, dict) and (_URL_RE.match(str(s.get("url", ""))) or _TRIAD_3_RE.match(str(s.get("triad", ""))) or _DOI_RE.match(str(s.get("doi", ""))))
    ]
    if not valid_sources:
        add("BLOCKER", "UNVERIFIABLE_SOURCES", "No source in metadata.fair.sources has a valid URL, DOI, or 3-part DataMesh triad.", "Register real sources with URL, DOI, or triad.")

    md_lower = "\n".join(md_all).lower()
    if not any(tok in md_lower for tok in ("control", "falsif", "e-value", "limitaci", "limitation", "validez", "validity")):
        add("MAJOR", "MISSING_CONTROLS_OR_VALIDITY", "Markdown lacks explicit controls, falsification, or validity threat discussion.", "Document positive/negative controls and threats to validity.")

    severities = {f["severity"] for f in findings}
    if "BLOCKER" in severities:
        verdict = "REJECT"
    elif "MAJOR" in severities:
        verdict = "REVISE"
    else:
        verdict = "VERIFIED"

    return {
        "target": str(nb_path),
        "verdict": verdict,
        "code_cells": non_empty_code,
        "executed_cells": len(exec_counts),
        "finding_counts": {
            "BLOCKER": sum(1 for f in findings if f["severity"] == "BLOCKER"),
            "MAJOR": sum(1 for f in findings if f["severity"] == "MAJOR"),
            "MINOR": sum(1 for f in findings if f["severity"] == "MINOR"),
        },
        "findings": findings,
    }


def audit_paper_critic(paper_dir: Path) -> dict[str, Any]:
    """Audit a Quarto manuscript directory for orphan citekeys, missing embeds, and hash drift."""
    pdir = paper_dir.resolve()
    findings: list[dict[str, str]] = []

    def add(severity: str, code: str, message: str, fix: str) -> None:
        findings.append({"severity": severity, "code": code, "message": message, "fix": fix})

    for fname in ("_quarto.yml", "index.qmd", "references.bib", "execution_manifest.json"):
        if not (pdir / fname).exists():
            add("BLOCKER", "MISSING_MANUSCRIPT_FILE", f"Missing required file: {fname}.", "Re-run quarto_paper_tools.py scaffold.")

    bib_keys: set[str] = set()
    if (pdir / "references.bib").exists():
        bib_keys = set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", (pdir / "references.bib").read_text(encoding="utf-8")))

    if (pdir / "index.qmd").exists():
        qmd = (pdir / "index.qmd").read_text(encoding="utf-8")
        non_code = re.sub(r"```.*?```", "", qmd, flags=re.DOTALL)
        for m in _CITEKEY_IN_QMD_RE.finditer(non_code):
            ck = m.group(1)
            if not ck.startswith(_CROSSREF_PREFIXES) and ck not in bib_keys:
                add("BLOCKER", "ORPHAN_CITATION", f"Citation '@{ck}' in index.qmd does not exist in references.bib.", "Add verified BibTeX entry or remove ungrounded citation.")
        embeds = _EMBED_SHORTCODE_RE.findall(qmd)
        if not embeds:
            add("MAJOR", "NO_NOTEBOOK_EMBED", "index.qmd has no {{< embed ... >}} shortcode linking executable evidence.", "Embed the verified notebook cells.")
        for rel_emb in embeds:
            if not (pdir / rel_emb).exists():
                add("BLOCKER", "MISSING_EMBED_TARGET", f"Embedded notebook '{rel_emb}' missing.", "Copy verified notebook into paper directory.")

    em_path = pdir / "execution_manifest.json"
    if em_path.exists():
        em = json.loads(em_path.read_text(encoding="utf-8"))
        nb_info = em.get("notebook", {})
        nb_rel = str(nb_info.get("path", "") or "")
        nb_sha = str(nb_info.get("sha256", "") or "")
        if nb_rel and (pdir / nb_rel).exists():
            if nb_sha and _sha256_file(pdir / nb_rel) != nb_sha:
                add("BLOCKER", "NOTEBOOK_HASH_DRIFT", f"Notebook SHA-256 differs from execution_manifest.json ({nb_rel}).", "Re-export FAIR bundle and re-scaffold Quarto paper.")
            nb_res = audit_notebook_critic(pdir / nb_rel)
            for f in nb_res["findings"]:
                findings.append({**f, "message": f"[Embedded notebook] {f['message']}"})
        for out_item in em.get("outputs", []):
            if not isinstance(out_item, dict) or out_item.get("bundled") is False:
                continue
            rel = str(out_item.get("path", "") or "")
            sha = str(out_item.get("sha256", "") or "")
            if rel and sha:
                fpath = pdir / rel
                if not fpath.exists() or _sha256_file(fpath) != sha:
                    add("BLOCKER", "OUTPUT_HASH_DRIFT", f"Output '{rel}' missing or SHA-256 drifted from execution_manifest.json.", "Regenerate outputs cleanly.")

    severities = {f["severity"] for f in findings}
    verdict = "REJECT" if "BLOCKER" in severities else ("REVISE" if "MAJOR" in severities else "VERIFIED")
    return {
        "target": str(pdir),
        "verdict": verdict,
        "finding_counts": {
            "BLOCKER": sum(1 for f in findings if f["severity"] == "BLOCKER"),
            "MAJOR": sum(1 for f in findings if f["severity"] == "MAJOR"),
            "MINOR": sum(1 for f in findings if f["severity"] == "MINOR"),
        },
        "findings": findings,
    }


def compute_vovk_wang_evalue(pvalues: list[float], alpha: float = 0.05, kappa: float = 0.5) -> dict[str, Any]:
    """Compute anytime-valid sequential e-values via Vovk-Wang calibrator e(p) = kappa * p^(kappa - 1)."""
    if not pvalues:
        raise ValueError("Provide at least one p-value.")
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha must be in (0, 1).")
    if not (0.0 < kappa < 1.0):
        raise ValueError("kappa must be in (0, 1).")

    e_cum = 1.0
    max_e = 1.0
    steps: list[dict[str, float]] = []
    threshold = 1.0 / alpha

    for idx, p in enumerate(pvalues, start=1):
        if p < 0.0 or p > 1.0:
            raise ValueError(f"p-value at index {idx} out of [0, 1]: {p}")
        p_clamped = max(p, 1e-12)
        e_i = kappa * (p_clamped ** (kappa - 1.0))
        e_cum *= e_i
        max_e = max(max_e, e_cum)
        steps.append({"step": idx, "p_value": p, "e_value": round(e_i, 6), "e_cumulative": round(e_cum, 6)})

    return {
        "method": "Vovk-Wang anytime-valid calibrator (POPPER sequential control)",
        "kappa": kappa,
        "alpha": alpha,
        "ville_threshold": round(threshold, 6),
        "e_cumulative": round(e_cum, 6),
        "max_e_cumulative": round(max_e, 6),
        "log10_e": round(math.log10(max(e_cum, 1e-300)), 6),
        "reject_h0_anytime_valid": max_e >= threshold,
        "steps": steps,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Independent Scientific Critic forensic & refutation CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_nb = sub.add_parser("audit-notebook", help="Adversarial AST, execution, and FAIR audit of a .ipynb notebook")
    p_nb.add_argument("notebook")
    p_nb.add_argument("--json", action="store_true")

    p_pp = sub.add_parser("audit-paper", help="Audit a Quarto manuscript directory")
    p_pp.add_argument("paper_dir")
    p_pp.add_argument("--json", action="store_true")

    p_ev = sub.add_parser("evalue-check", help="Evaluate sequential p-values via anytime-valid Vovk-Wang e-values")
    p_ev.add_argument("--pvalues", required=True, help="Comma-separated p-values (e.g. 0.01,0.04,0.002)")
    p_ev.add_argument("--alpha", type=float, default=0.05)
    p_ev.add_argument("--kappa", type=float, default=0.5)
    p_ev.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "audit-notebook":
        res = audit_notebook_critic(Path(args.notebook))
        print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"{res['verdict']}: {res['finding_counts']}")
        return 0 if res["verdict"] == "VERIFIED" else 1
    if args.command == "audit-paper":
        res = audit_paper_critic(Path(args.paper_dir))
        print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"{res['verdict']}: {res['finding_counts']}")
        return 0 if res["verdict"] == "VERIFIED" else 1
    if args.command == "evalue-check":
        pvals = [float(x.strip()) for x in args.pvalues.split(",") if x.strip()]
        res = compute_vovk_wang_evalue(pvals, alpha=args.alpha, kappa=args.kappa)
        print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"E_cum={res['e_cumulative']} (reject={res['reject_h0_anytime_valid']})")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
