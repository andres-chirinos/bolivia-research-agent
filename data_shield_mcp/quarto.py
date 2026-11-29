"""Pure-stdlib Quarto Manuscript + Journal Extensions generator over verifiable FAIR notebooks.

Turns an executed Jupyter notebook (or exported FAIR bundle) into a reproducible
Quarto manuscript project (`_quarto.yml`, `index.qmd`, `references.bib`,
`execution_manifest.json`, optional `{ojs}` DataMesh visualizations, and journal
format templates) and verifies citation/embed/SHA-256 consistency.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .fair import (
    _extract_notebook_texts,
    audit_fair_notebook_dict,
    normalize_fair_metadata,
    sha256_file,
    slugify,
    utc_now_iso,
    yaml_dump_simple,
)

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


@dataclass(frozen=True)
class QuartoScaffoldResult:
    """Summary of generated Quarto manuscript project files."""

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
    """Verification report for a Quarto FAIR manuscript project."""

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


def _bib_escape(text: str) -> str:
    return (text or "").replace("{", "\\{").replace("}", "\\}").strip()


def generate_bibtex(
    sources: list[dict[str, str]],
    fallback_title: str = "Datos Bolivia Open Research Dataset",
    year: str | None = None,
) -> tuple[str, list[str]]:
    """Build deterministic BibTeX entries from FAIR sources and return (bib_text, citekeys)."""
    yr = (year or utc_now_iso()[:4])[:4]
    entries: list[str] = []
    keys: list[str] = []
    used: set[str] = set()

    for idx, src in enumerate(sources, start=1):
        base_key = re.sub(r"[^a-zA-Z0-9_]", "_", slugify(src.get("id") or src.get("title") or f"source_{idx}")).strip("_")
        if not base_key or base_key[0].isdigit():
            base_key = f"ref_{base_key}"
        key = base_key
        suffix = 2
        while key in used:
            key = f"{base_key}_{suffix}"
            suffix += 1
        used.add(key)
        keys.append(key)

        title = _bib_escape(src.get("title") or key)
        url = src.get("url", "").strip()
        doi = src.get("doi", "").strip()
        triad = src.get("triad", "").strip()
        accessed = (src.get("accessed_at") or utc_now_iso())[:10]
        entry_type = "article" if doi else "misc"

        lines = [f"@{entry_type}{{{key},", f"  title = {{{{{title}}}}},", f"  year = {{{yr}}},"]
        if doi:
            lines.append(f"  doi = {{{doi}}},")
        if url:
            lines.append(f"  url = {{{url}}},")
        if triad:
            lines.append(f"  note = {{DataMesh triad: {triad}; accessed {accessed}}},")
        else:
            lines.append(f"  note = {{Accessed {accessed}}},")
        lines.append("}")
        entries.append("\n".join(lines))

    if not entries:
        key = "datosbolivia_catalog"
        keys.append(key)
        entries.append(
            "\n".join([
                f"@misc{{{key},",
                f"  title = {{{{{_bib_escape(fallback_title)}}}}},",
                f"  author = {{{{Datos Bolivia}}}},",
                f"  year = {{{yr}}},",
                "  url = {https://datosbolivia.github.io/llms.txt},",
                "}",
            ])
        )

    return "\n\n".join(entries) + "\n", keys


def _validate_within_root(path: Path, workspace_root: Path | None) -> Path:
    resolved = path.resolve()
    if workspace_root is not None:
        root_resolved = workspace_root.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise ValueError(f"Path '{resolved}' escapes workspace root '{root_resolved}'.") from exc
    return resolved


def scaffold_quarto_manuscript(
    source_path: Path,
    output_dir: Path,
    journal: str = "default",
    include_ojs: bool = False,
    workspace_root: Path | None = None,
) -> QuartoScaffoldResult:
    """Create a reproducible Quarto Manuscript project from a .ipynb file or FAIR bundle directory."""
    j_key = (journal or "default").strip().lower()
    if j_key not in JOURNAL_EXTENSIONS:
        raise ValueError(f"Unsupported journal '{journal}'. Choose from: {', '.join(JOURNAL_EXTENSIONS)}")

    src = _validate_within_root(source_path, workspace_root)
    out = _validate_within_root(output_dir, workspace_root)
    if not src.exists():
        raise FileNotFoundError(f"Source notebook or FAIR bundle not found: {src}")

    bundle_manifest: dict[str, Any] | None = None
    bundle_dp: dict[str, Any] | None = None
    src_data_files: list[Path] = []

    if src.is_dir():
        nb_candidates = sorted((src / "notebooks").glob("*.ipynb"))
        if not nb_candidates:
            raise FileNotFoundError(f"No .ipynb found under {src / 'notebooks'}")
        nb_src = nb_candidates[0]
        em_file = src / "execution_manifest.json"
        if em_file.exists():
            bundle_manifest = json.loads(em_file.read_text(encoding="utf-8"))
        dp_file = src / "datapackage.json"
        if dp_file.exists():
            bundle_dp = json.loads(dp_file.read_text(encoding="utf-8"))
        data_sub = src / "data"
        if data_sub.exists():
            src_data_files = [p for p in sorted(data_sub.iterdir()) if p.is_file()]
    else:
        nb_src = src

    nb_dict = json.loads(nb_src.read_text(encoding="utf-8"))
    raw_fair = nb_dict.get("metadata", {}).get("fair") if isinstance(nb_dict.get("metadata"), dict) else {}
    meta = normalize_fair_metadata(raw_fair or {"title": nb_src.stem}, preserve_timestamps=True)
    audit = audit_fair_notebook_dict(nb_dict, notebook_path=nb_src.name)

    nb_out_dir = out / "notebooks"
    data_out_dir = out / "data"
    nb_out_dir.mkdir(parents=True, exist_ok=True)
    data_out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    nb_dest = nb_out_dir / nb_src.name
    shutil.copy2(nb_src, nb_dest)
    nb_hash = sha256_file(nb_dest)
    written.append(nb_dest)
    nb_rel = f"notebooks/{nb_src.name}"

    copied_data: list[dict[str, Any]] = []
    for df_path in src_data_files:
        d_dest = data_out_dir / df_path.name
        if df_path.resolve() != d_dest.resolve():
            shutil.copy2(df_path, d_dest)
        written.append(d_dest)
        copied_data.append({
            "path": f"data/{d_dest.name}",
            "bytes": d_dest.stat().st_size,
            "sha256": sha256_file(d_dest),
        })

    if bundle_manifest is None:
        _, _, code_cells = _extract_notebook_texts(nb_dict)
        non_empty = [
            c for c in code_cells
            if ("".join(c.get("source", [])) if isinstance(c.get("source"), list) else str(c.get("source") or "")).strip()
        ]
        exec_counts = [c.get("execution_count") for c in non_empty if isinstance(c.get("execution_count"), int)]
        bundle_manifest = {
            "schema_version": "1.0",
            "generated_by": "process:bolivia-research-agent/quarto",
            "generated_at": utc_now_iso(),
            "notebook": {
                "path": nb_rel,
                "sha256": nb_hash,
                "bytes": nb_dest.stat().st_size,
                "code_cells": len(non_empty),
                "executed_cells": len(exec_counts),
            },
            "inputs": [{"title": s["title"], "triad": s.get("triad", ""), "url": s.get("url", ""), "kind": "remote_source"} for s in meta["sources"]],
            "outputs": copied_data,
            "fair_audit": {"score": audit.score, "max_score": 100, "is_fair": audit.is_fair},
        }
    else:
        bundle_manifest = json.loads(json.dumps(bundle_manifest))
        bundle_manifest.setdefault("notebook", {})["path"] = nb_rel
        bundle_manifest["notebook"]["sha256"] = nb_hash

    em_out = out / "execution_manifest.json"
    em_out.write_text(json.dumps(bundle_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(em_out)

    bib_text, citekeys = generate_bibtex(meta["sources"], fallback_title=meta["title"], year=meta["updated_at"][:4])
    bib_path = out / "references.bib"
    bib_path.write_text(bib_text, encoding="utf-8")
    written.append(bib_path)

    journal_info = JOURNAL_EXTENSIONS[j_key]
    formats_cfg: dict[str, Any] = {
        "html": {"toc": True, "code-fold": True},
        journal_info["format_key"]: {"documentclass": "article"} if j_key == "default" else {},
        "jats": "default",
    }
    quarto_yml = {
        "project": {"type": "manuscript"},
        "manuscript": {
            "article": "index.qmd",
            "notebooks": [{"notebook": nb_rel}],
        },
        "execute": {"freeze": "auto"},
        "bibliography": "references.bib",
        "format": formats_cfg,
    }
    yml_path = out / "_quarto.yml"
    yml_path.write_text(yaml_dump_simple(quarto_yml) + "\n", encoding="utf-8")
    written.append(yml_path)

    # Build verifiable inputs/outputs Markdown table
    io_rows = [
        f"| Notebook | `{nb_rel}` | `{nb_hash}` | `allow_all` |"
    ]
    for inp in bundle_manifest.get("inputs", []):
        loc = inp.get("path") or inp.get("triad") or inp.get("url") or inp.get("title", "")
        digest = inp.get("sha256") or "remote-catalog"
        pol = inp.get("x-policy") or "declared"
        io_rows.append(f"| Input | `{loc}` | `{digest}` | `{pol}` |")
    for out_item in bundle_manifest.get("outputs", []):
        loc = out_item.get("path") or out_item.get("name", "")
        digest = out_item.get("sha256") or "metadata-only"
        pol = out_item.get("x-policy") or "allow_all"
        io_rows.append(f"| Output | `{loc}` | `{digest}` | `{pol}` |")

    if len(io_rows) == 1 and bundle_dp:
        for res in bundle_dp.get("resources", []):
            p = res.get("path", "")
            if p and p != nb_rel:
                io_rows.append(f"| Artifact | `{p}` | `{res.get('hash', '')}` | `{res.get('x-policy', 'allow_all')}` |")

    cite_str = "; ".join(f"@{ck}" for ck in citekeys)
    first_triad = next((s["triad"] for s in meta["sources"] if s.get("triad")), "bolivia:sismos:sismology")

    qmd_lines = [
        "---",
        yaml_dump_simple({
            "title": meta["title"],
            "subtitle": "Manuscrito reproducible respaldado por cuaderno Jupyter FAIR y DataMesh",
            "author": [{"name": a} for a in meta["authors"]],
            "date": meta["updated_at"][:10],
            "license": meta["license"],
            "keywords": meta["keywords"],
            "abstract": meta["description"] or "Investigación científica reproducible sobre datos abiertos.",
        }),
        "---",
        "",
        "## 1. Introduction and Research Question",
        "",
        f"**Research question:** {meta['research_question'] or 'Define explicit H0/H1 research question.'}",
        "",
        f"Grounded in sovereign datasets and literature ({cite_str}).",
        "",
        "## 2. Methods, Data Provenance and Controls",
        "",
        f"- **Methodology:** {meta['methodology'] or 'Describe observational/experimental/falsification design.'}",
        f"- **FAIR Audit Score:** `{audit.score}/100` (`{'PASS' if audit.is_fair else 'NEEDS WORK'}`)",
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
            f'// Requires @datosbolivia/datamesh-client in published Quarto web bundle',
            f'resourceTriad = "{first_triad}"',
            "md`Fuente interactiva DataMesh configurada: \\`${resourceTriad}\\``",
            "```",
            "",
        ])

    qmd_lines.extend([
        "## 5. Discussion, Falsification & Limitations",
        "",
        "- Summarize positive/negative controls, anytime-valid e-values/sensitivity analyses, and threats to validity.",
        "- Audit findings before submission with `scientific-critic`.",
        "",
        "## References",
        "",
        "::: {#refs}",
        ":::",
        "",
    ])

    qmd_path = out / "index.qmd"
    qmd_path.write_text("\n".join(qmd_lines), encoding="utf-8")
    written.append(qmd_path)

    ext_doc = [
        "# Quarto Journal Extensions & Rendering Guide",
        "",
        f"- **Selected profile:** `{j_key}` (`{journal_info['format_key']}`)",
        "",
        "## Install Extension (when targeting a journal format)",
        "```bash",
        journal_info["install_cmd"],
        "```",
        "",
        "## Recommended Auxiliary Extensions",
        "```bash",
        "quarto add quarto-ext/lightbox",
        "quarto add quarto-ext/include-code-files",
        "```",
        "",
        "## Verify & Render Manuscript",
        "```bash",
        "quarto render",
        "# Or single target format:",
        f"quarto render --to {journal_info['format_key']}",
        "```",
    ]
    ext_path = out / "extensions.md"
    ext_path.write_text("\n".join(ext_doc) + "\n", encoding="utf-8")
    written.append(ext_path)

    return QuartoScaffoldResult(
        output_dir=str(out),
        journal=j_key,
        notebook_relpath=nb_rel,
        citekeys=tuple(citekeys),
        files_written=tuple(str(p.relative_to(out)) for p in written),
    )


def verify_quarto_manuscript(paper_dir: Path) -> QuartoVerificationReport:
    """Verify Quarto manuscript structure, citekeys against references.bib, embeds, and SHA-256 manifest."""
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
    bib_path = pdir / "references.bib"
    if bib_path.exists():
        bib_text = bib_path.read_text(encoding="utf-8")
        bib_keys = set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", bib_text))
        checks.append(f"references.bib:entries={len(bib_keys)}")

    qmd_path = pdir / "index.qmd"
    if qmd_path.exists():
        qmd_text = qmd_path.read_text(encoding="utf-8")
        # Strip code blocks before checking citations
        non_code_qmd = re.sub(r"```.*?```", "", qmd_text, flags=re.DOTALL)
        for m in _CITEKEY_IN_QMD_RE.finditer(non_code_qmd):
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

    em_path = pdir / "execution_manifest.json"
    if em_path.exists():
        try:
            em = json.loads(em_path.read_text(encoding="utf-8"))
            nb_info = em.get("notebook", {})
            nb_rel = str(nb_info.get("path", "") or "")
            nb_sha = str(nb_info.get("sha256", "") or "")
            if nb_rel:
                nb_file = (pdir / nb_rel).resolve()
                if not nb_file.exists():
                    errors.append(f"Manifest notebook missing: {nb_rel}")
                else:
                    actual = sha256_file(nb_file)
                    if nb_sha and actual != nb_sha:
                        errors.append(f"Notebook SHA-256 drift for {nb_rel}: expected {nb_sha}, got {actual}")
                    else:
                        verified_hashes.append(f"{nb_rel} ({actual})")
            for out_item in em.get("outputs", []):
                if not isinstance(out_item, dict):
                    continue
                if out_item.get("bundled") is False:
                    continue
                rel = str(out_item.get("path", "") or "")
                expected = str(out_item.get("sha256", "") or "")
                if rel:
                    fpath = (pdir / rel).resolve()
                    if not fpath.exists():
                        errors.append(f"Manifest output file missing: {rel}")
                    elif expected:
                        actual = sha256_file(fpath)
                        if actual != expected:
                            errors.append(f"Output SHA-256 drift for {rel}: expected {expected}, got {actual}")
                        else:
                            verified_hashes.append(f"{rel} ({actual})")
            checks.append("execution_manifest.json:hashes:checked")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in execution_manifest.json: {exc}")

    return QuartoVerificationReport(
        paper_dir=str(pdir),
        valid=len(errors) == 0,
        checks=tuple(checks),
        errors=tuple(errors),
        warnings=tuple(warnings),
        citekeys_found=tuple(dict.fromkeys(citekeys_found)),
        verified_hashes=tuple(verified_hashes),
    )
