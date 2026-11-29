#!/usr/bin/env python3
"""Standalone pure-stdlib CLI for scaffolding and verifying Quarto FAIR manuscripts.

Mirrors `data_shield_mcp.quarto` with zero external Python dependencies so it works
from any installed plugin directory or external workspace.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

JOURNAL_EXTENSIONS: dict[str, dict[str, str]] = {
    "default": {
        "extension": "",
        "format_key": "pdf",
        "install_cmd": "# Built-in Quarto manuscript formats (html, pdf, docx, jats)",
    },
    "arxiv": {
        "extension": "quarto-journals/arxiv",
        "format_key": "arxiv-pdf",
        "install_cmd": "quarto add quarto-journals/arxiv",
    },
    "joss": {
        "extension": "quarto-journals/joss",
        "format_key": "joss-pdf",
        "install_cmd": "quarto add quarto-journals/joss",
    },
    "plos": {
        "extension": "quarto-journals/plos",
        "format_key": "plos-pdf",
        "install_cmd": "quarto add quarto-journals/plos",
    },
    "elsevier": {
        "extension": "quarto-journals/elsevier",
        "format_key": "elsevier-pdf",
        "install_cmd": "quarto add quarto-journals/elsevier",
    },
    "springer": {
        "extension": "quarto-journals/springer",
        "format_key": "springer-pdf",
        "install_cmd": "quarto add quarto-journals/springer",
    },
}

_CITEKEY_IN_QMD_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z][A-Za-z0-9_:-]*)")
_CROSSREF_PREFIXES = ("fig-", "tbl-", "eq-", "sec-", "lst-", "thm-", "lem-", "cor-", "prp-", "cnj-", "def-", "exm-", "exr-")
_EMBED_SHORTCODE_RE = re.compile(r"\{\{<\s*embed\s+([^\s#>]+)")
_DOI_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
_TRIAD_3_RE = re.compile(r"^[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$")


@dataclass(frozen=True)
class QuartoScaffoldResult:
    output_dir: str
    journal: str
    notebook_relpath: str
    citekeys: tuple[str, ...]
    files_written: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_dir": self.output_dir,
            "journal": self.journal,
            "notebook_relpath": self.notebook_relpath,
            "citekeys": list(self.citekeys),
            "files_written": list(self.files_written),
        }


@dataclass(frozen=True)
class QuartoVerificationReport:
    paper_dir: str
    valid: bool
    checks: tuple[str, ...]
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    citekeys_found: tuple[str, ...]
    verified_hashes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "paper_dir": self.paper_dir,
            "valid": self.valid,
            "checks": list(self.checks),
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "citekeys_found": list(self.citekeys_found),
            "verified_hashes": list(self.verified_hashes),
        }


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z0-9]+", "-", norm).strip("-").lower() or "research-paper"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def _yaml_needs_quotes(text: str) -> bool:
    if text == "" or text.lower() in {"true", "false", "null", "none", "~", "yes", "no", "on", "off"}:
        return True
    if text[0] in "-?:,[]{}#&*!|>'\"%@`" or text[-1].isspace() or text[0].isspace():
        return True
    if any(ch in text for ch in (": ", " #", "\n", "\r", "\t")) or re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text):
        return True
    return False


def _format_yaml_scalar(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    txt = str(val)
    if _yaml_needs_quotes(txt) or ":" in txt or "#" in txt:
        return json.dumps(txt, ensure_ascii=False)
    return txt


def _yaml_dump(obj: Any, indent: int = 0) -> str:
    prefix = " " * indent
    if isinstance(obj, dict):
        if not obj:
            return f"{prefix}{{}}"
        lines: list[str] = []
        for k, v in obj.items():
            ks = _format_yaml_scalar(str(k)) if (":" in str(k) or " " in str(k)) else str(k)
            if isinstance(v, dict):
                lines.append(f"{prefix}{ks}: {{}}" if not v else f"{prefix}{ks}:\n{_yaml_dump(v, indent + 2)}")
            elif isinstance(v, list):
                lines.append(f"{prefix}{ks}: []" if not v else f"{prefix}{ks}:\n{_yaml_dump(v, indent + 2)}")
            else:
                lines.append(f"{prefix}{ks}: {_format_yaml_scalar(v)}")
        return "\n".join(lines)
    if isinstance(obj, list):
        if not obj:
            return f"{prefix}[]"
        lines = []
        for item in obj:
            if isinstance(item, dict):
                if not item:
                    lines.append(f"{prefix}- {{}}")
                else:
                    items = list(item.items())
                    fk, fv = items[0]
                    if isinstance(fv, (dict, list)) and fv:
                        lines.append(f"{prefix}- {fk}:\n{_yaml_dump(fv, indent + 4)}")
                    else:
                        lines.append(f"{prefix}- {fk}: {_format_yaml_scalar(fv)}")
                    for k, v in items[1:]:
                        if isinstance(v, (dict, list)) and v:
                            lines.append(f"{prefix}  {k}:\n{_yaml_dump(v, indent + 4)}")
                        else:
                            lines.append(f"{prefix}  {k}: {_format_yaml_scalar(v)}")
            else:
                lines.append(f"{prefix}- {_format_yaml_scalar(item)}")
        return "\n".join(lines)
    return f"{prefix}{_format_yaml_scalar(obj)}"


def _normalize_sources(raw: Any) -> list[dict[str, str]]:
    if not raw:
        return []
    items = [raw] if isinstance(raw, dict) else (list(raw) if isinstance(raw, list) else [s.strip() for s in str(raw).split(",") if s.strip()])
    now = _utc_now_iso()
    out: list[dict[str, str]] = []
    for idx, item in enumerate(items, start=1):
        if isinstance(item, str):
            u = item if item.startswith(("http://", "https://")) else (f"https://doi.org/{item}" if _DOI_RE.match(item) else "")
            out.append({"id": f"source-{idx}", "title": item, "url": u, "triad": item if _TRIAD_3_RE.match(item) else "", "doi": item if _DOI_RE.match(item) else "", "accessed_at": now})
        elif isinstance(item, dict):
            url = str(item.get("url", "") or "").strip()
            doi = str(item.get("doi", "") or "").strip()
            triad = str(item.get("triad", "") or "").strip()
            if not url and doi and _DOI_RE.match(doi):
                url = f"https://doi.org/{doi}"
            title = str(item.get("title") or item.get("name") or triad or url or doi or f"source-{idx}").strip()
            out.append({"id": str(item.get("id") or _slugify(title)), "title": title, "url": url, "triad": triad, "doi": doi, "accessed_at": str(item.get("accessed_at") or now)})
    return out


def generate_bibtex(sources: list[dict[str, str]], fallback_title: str = "Datos Bolivia Open Research Dataset", year: str | None = None) -> tuple[str, list[str]]:
    yr = (year or _utc_now_iso()[:4])[:4]
    entries: list[str] = []
    keys: list[str] = []
    used: set[str] = set()
    for idx, src in enumerate(sources, start=1):
        base = re.sub(r"[^a-zA-Z0-9_]", "_", _slugify(src.get("id") or src.get("title") or f"source_{idx}")).strip("_")
        if not base or base[0].isdigit():
            base = f"ref_{base}"
        key = base
        n = 2
        while key in used:
            key = f"{base}_{n}"
            n += 1
        used.add(key)
        keys.append(key)
        title = (src.get("title") or key).replace("{", "\\{").replace("}", "\\}").strip()
        url = src.get("url", "").strip()
        doi = src.get("doi", "").strip()
        triad = src.get("triad", "").strip()
        accessed = (src.get("accessed_at") or _utc_now_iso())[:10]
        etype = "article" if doi else "misc"
        lines = [f"@{etype}{{{key},", f"  title = {{{{{title}}}}},", f"  year = {{{yr}}},"]
        if doi:
            lines.append(f"  doi = {{{doi}}},")
        if url:
            lines.append(f"  url = {{{url}}},")
        lines.append(f"  note = {{DataMesh triad: {triad}; accessed {accessed}}}," if triad else f"  note = {{Accessed {accessed}}},")
        lines.append("}")
        entries.append("\n".join(lines))
    if not entries:
        key = "datosbolivia_catalog"
        keys.append(key)
        t = fallback_title.replace("{", "\\{").replace("}", "\\}").strip()
        entries.append(f"@misc{{{key},\n  title = {{{{{t}}}}},\n  author = {{{{Datos Bolivia}}}},\n  year = {{{yr}}},\n  url = {{https://datosbolivia.github.io/llms.txt}},\n}}")
    return "\n\n".join(entries) + "\n", keys


def scaffold_quarto_manuscript(source_path: Path, output_dir: Path, journal: str = "default", include_ojs: bool = False) -> QuartoScaffoldResult:
    j_key = (journal or "default").strip().lower()
    if j_key not in JOURNAL_EXTENSIONS:
        raise ValueError(f"Unsupported journal '{journal}'. Choose from: {', '.join(JOURNAL_EXTENSIONS)}")
    src = source_path.resolve()
    out = output_dir.resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source notebook or FAIR bundle not found: {src}")

    bundle_manifest: dict[str, Any] | None = None
    bundle_dp: dict[str, Any] | None = None
    src_data: list[Path] = []
    if src.is_dir():
        cands = sorted((src / "notebooks").glob("*.ipynb"))
        if not cands:
            raise FileNotFoundError(f"No .ipynb found under {src / 'notebooks'}")
        nb_src = cands[0]
        if (src / "execution_manifest.json").exists():
            bundle_manifest = json.loads((src / "execution_manifest.json").read_text(encoding="utf-8"))
        if (src / "datapackage.json").exists():
            bundle_dp = json.loads((src / "datapackage.json").read_text(encoding="utf-8"))
        if (src / "data").exists():
            src_data = [p for p in sorted((src / "data").iterdir()) if p.is_file()]
    else:
        nb_src = src

    nb_dict = json.loads(nb_src.read_text(encoding="utf-8"))
    raw_fair = nb_dict.get("metadata", {}).get("fair") if isinstance(nb_dict.get("metadata"), dict) else {}
    fair = dict(raw_fair or {})
    title = str(fair.get("title") or nb_src.stem)
    authors = fair.get("authors") if isinstance(fair.get("authors"), list) and fair.get("authors") else ["Bolivia Research Agent"]
    lic = str(fair.get("license") or "CC-BY-4.0")
    kws = fair.get("keywords") if isinstance(fair.get("keywords"), list) else []
    desc = str(fair.get("description") or "Investigación científica reproducible sobre datos abiertos.")
    rq = str(fair.get("research_question") or "Define explicit H0/H1 research question.")
    meth = str(fair.get("methodology") or "Describe observational/experimental/falsification design.")
    updated = str(fair.get("updated_at") or _utc_now_iso())
    sources = _normalize_sources(fair.get("sources"))

    (out / "notebooks").mkdir(parents=True, exist_ok=True)
    (out / "data").mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    nb_dest = out / "notebooks" / nb_src.name
    shutil.copy2(nb_src, nb_dest)
    nb_hash = _sha256_file(nb_dest)
    nb_rel = f"notebooks/{nb_src.name}"
    written.append(nb_dest)

    copied_data: list[dict[str, Any]] = []
    for df_path in src_data:
        d_dest = out / "data" / df_path.name
        if df_path.resolve() != d_dest.resolve():
            shutil.copy2(df_path, d_dest)
        written.append(d_dest)
        copied_data.append({"path": f"data/{d_dest.name}", "bytes": d_dest.stat().st_size, "sha256": _sha256_file(d_dest)})

    if bundle_manifest is None:
        code_cells = [c for c in nb_dict.get("cells", []) if c.get("cell_type") == "code"]
        exec_counts = [c.get("execution_count") for c in code_cells if isinstance(c.get("execution_count"), int)]
        bundle_manifest = {
            "schema_version": "1.0",
            "generated_by": "process:bolivia-research-agent/quarto-cli",
            "generated_at": _utc_now_iso(),
            "notebook": {"path": nb_rel, "sha256": nb_hash, "bytes": nb_dest.stat().st_size, "code_cells": len(code_cells), "executed_cells": len(exec_counts)},
            "inputs": [{"title": s["title"], "triad": s.get("triad", ""), "url": s.get("url", ""), "kind": "remote_source"} for s in sources],
            "outputs": copied_data,
        }
    else:
        bundle_manifest = json.loads(json.dumps(bundle_manifest))
        bundle_manifest.setdefault("notebook", {})["path"] = nb_rel
        bundle_manifest["notebook"]["sha256"] = nb_hash

    em_out = out / "execution_manifest.json"
    em_out.write_text(json.dumps(bundle_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(em_out)

    bib_text, citekeys = generate_bibtex(sources, fallback_title=title, year=updated[:4])
    bib_path = out / "references.bib"
    bib_path.write_text(bib_text, encoding="utf-8")
    written.append(bib_path)

    j_info = JOURNAL_EXTENSIONS[j_key]
    quarto_yml = {
        "project": {"type": "manuscript"},
        "manuscript": {"article": "index.qmd", "notebooks": [{"notebook": nb_rel}]},
        "execute": {"freeze": "auto"},
        "bibliography": "references.bib",
        "format": {"html": {"toc": True, "code-fold": True}, j_info["format_key"]: {"documentclass": "article"} if j_key == "default" else {}, "jats": "default"},
    }
    yml_path = out / "_quarto.yml"
    yml_path.write_text(_yaml_dump(quarto_yml) + "\n", encoding="utf-8")
    written.append(yml_path)

    io_rows = [f"| Notebook | `{nb_rel}` | `{nb_hash}` | `allow_all` |"]
    for inp in bundle_manifest.get("inputs", []):
        loc = inp.get("path") or inp.get("triad") or inp.get("url") or inp.get("title", "")
        io_rows.append(f"| Input | `{loc}` | `{inp.get('sha256') or 'remote-catalog'}` | `{inp.get('x-policy') or 'declared'}` |")
    for out_item in bundle_manifest.get("outputs", []):
        loc = out_item.get("path") or out_item.get("name", "")
        io_rows.append(f"| Output | `{loc}` | `{out_item.get('sha256') or 'metadata-only'}` | `{out_item.get('x-policy') or 'allow_all'}` |")
    if len(io_rows) == 1 and bundle_dp:
        for res in bundle_dp.get("resources", []):
            p = res.get("path", "")
            if p and p != nb_rel:
                io_rows.append(f"| Artifact | `{p}` | `{res.get('hash', '')}` | `{res.get('x-policy', 'allow_all')}` |")

    cite_str = "; ".join(f"@{ck}" for ck in citekeys)
    first_triad = next((s["triad"] for s in sources if s.get("triad")), "bolivia:sismos:sismology")
    qmd_lines = [
        "---",
        _yaml_dump({"title": title, "subtitle": "Manuscrito reproducible respaldado por cuaderno Jupyter FAIR y DataMesh", "author": [{"name": a} for a in authors], "date": updated[:10], "license": lic, "keywords": kws, "abstract": desc}),
        "---",
        "",
        "## 1. Introduction and Research Question",
        "",
        f"**Research question:** {rq}",
        "",
        f"Grounded in sovereign datasets and literature ({cite_str}).",
        "",
        "## 2. Methods, Data Provenance and Controls",
        "",
        f"- **Methodology:** {meth}",
        "",
        "### Verifiable Execution Lineage (Inputs -> Notebook -> Outputs)",
        "",
        "| Role | Artifact / Triad / URI | SHA-256 / Reference | Governance (`x-policy`) |",
        "| :--- | :--- | :--- | :--- |",
        *io_rows,
        "",
        "## 3. Embedded Notebook Evidence",
        "",
        f"{{{{< embed {nb_rel} >}}}}",
        "",
    ]
    if include_ojs:
        qmd_lines.extend([
            "## 4. Interactive DataMesh Visualization (Observable JS)",
            "",
            "```{ojs}",
            f'resourceTriad = "{first_triad}"',
            "md`Fuente interactiva DataMesh configurada: \\`${resourceTriad}\\``",
            "```",
            "",
        ])
    qmd_lines.extend(["## 5. Discussion, Falsification & Limitations", "", "- Summarize positive/negative controls, anytime-valid e-values, and threats to validity.", "- Audit findings before submission with `scientific-critic`.", "", "## References", "", "::: {#refs}", ":::", ""])

    qmd_path = out / "index.qmd"
    qmd_path.write_text("\n".join(qmd_lines), encoding="utf-8")
    written.append(qmd_path)

    ext_path = out / "extensions.md"
    ext_path.write_text(f"# Quarto Journal Extensions & Rendering\n\n- Profile: `{j_key}` (`{j_info['format_key']}`)\n\n```bash\n{j_info['install_cmd']}\nquarto add quarto-ext/lightbox\nquarto render --to {j_info['format_key']}\n```\n", encoding="utf-8")
    written.append(ext_path)

    return QuartoScaffoldResult(output_dir=str(out), journal=j_key, notebook_relpath=nb_rel, citekeys=tuple(citekeys), files_written=tuple(str(p.relative_to(out)) for p in written))


def verify_quarto_manuscript(paper_dir: Path) -> QuartoVerificationReport:
    pdir = paper_dir.resolve()
    checks: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []
    verified_hashes: list[str] = []
    citekeys_found: list[str] = []

    for fname in ("_quarto.yml", "index.qmd", "references.bib", "execution_manifest.json"):
        fpath = pdir / fname
        if fpath.exists() and fpath.is_file():
            checks.append(f"file:{fname}:OK")
        else:
            errors.append(f"Missing required Quarto manuscript file: {fname}")

    bib_keys: set[str] = set()
    if (pdir / "references.bib").exists():
        bib_keys = set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", (pdir / "references.bib").read_text(encoding="utf-8")))
        checks.append(f"references.bib:entries={len(bib_keys)}")

    if (pdir / "index.qmd").exists():
        qmd_text = (pdir / "index.qmd").read_text(encoding="utf-8")
        non_code = re.sub(r"```.*?```", "", qmd_text, flags=re.DOTALL)
        for m in _CITEKEY_IN_QMD_RE.finditer(non_code):
            ck = m.group(1)
            if ck.startswith(_CROSSREF_PREFIXES):
                continue
            citekeys_found.append(ck)
            if ck not in bib_keys:
                errors.append(f"Orphan citation '@{ck}' in index.qmd missing from references.bib")
        embeds = _EMBED_SHORTCODE_RE.findall(qmd_text)
        if not embeds:
            warnings.append("index.qmd contains no '{{< embed ... >}}' shortcode.")
        for rel_emb in embeds:
            target = (pdir / rel_emb).resolve()
            try:
                target.relative_to(pdir)
            except ValueError:
                errors.append(f"Embed path escapes manuscript directory: {rel_emb}")
                continue
            if not target.exists():
                errors.append(f"Embedded notebook missing: {rel_emb}")
            else:
                checks.append(f"embed:{rel_emb}:OK")

    if (pdir / "execution_manifest.json").exists():
        try:
            em = json.loads((pdir / "execution_manifest.json").read_text(encoding="utf-8"))
            nb_info = em.get("notebook", {})
            nb_rel = str(nb_info.get("path", "") or "")
            nb_sha = str(nb_info.get("sha256", "") or "")
            if nb_rel:
                nb_file = (pdir / nb_rel).resolve()
                if not nb_file.exists():
                    errors.append(f"Manifest notebook missing: {nb_rel}")
                else:
                    actual = _sha256_file(nb_file)
                    if nb_sha and actual != nb_sha:
                        errors.append(f"Notebook SHA-256 drift for {nb_rel}: expected {nb_sha}, got {actual}")
                    else:
                        verified_hashes.append(f"{nb_rel} ({actual})")
            for out_item in em.get("outputs", []):
                if not isinstance(out_item, dict) or out_item.get("bundled") is False:
                    continue
                rel = str(out_item.get("path", "") or "")
                expected = str(out_item.get("sha256", "") or "")
                if rel:
                    fpath = (pdir / rel).resolve()
                    if not fpath.exists():
                        errors.append(f"Manifest output file missing: {rel}")
                    elif expected:
                        actual = _sha256_file(fpath)
                        if actual != expected:
                            errors.append(f"Output SHA-256 drift for {rel}: expected {expected}, got {actual}")
                        else:
                            verified_hashes.append(f"{rel} ({actual})")
            checks.append("execution_manifest.json:hashes:checked")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in execution_manifest.json: {exc}")

    return QuartoVerificationReport(paper_dir=str(pdir), valid=len(errors) == 0, checks=tuple(checks), errors=tuple(errors), warnings=tuple(warnings), citekeys_found=tuple(dict.fromkeys(citekeys_found)), verified_hashes=tuple(verified_hashes))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scaffold and verify Quarto FAIR manuscripts.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sc = sub.add_parser("scaffold", help="Generate Quarto manuscript project from .ipynb or FAIR bundle")
    p_sc.add_argument("source", help="Path to .ipynb notebook or FAIR bundle directory")
    p_sc.add_argument("--out", required=True, help="Output manuscript directory")
    p_sc.add_argument("--journal", choices=list(JOURNAL_EXTENSIONS.keys()), default="default")
    p_sc.add_argument("--include-ojs", action="store_true")
    p_sc.add_argument("--json", action="store_true")

    p_ver = sub.add_parser("verify-paper", help="Verify Quarto manuscript citekeys, embeds, and SHA-256 manifest")
    p_ver.add_argument("paper_dir")
    p_ver.add_argument("--json", action="store_true")

    p_env = sub.add_parser("check-env", help="Check quarto CLI availability")
    p_env.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scaffold":
        res = scaffold_quarto_manuscript(Path(args.source), Path(args.out), journal=args.journal, include_ojs=args.include_ojs)
        print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False) if args.json else f"Scaffolded Quarto manuscript in {res.output_dir}")
        return 0
    if args.command == "verify-paper":
        rep = verify_quarto_manuscript(Path(args.paper_dir))
        print(json.dumps(rep.to_dict(), indent=2, ensure_ascii=False) if args.json else f"Quarto verify: {'VALID' if rep.valid else 'INVALID'}")
        return 0 if rep.valid else 1
    if args.command == "check-env":
        qbin = shutil.which("quarto")
        info = {"quarto_cli": qbin, "available": qbin is not None, "supported_journals": JOURNAL_EXTENSIONS}
        print(json.dumps(info, indent=2, ensure_ascii=False) if args.json else f"quarto CLI: {qbin or 'not installed'}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
