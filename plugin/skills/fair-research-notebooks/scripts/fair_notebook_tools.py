#!/usr/bin/env python3
"""Standalone pure-stdlib CLI for scaffolding, executing, auditing, exporting, and verifying FAIR notebooks.

Provides exact algorithmic parity with `data_shield_mcp.fair` without requiring
external packages, making it usable anywhere the plugin is installed.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tokenize
import traceback
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OKF_CONFORMS_TO = "https://openknowledge.org/okf/v0.2"
RO_CRATE_CONTEXT = "https://w3id.org/ro/crate/1.1/context"
DEFAULT_AUTHOR_PLACEHOLDER = "Investigador Bolivia Research Agent"

BOLIVIA_ISO_DEPARTMENTS: dict[str, str] = {
    "BO-H": "Chuquisaca",
    "BO-L": "La Paz",
    "BO-C": "Cochabamba",
    "BO-O": "Oruro",
    "BO-P": "Potosí",
    "BO-T": "Tarija",
    "BO-S": "Santa Cruz",
    "BO-B": "Beni",
    "BO-N": "Pando",
}

OPEN_LICENSES: tuple[str, ...] = (
    "CC-BY-4.0",
    "CC-BY-SA-4.0",
    "CC0-1.0",
    "MIT",
    "Apache-2.0",
    "BSD-3-Clause",
    "BSD-2-Clause",
    "ODbL-1.0",
    "GPL-3.0",
    "LGPL-3.0",
    "MPL-2.0",
)

RESTRICTED_POLICIES: tuple[str, ...] = ("zero_microdata", "deny")

_MEDIA_TYPES: dict[str, tuple[str, str]] = {
    ".csv": ("csv", "text/csv"),
    ".tsv": ("tsv", "text/tab-separated-values"),
    ".parquet": ("parquet", "application/vnd.apache.parquet"),
    ".json": ("json", "application/json"),
    ".geojson": ("geojson", "application/geo+json"),
    ".jsonl": ("jsonl", "application/jsonl"),
    ".ndjson": ("ndjson", "application/x-ndjson"),
    ".duckdb": ("duckdb", "application/octet-stream"),
    ".sqlite": ("sqlite", "application/vnd.sqlite3"),
    ".db": ("sqlite", "application/vnd.sqlite3"),
    ".zip": ("zip", "application/zip"),
    ".ipynb": ("ipynb", "application/x-ipynb+json"),
}

_HARDCODED_PATH_STR_RE = re.compile(
    r"^(?:/home/[^/\s]+/|/Users/[^/\s]+/|[A-Za-z]:\\Users\\[^\\\s]+\\|/tmp/)"
)
_TRIAD_3_RE = re.compile(r"^[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$")
_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_DOI_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
_ISO_UTC_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
_DF_NAME_RE = re.compile(r"^(?:df|data|frame|table)(?:$|_)|_(?:df|data|frame|table)$", re.IGNORECASE)
_ORG_AUTHOR_HINTS = (
    "(", ")", "agent", "team", "lab", "bolivia", "instituto", "universidad",
    "ministerio", "observatorio", "datos", "swarm", "comunidad", "grupo",
    "project", "consortium", "foundation", "sociedad", "equipo",
)
_TEMPLATE_BOILERPLATE_MARKERS = (
    "# Plantilla de descubrimiento y verificación de esquema con DataMesh SDK",
    "## Ficha FAIR y Metodológica",
    "Documentar amenazas a la validez interna/externa, sesgos de cobertura y limitaciones.",
    "Run `audit_fair_notebook` and `export_fair_bundle` before sharing.",
)


@dataclass(frozen=True)
class FairCheckResult:
    code: str
    pillar: str
    label: str
    passed: bool
    points: int
    max_points: int
    detail: str


@dataclass(frozen=True)
class FairAuditReport:
    notebook_path: str
    score: int
    max_score: int
    pillar_scores: dict[str, int]
    checks: tuple[FairCheckResult, ...]
    recommendations: tuple[str, ...]
    is_fair: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "notebook_path": self.notebook_path,
            "score": self.score,
            "max_score": self.max_score,
            "pillar_scores": dict(self.pillar_scores),
            "checks": [asdict(c) for c in self.checks],
            "recommendations": list(self.recommendations),
            "is_fair": self.is_fair,
        }


@dataclass(frozen=True)
class FairExportResult:
    output_dir: str
    files_written: tuple[str, ...]
    fair_score: int
    notebook_sha256: str
    datapackage_path: str
    index_path: str
    ro_crate_path: str
    citation_path: str
    execution_manifest_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_dir": self.output_dir,
            "files_written": list(self.files_written),
            "fair_score": self.fair_score,
            "notebook_sha256": self.notebook_sha256,
            "datapackage_path": self.datapackage_path,
            "index_path": self.index_path,
            "ro_crate_path": self.ro_crate_path,
            "citation_path": self.citation_path,
            "execution_manifest_path": self.execution_manifest_path,
        }


@dataclass(frozen=True)
class BundleVerificationReport:
    bundle_dir: str
    valid: bool
    checks: tuple[str, ...]
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    verified_resources: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bundle_dir": self.bundle_dir,
            "valid": self.valid,
            "checks": list(self.checks),
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "verified_resources": list(self.verified_resources),
        }


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    return slug or "research-notebook"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def _infer_scalar_type(values: list[str]) -> str:
    non_empty = [v.strip() for v in values if v is not None and v.strip() != ""]
    if not non_empty:
        return "string"
    lowered = {v.lower() for v in non_empty}
    if lowered.issubset({"true", "false"}):
        return "boolean"
    all_int = True
    all_num = True
    for val in non_empty:
        try:
            int(val)
        except ValueError:
            all_int = False
        try:
            float(val)
        except ValueError:
            all_num = False
            break
    if all_int:
        return "integer"
    if all_num:
        return "number"
    return "string"


def infer_table_schema(path: Path, sample_rows: int = 100) -> dict[str, Any] | None:
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        try:
            with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
                reader = csv.reader(fh, delimiter=delimiter)
                header = next(reader, None)
                if not header:
                    return None
                samples: list[list[str]] = [[] for _ in header]
                for idx, row in enumerate(reader):
                    if idx >= sample_rows:
                        break
                    for col_i in range(len(header)):
                        samples[col_i].append(row[col_i] if col_i < len(row) else "")
            fields = [
                {"name": col.strip() or f"col_{i}", "type": _infer_scalar_type(samples[i])}
                for i, col in enumerate(header)
            ]
            return {"fields": fields}
        except OSError:
            return None

    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list) and data and isinstance(data[0], dict):
                keys = list(data[0].keys())
                fields = []
                for key in keys:
                    vals = [
                        str(row.get(key, ""))
                        for row in data[:sample_rows]
                        if isinstance(row, dict) and row.get(key) is not None
                    ]
                    fields.append({"name": str(key), "type": _infer_scalar_type(vals)})
                return {"fields": fields}
        except (OSError, json.JSONDecodeError):
            return None
    return None


def _yaml_needs_quotes(text: str) -> bool:
    if text == "" or text.lower() in {"true", "false", "null", "none", "~", "yes", "no", "on", "off"}:
        return True
    if text[0] in "-?:,[]{}#&*!|>'\"%@`" or text[-1].isspace() or text[0].isspace():
        return True
    if any(ch in text for ch in (": ", " #", "\n", "\r", "\t")) or re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text):
        return True
    return False


def _format_yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if _yaml_needs_quotes(text) or ":" in text or "#" in text:
        return json.dumps(text, ensure_ascii=False)
    return text


def yaml_dump_simple(obj: Any, indent: int = 0) -> str:
    prefix = " " * indent
    if isinstance(obj, dict):
        if not obj:
            return f"{prefix}{{}}"
        lines: list[str] = []
        for k, v in obj.items():
            key_str = _format_yaml_scalar(str(k)) if (":" in str(k) or " " in str(k)) else str(k)
            if isinstance(v, dict):
                lines.append(f"{prefix}{key_str}: {{}}" if not v else f"{prefix}{key_str}:\n{yaml_dump_simple(v, indent + 2)}")
            elif isinstance(v, list):
                lines.append(f"{prefix}{key_str}: []" if not v else f"{prefix}{key_str}:\n{yaml_dump_simple(v, indent + 2)}")
            else:
                lines.append(f"{prefix}{key_str}: {_format_yaml_scalar(v)}")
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
                    first_k, first_v = items[0]
                    first_key = str(first_k)
                    if isinstance(first_v, (dict, list)) and first_v:
                        lines.append(f"{prefix}- {first_key}:")
                        lines.append(yaml_dump_simple(first_v, indent + 4))
                    else:
                        lines.append(f"{prefix}- {first_key}: {_format_yaml_scalar(first_v)}")
                    for k, v in items[1:]:
                        k_str = str(k)
                        if isinstance(v, (dict, list)) and v:
                            lines.append(f"{prefix}  {k_str}:")
                            lines.append(yaml_dump_simple(v, indent + 4))
                        else:
                            lines.append(f"{prefix}  {k_str}: {_format_yaml_scalar(v)}")
            elif isinstance(item, list):
                lines.append(f"{prefix}-")
                lines.append(yaml_dump_simple(item, indent + 2))
            else:
                lines.append(f"{prefix}- {_format_yaml_scalar(item)}")
        return "\n".join(lines)
    return f"{prefix}{_format_yaml_scalar(obj)}"


def parse_simple_yaml(text: str) -> Any:
    raw_lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not raw_lines:
        return {}
    tokens: list[tuple[int, str]] = [(len(ln) - len(ln.lstrip(" ")), ln.strip()) for ln in raw_lines]

    def parse_scalar(s: str) -> Any:
        s = s.strip()
        if s in ("true", "True"):
            return True
        if s in ("false", "False"):
            return False
        if s in ("null", "None", "~", ""):
            return None
        if s == "{}":
            return {}
        if s == "[]":
            return []
        if s.startswith("["):
            if not s.endswith("]"):
                raise ValueError(f"Unclosed YAML flow sequence: {s}")
            inner = s[1:-1].strip()
            return [parse_scalar(part.strip()) for part in inner.split(",")] if inner else []
        if s.startswith('"'):
            if not s.endswith('"') or len(s) < 2:
                raise ValueError(f"Unclosed YAML double-quoted string: {s}")
            return json.loads(s)
        if s.startswith("'") and s.endswith("'") and len(s) >= 2:
            return s[1:-1]
        if re.fullmatch(r"[-+]?\d+", s):
            return int(s)
        if re.fullmatch(r"[-+]?\d+\.\d+", s):
            return float(s)
        return s

    def _is_child_block(next_idx: int, parent_indent: int) -> bool:
        if next_idx >= len(tokens):
            return False
        nxt_ind, nxt_txt = tokens[next_idx]
        if nxt_txt.startswith("- "):
            return nxt_ind >= parent_indent
        return nxt_ind > parent_indent

    def parse_block(idx: int, min_indent: int) -> tuple[Any, int]:
        if idx >= len(tokens):
            return {}, idx
        _, first_txt = tokens[idx]
        if first_txt.startswith("- ") or first_txt == "-":
            items: list[Any] = []
            while idx < len(tokens):
                ind, txt = tokens[idx]
                if ind < min_indent or not (txt.startswith("- ") or txt == "-") or ind > min_indent:
                    break
                item_body = txt[2:].strip() if txt.startswith("- ") else ""
                idx += 1
                if item_body == "" and idx < len(tokens) and tokens[idx][0] > ind:
                    sub, idx = parse_block(idx, tokens[idx][0])
                    items.append(sub)
                elif re.match(r"^[A-Za-z0-9_@$.-]+\s*:(?:\s|$)", item_body):
                    k, _, v = item_body.partition(":")
                    key = str(parse_scalar(k.strip()))
                    val = v.strip()
                    obj: dict[str, Any] = {}
                    if val:
                        obj[key] = parse_scalar(val)
                    else:
                        if _is_child_block(idx, ind + 2):
                            sub_val, idx = parse_block(idx, tokens[idx][0])
                            obj[key] = sub_val
                        else:
                            obj[key] = None
                    if idx < len(tokens) and tokens[idx][0] > ind and not tokens[idx][1].startswith("- "):
                        extra, idx = parse_block(idx, tokens[idx][0])
                        if isinstance(extra, dict):
                            obj.update(extra)
                    items.append(obj)
                else:
                    items.append(parse_scalar(item_body))
            return items, idx

        mapping: dict[str, Any] = {}
        while idx < len(tokens):
            ind, txt = tokens[idx]
            if ind < min_indent or txt.startswith("- "):
                break
            if ":" not in txt:
                raise ValueError(f"Invalid YAML mapping line: {txt}")
            k, _, v = txt.partition(":")
            key = str(parse_scalar(k.strip()))
            val_str = v.strip()
            idx += 1
            if val_str:
                mapping[key] = parse_scalar(val_str)
            else:
                if _is_child_block(idx, ind):
                    sub_val, idx = parse_block(idx, tokens[idx][0])
                    mapping[key] = sub_val
                else:
                    mapping[key] = None
        return mapping, idx

    parsed, _ = parse_block(0, tokens[0][0])
    return parsed


def _coerce_str_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [p.strip() for p in val.split(",") if p.strip()]
    if isinstance(val, (list, tuple, set)):
        out: list[str] = []
        for x in val:
            if isinstance(x, dict):
                candidate = str(x.get("name") or x.get("title") or "").strip()
                if candidate:
                    out.append(candidate)
                continue
            if isinstance(x, str):
                out.extend(p.strip() for p in x.split(",") if p.strip())
            elif str(x).strip():
                out.append(str(x).strip())
        return out
    return [str(val).strip()] if str(val).strip() else []


def _normalize_sources(raw_sources: Any) -> list[dict[str, str]]:
    if not raw_sources:
        return []
    if isinstance(raw_sources, str):
        raw_list: list[Any] = [s.strip() for s in raw_sources.split(",") if s.strip()]
    elif isinstance(raw_sources, dict):
        raw_list = [raw_sources]
    elif isinstance(raw_sources, (list, tuple)):
        raw_list = list(raw_sources)
    else:
        return []

    normalized: list[dict[str, str]] = []
    now = utc_now_iso()
    for idx, item in enumerate(raw_list, start=1):
        if isinstance(item, str):
            text = item.strip()
            if not text:
                continue
            is_url = text.startswith(("http://", "https://"))
            is_doi = bool(_DOI_RE.match(text))
            is_triad = bool(_TRIAD_3_RE.match(text))
            normalized.append({
                "id": f"source-{idx}",
                "title": text,
                "url": text if is_url else (f"https://doi.org/{text}" if is_doi else ""),
                "triad": text if is_triad else "",
                "doi": text if is_doi else "",
                "accessed_at": now,
                "license": "",
            })
        elif isinstance(item, dict):
            url = str(item.get("url", "") or "").strip()
            triad = str(item.get("triad", "") or "").strip()
            doi = str(item.get("doi", "") or "").strip()
            if not url and doi and _DOI_RE.match(doi):
                url = f"https://doi.org/{doi}"
            title = str(item.get("title") or item.get("name") or triad or url or doi or f"source-{idx}").strip()
            sid = str(item.get("id") or slugify(title) or f"source-{idx}").strip()
            normalized.append({
                "id": sid,
                "title": title,
                "url": url,
                "triad": triad,
                "doi": doi,
                "accessed_at": str(item.get("accessed_at") or now),
                "license": str(item.get("license", "") or "").strip(),
            })
    return normalized


def normalize_fair_metadata(
    raw: dict[str, Any] | None = None,
    existing: dict[str, Any] | None = None,
    *,
    preserve_timestamps: bool = False,
) -> dict[str, Any]:
    base = dict(existing or {})
    incoming = dict(raw or {})
    merged: dict[str, Any] = {**base, **{k: v for k, v in incoming.items() if v is not None}}

    now = utc_now_iso()
    title = str(merged.get("title") or "Investigación FAIR Reproducible").strip()
    fair_id = slugify(str(merged.get("id") or title))
    authors = _coerce_str_list(merged.get("authors")) or [DEFAULT_AUTHOR_PLACEHOLDER]

    spatial_raw = merged.get("spatial")
    if isinstance(spatial_raw, dict):
        spatial = dict(spatial_raw)
    elif isinstance(spatial_raw, str) and spatial_raw.strip():
        spatial = {"country": "BO", "regions": [p.strip() for p in spatial_raw.split(",") if p.strip()]}
    else:
        spatial = {}

    temporal_raw = merged.get("temporal")
    if isinstance(temporal_raw, dict):
        temporal = dict(temporal_raw)
    elif isinstance(temporal_raw, str) and temporal_raw.strip():
        temporal = {"period": temporal_raw.strip()}
    else:
        temporal = {}

    existing_created = str(merged.get("created_at") or "").strip()
    created_at = existing_created if _ISO_UTC_RE.match(existing_created) else now
    existing_updated = str(merged.get("updated_at") or "").strip()
    updated_at = existing_updated if (preserve_timestamps and _ISO_UTC_RE.match(existing_updated)) else now

    return {
        "id": fair_id,
        "title": title,
        "description": str(merged.get("description") or "").strip(),
        "authors": authors,
        "license": str(merged.get("license") or "CC-BY-4.0").strip(),
        "keywords": _coerce_str_list(merged.get("keywords")),
        "research_question": str(merged.get("research_question") or "").strip(),
        "methodology": str(merged.get("methodology") or "").strip(),
        "spatial": spatial,
        "temporal": temporal,
        "skos": _coerce_str_list(merged.get("skos")),
        "sources": _normalize_sources(merged.get("sources")),
        "science_skills_used": _coerce_str_list(merged.get("science_skills_used")),
        "conforms_to": str(merged.get("conforms_to") or OKF_CONFORMS_TO).strip(),
        "created_at": created_at,
        "updated_at": updated_at,
    }


def _make_cell(cell_type: str, source: str) -> dict[str, Any]:
    if cell_type == "markdown":
        return {"cell_type": "markdown", "metadata": {}, "source": source}
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source}


def build_research_notebook_cells(template: str = "blank", metadata: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    tpl = (template or "blank").strip().lower()
    if tpl == "blank":
        return []
    meta = normalize_fair_metadata(metadata)
    title = meta["title"]
    rq = meta["research_question"] or "Por definir pregunta de investigación explícita."
    meth = meta["methodology"] or "Por definir clasificación y diseño metodológico (research-methodology)."
    lic = meta["license"]
    authors = ", ".join(meta["authors"])
    setup_code = (
        "# Configuración reproducible del entorno y gráficos interactivos\n"
        "import sys\n"
        "import platform\n"
        "import random\n"
        "from pathlib import Path\n\n"
        "SEED = 42\n"
        "random.seed(SEED)\n\n"
        "try:\n"
        "    import numpy as np\n"
        "    np.random.seed(SEED)\n"
        "except ImportError:\n"
        "    np = None\n\n"
        "try:\n"
        "    get_ipython().run_line_magic('matplotlib', 'ipympl')\n"
        "except Exception:\n"
        "    pass\n\n"
        "print({\n"
        "    'python': sys.version.split()[0],\n"
        "    'platform': platform.platform(),\n"
        "    'seed': SEED,\n"
        "    'cwd': str(Path('.').resolve().name),\n"
        "})"
    )
    if tpl == "imrad":
        return [
            _make_cell("markdown", f"# {title}\n\n- **ID FAIR:** `{meta['id']}`\n- **Autores:** {authors}\n- **Licencia:** `{lic}`\n- **Pregunta de Investigación:** {rq}\n- **Metodología:** {meth}\n- **Estándar:** OKF / ODKF v0.2 (`{meta['conforms_to']}`)"),
            _make_cell("code", setup_code),
            _make_cell("markdown", "## 1. Introduction & Literature Context\n\n- Synthesize prior evidence from Antigravity `science` literature skills (OpenAlex, PubMed `pubmed-database`, EuropePMC, arXiv, bioRxiv) and `notebooklm`.\n- Record DOIs, ontology terms (`embl-ebi-ols`), and explicit hypotheses."),
            _make_cell("markdown", "## 2. Methods & Schema Verification\n\n- Verify schemas before querying (`LIMIT 1`, `df.info()`, `.dtypes`, `DictReader.fieldnames`).\n- Use portable relative paths (`../data/...`), HTTPS URIs, or DataMesh triads."),
            _make_cell("code", "# Reemplaza con la carga y verificación real de esquema de tus datos\n# import pandas as pd; df = pd.read_parquet('../data/dataset.parquet'); df.info()\n'Pendiente de implementar carga y verificación de esquema'"),
            _make_cell("markdown", "## 3. Results (Facts vs. Interpretation)\n\nPresent observed metrics strictly grounded in executed outputs, followed by explicitly labeled statistical/domain interpretations."),
            _make_cell("markdown", "## 4. Discussion, Threats to Validity & FAIR Export\n\n- Document limitations, biases, negative/positive controls, and reproducibility controls.\n- Run `scientific-critic`, `audit_fair_notebook`, `export_fair_bundle`, and `export_quarto_manuscript`."),
        ]

    return [
        _make_cell("markdown", f"# {title}\n\n## Ficha FAIR y Metodológica\n- **ID FAIR:** `{meta['id']}`\n- **Autores:** {authors}\n- **Licencia:** `{lic}`\n- **Pregunta de Investigación:** {rq}\n- **Diseño Metodológico:** {meth}\n- **Cobertura Espacial:** Bolivia (`ISO 3166-2:BO`)\n- **Estándar:** OKF / ODKF v0.2 (`{meta['conforms_to']}`)"),
        _make_cell("code", setup_code),
        _make_cell("markdown", "## 1. Marco Teórico y Antecedentes (`science` + `notebooklm`)\n\n- **Literatura científica:** Consultar literatura primaria mediante las skills de `science` (`literature-search-openalex`, `pubmed-database`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv`) y contrastar en memoria persistente con `notebooklm`.\n- **Anclaje semántico / ontológico:** Mapear conceptos biomédicos/ambientales con `embl-ebi-ols` y códigos territoriales bolivianos (`ISO 3166-2:BO`, códigos INE, Wikidata SKOS)."),
        _make_cell("markdown", "## 2. Descubrimiento Soberano y Verificación de Esquemas (`datosbolivia.github.io` + `datamesh`)\n\n- Descubrir nodos federados vía `datamesh_discover_catalogs` / `datosbolivia.github.io/llms.txt`.\n- Verificar esquema real antes de analizar (`datamesh_get_dataproduct` / `LIMIT 1`).\n- Respetar políticas de gobernanza (`x-policy`: `allow_all` vs `zero_microdata`)."),
        _make_cell("code", "# Plantilla de descubrimiento y verificación de esquema con DataMesh SDK\ntry:\n    import datamesh as dm\n    catalogo = dm.discover('https://datosbolivia.github.io/llms.txt')\n    print(f\"Nodos descubiertos en Datos Bolivia: {len(catalogo.get('entries', []))}\")\nexcept ImportError:\n    print('datamesh-sdk no instalado en este .venv; usa herramientas MCP datamesh_* o datosbolivia_cli.py.')\nexcept Exception as exc:\n    print(f'Consulta diferida: {exc}')"),
        _make_cell("markdown", "## 3. Diagnóstico de Calidad de Datos y Armonización Territorial\n\n- Reportar dimensionalidad (`shape`), completitud (`NULL` / `NaN`), duplicados y valores atípicos.\n- Normalizar nombres de departamentos/municipios (`BO-L`, `BO-C`, `BO-S`, códigos INE) antes de unir tablas."),
        _make_cell("markdown", "## 4. Análisis Principal: Hechos Observados vs. Interpretación\n\n- **Hechos observados:** Cifras exactas devueltas por el kernel o `datamesh_sql_query`, citando tríadas canónicas.\n- **Interpretación e hipótesis:** Explicaciones contextuales claramente separadas de los datos crudos."),
        _make_cell("markdown", "## 5. Síntesis, Amenazas a la Validez, Limitaciones y Empaquetado FAIR\n\n- Documentar amenazas a la validez interna/externa, sesgos de cobertura, controles negativos/positivos y limitaciones.\n- Someter a revisión del `scientific-critic`, verificar reproducibilidad (`verify_reproducibility`), auditar (`audit_fair_notebook`), exportar paquete (`export_fair_bundle`) y manuscrito Quarto (`export_quarto_manuscript`)."),
    ]


def _strip_ipython_magics(code: str) -> str:
    return "\n".join(
        (line[: len(line) - len(line.lstrip())] + "# __magic__: " + line.lstrip())
        if line.lstrip().startswith(("%", "!"))
        else line
        for line in code.splitlines()
    )


def _extract_non_comment_code(code: str) -> str:
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
        return " ".join(tok.string for tok in tokens if tok.type != tokenize.COMMENT)
    except (tokenize.TokenError, IndentationError):
        return "\n".join(re.sub(r"#.*$", "", ln) for ln in code.splitlines())


def _eval_str_concat(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _eval_str_concat(node.left)
        right = _eval_str_concat(node.right)
        if left is not None and right is not None:
            return left + right
    return None


def _is_silent_except_handler(handler: ast.ExceptHandler) -> bool:
    for stmt in handler.body:
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
            continue
        return False
    return True


def inspect_code_cells_ast(code_cells: list[dict[str, Any]]) -> dict[str, Any]:
    hardcoded_paths: list[str] = []
    print_df_calls: list[str] = []
    silent_except_pass: list[int] = []
    syntax_errors: list[int] = []
    schema_evidence = False
    repro_controls = False
    portable_refs = False
    open_formats = False

    sql_schema_re = re.compile(r"\b(?:limit\s+[1-5]\b|describe\s+)", re.IGNORECASE)
    portable_str_re = re.compile(r"(?:^https?://|^\.\./data/|^\./data/|^[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$)")
    open_fmt_re = re.compile(r"\.(?:parquet|csv|tsv|json|geojson|duckdb|sqlite|db)\b|datapackage|datamesh", re.IGNORECASE)

    for idx, cell in enumerate(code_cells):
        raw_src = cell.get("source", "")
        src = "".join(str(x) for x in raw_src) if isinstance(raw_src, list) else str(raw_src or "")
        if not src.strip():
            continue

        is_template_discovery = "# Plantilla de descubrimiento y verificación de esquema con DataMesh SDK" in src
        non_comment = _extract_non_comment_code(src)
        if not is_template_discovery:
            if any(tok in non_comment.lower() for tok in ("seed", "sys.version", "platform.", "ipympl", "random.seed", "np.random")):
                repro_controls = True
        elif cell.get("execution_count") is not None:
            if "SEED" in non_comment or "sys.version" in non_comment:
                repro_controls = True

        if not is_template_discovery and open_fmt_re.search(non_comment):
            open_formats = True

        try:
            tree = ast.parse(_strip_ipython_magics(src))
        except SyntaxError:
            syntax_errors.append(idx)
            continue

        for node in ast.walk(tree):
            concat_str = _eval_str_concat(node)
            if concat_str is not None:
                if _HARDCODED_PATH_STR_RE.search(concat_str):
                    hardcoded_paths.append(f"cell[{idx}]:{concat_str[:60]}")
                if not is_template_discovery and portable_str_re.match(concat_str.strip()):
                    portable_refs = True
                if open_fmt_re.search(concat_str) and not is_template_discovery:
                    open_formats = True
                if sql_schema_re.search(concat_str):
                    schema_evidence = True

            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id == "print":
                    for arg in node.args:
                        if isinstance(arg, ast.Name) and _DF_NAME_RE.match(arg.id):
                            print_df_calls.append(f"cell[{idx}]:print({arg.id})")
                if isinstance(func, ast.Attribute):
                    attr = func.attr
                    if attr == "expanduser":
                        hardcoded_paths.append(f"cell[{idx}]:expanduser()")
                    elif attr == "home" and isinstance(func.value, ast.Name) and func.value.id == "Path":
                        hardcoded_paths.append(f"cell[{idx}]:Path.home()")
                    elif attr in ("info", "DictReader", "keys", "inspect", "get") and not is_template_discovery:
                        if attr in ("info", "DictReader", "keys"):
                            schema_evidence = True
                        elif attr in ("get", "inspect") and isinstance(func.value, ast.Name) and func.value.id in ("dm", "datamesh"):
                            schema_evidence = True
                elif isinstance(func, ast.Name) and func.id in ("datamesh_get_dataproduct", "DictReader"):
                    schema_evidence = True

            if isinstance(node, ast.Attribute) and node.attr in ("dtypes", "columns", "fieldnames"):
                schema_evidence = True

            if isinstance(node, ast.ExceptHandler) and _is_silent_except_handler(node):
                if "get_ipython" not in src:
                    silent_except_pass.append(idx)

        if "%matplotlib" in src and cell.get("execution_count") is not None:
            repro_controls = True

    return {
        "hardcoded_paths": hardcoded_paths,
        "print_df_calls": print_df_calls,
        "silent_except_pass": silent_except_pass,
        "syntax_errors": syntax_errors,
        "schema_evidence": schema_evidence,
        "repro_controls": repro_controls,
        "portable_refs": portable_refs,
        "open_formats": open_formats,
    }


def _extract_notebook_texts(nb_dict: dict[str, Any]) -> tuple[list[str], list[str], list[dict[str, Any]]]:
    md_texts: list[str] = []
    code_texts: list[str] = []
    code_cells: list[dict[str, Any]] = []
    for cell in nb_dict.get("cells", []):
        src = cell.get("source", "")
        src_str = "".join(str(x) for x in src) if isinstance(src, list) else str(src or "")
        if cell.get("cell_type") == "markdown":
            md_texts.append(src_str)
        elif cell.get("cell_type") == "code":
            code_texts.append(src_str)
            code_cells.append(cell)
    return md_texts, code_texts, code_cells


def _is_valid_spatial(spatial: Any) -> tuple[bool, bool]:
    if not isinstance(spatial, dict) or not spatial:
        return False, False
    country = str(spatial.get("country", "") or "").strip()
    regions = spatial.get("regions")
    bbox = spatial.get("bbox")
    if isinstance(regions, list) and regions:
        cleaned = [str(r).strip() for r in regions if str(r).strip()]
        if country.upper() == "BO":
            ok = all(r in BOLIVIA_ISO_DEPARTMENTS for r in cleaned)
            return ok, ok
        return len(cleaned) > 0, False
    if isinstance(bbox, list) and len(bbox) == 4 and all(isinstance(x, (int, float)) for x in bbox):
        return True, False
    return False, False


def _is_valid_temporal(temporal: Any) -> bool:
    if not isinstance(temporal, dict) or not temporal:
        return False
    return any(bool(str(temporal.get(k, "") or "").strip()) for k in ("start", "end", "period"))


def _is_valid_skos_uri(uri: str) -> bool:
    u = uri.strip()
    return u.startswith(("http://", "https://", "wd:Q", "obo:", "skos:", "schema:"))


def _has_verifiable_source(sources: Any) -> bool:
    if not isinstance(sources, list):
        return False
    for s in sources:
        if not isinstance(s, dict):
            continue
        url = str(s.get("url", "") or "").strip()
        triad = str(s.get("triad", "") or "").strip()
        doi = str(s.get("doi", "") or "").strip()
        if _URL_RE.match(url) or _TRIAD_3_RE.match(triad) or _DOI_RE.match(doi):
            return True
    return False


def _strip_boilerplate_md(md_texts: list[str]) -> str:
    kept_lines: list[str] = []
    for block in md_texts:
        for line in block.splitlines():
            if any(marker in line for marker in _TEMPLATE_BOILERPLATE_MARKERS):
                continue
            if line.strip().startswith("- Documentar amenazas a la validez") or line.strip().startswith(
                "- Someter a revisión del `scientific-critic`"
            ):
                continue
            kept_lines.append(line)
    return "\n".join(kept_lines)


def audit_fair_notebook_dict(nb_dict: dict[str, Any], notebook_path: str = "") -> FairAuditReport:
    metadata = nb_dict.get("metadata") or {}
    raw_fair = metadata.get("fair") if isinstance(metadata.get("fair"), dict) else {}
    md_texts, _, code_cells = _extract_notebook_texts(nb_dict)
    all_md = "\n".join(md_texts)
    non_boilerplate_md = _strip_boilerplate_md(md_texts)

    ast_info = inspect_code_cells_ast(code_cells)
    non_empty_code_cells = [
        c for c in code_cells
        if ("".join(c.get("source", [])) if isinstance(c.get("source"), list) else str(c.get("source") or "")).strip()
    ]

    checks: list[FairCheckResult] = []
    recommendations: list[str] = []

    def add_check(code: str, pillar: str, label: str, passed: bool, max_pts: int, detail: str, rec: str) -> None:
        pts = max_pts if passed else 0
        checks.append(FairCheckResult(code=code, pillar=pillar, label=label, passed=passed, points=pts, max_points=max_pts, detail=detail))
        if not passed:
            recommendations.append(f"[{code}] {rec}")

    fid = str(raw_fair.get("id", "")).strip()
    ftitle = str(raw_fair.get("title", "")).strip()
    fdesc = str(raw_fair.get("description", "")).strip()
    has_f1 = bool(fid) and len(ftitle) >= 5 and len(fdesc) >= 20 and "por definir" not in fdesc.lower()
    add_check("F1", "F", "Metadata identity (id, title>=5, description>=20)", has_f1, 8,
              "metadata.fair contains substantive id, title, description" if has_f1 else "Missing or trivial id/title/description in metadata.fair",
              "Set descriptive metadata.fair id, title (>=5 chars), and description (>=20 chars) via set_fair_metadata.")

    kws = _coerce_str_list(raw_fair.get("keywords"))
    rq = str(raw_fair.get("research_question", "")).strip()
    meth = str(raw_fair.get("methodology", "")).strip()
    has_rq_or_meth = (len(rq) >= 12 and "por definir" not in rq.lower()) or (len(meth) >= 12 and "por definir" not in meth.lower())
    has_f2 = len(kws) >= 2 and has_rq_or_meth
    add_check("F2", "F", "Discovery keywords (>=2) & research framing", has_f2, 6,
              f"{len(kws)} keywords, research framing={'yes' if has_rq_or_meth else 'no'}",
              "Add at least 2 keywords and substantive research_question/methodology in metadata.fair.")

    valid_spatial, has_iso_bo = _is_valid_spatial(raw_fair.get("spatial"))
    valid_temporal = _is_valid_temporal(raw_fair.get("temporal"))
    valid_skos = [s for s in _coerce_str_list(raw_fair.get("skos")) if _is_valid_skos_uri(s)]
    has_f3 = valid_spatial or valid_temporal or len(valid_skos) > 0
    add_check("F3", "F", "Validated spatial/temporal coverage or SKOS URIs", has_f3, 6,
              f"spatial={valid_spatial}, temporal={valid_temporal}, skos={len(valid_skos)}",
              "Declare validated spatial (regions/bbox), temporal, or valid SKOS/Wikidata/OBO URIs.")

    has_h1 = bool(re.search(r"^#\s+\S+", all_md, flags=re.MULTILINE))
    h2_count = len(re.findall(r"^##\s+\S+", all_md, flags=re.MULTILINE))
    has_real_md_content = (len(non_boilerplate_md.strip()) >= 120 and "## Ficha FAIR y Metodológica" not in non_boilerplate_md) or (
        has_h1 and h2_count >= 2 and len([ln for ln in non_boilerplate_md.splitlines() if ln.strip() and not ln.startswith("#")]) >= 3
    )
    has_f4 = has_h1 and h2_count >= 2 and has_real_md_content
    add_check("F4", "F", "Structured Markdown headings (H1 + >=2 H2) with real prose", has_f4, 5,
              f"H1={'yes' if has_h1 else 'no'}, H2={h2_count}, substantive_md={'yes' if has_real_md_content else 'no'}",
              "Include a top-level '# Title', >=2 '##' sections, and original analytical prose (not empty template boilerplate).")

    has_a1 = len(ast_info["hardcoded_paths"]) == 0
    add_check("A1", "A", "Zero hardcoded user/home/tmp paths (AST verified)", has_a1, 10,
              "No hardcoded local/user/tmp paths detected" if has_a1 else f"Non-portable path(s): {', '.join(ast_info['hardcoded_paths'][:3])}",
              "Replace /home/, /Users/, C:\\Users\\, /tmp/, expanduser(), and Path.home() with '../data/', HTTPS URLs, or DataMesh triads.")

    sources = raw_fair.get("sources")
    has_source_locator = _has_verifiable_source(sources)
    has_a2 = ast_info["portable_refs"] or has_source_locator
    add_check("A2", "A", "Portable verifiable data references (triads, HTTPS, ../data/)", has_a2, 8,
              "Portable verifiable references detected" if has_a2 else "No valid 3-part DataMesh triad, HTTPS URL, DOI, or '../data/' reference",
              "Reference inputs via '../data/...', HTTPS URLs, or verifiable DataMesh triads in code or metadata.fair.sources.")

    open_fmt_tokens = ("parquet", "csv", "tsv", "json", "geojson", "duckdb", "sqlite", "datapackage")
    sources_text = json.dumps(sources or [], ensure_ascii=False).lower()
    has_a3 = ast_info["open_formats"] or any(tok in sources_text for tok in open_fmt_tokens)
    add_check("A3", "A", "Open, non-proprietary data formats referenced in code/sources", has_a3, 7,
              "Open format evidence detected" if has_a3 else "No open formats (Parquet, CSV, JSON, GeoJSON, DuckDB) in non-boilerplate code/sources",
              "Use open formats (Parquet, CSV, JSON, GeoJSON, DuckDB) in code cells or declared sources.")

    has_i1 = has_source_locator
    add_check("I1", "I", "Verifiable provenance sources (URL, DOI, or DataMesh triad)", has_i1, 9,
              f"{len(sources) if isinstance(sources, list) else 0} source(s) with valid locator" if has_i1 else "metadata.fair.sources lacks valid URL, DOI, or 3-part triad",
              "Register at least one verifiable url (http/https), doi (10.xxxx/...), or 3-part triad (cat:ds:res) in metadata.fair.sources.")

    has_i2 = len(valid_skos) > 0 or has_iso_bo
    add_check("I2", "I", "Explicit semantic/ontological anchors (SKOS/Wikidata/OBO/ISO-BO)", has_i2, 8,
              f"skos_uris={len(valid_skos)}, iso_bo={has_iso_bo}",
              "Declare valid Wikidata/OBO/SKOS URIs in metadata.fair.skos or valid ISO 3166-2:BO codes in metadata.fair.spatial.regions.")

    nbformat_ok = int(nb_dict.get("nbformat", 4) or 0) >= 4
    has_i3 = nbformat_ok and ast_info["schema_evidence"]
    add_check("I3", "I", "Non-comment schema inspection (AST/SQL) and valid nbformat>=4", has_i3, 8,
              f"nbformat={nb_dict.get('nbformat', 4)}, schema_evidence={'yes' if ast_info['schema_evidence'] else 'no'}",
              "Inspect schema in executable code (.info(), .dtypes, .columns, DictReader.fieldnames, LIMIT 1, or dm.get()).")

    lic = str(raw_fair.get("license", "")).strip()
    authors = [a for a in _coerce_str_list(raw_fair.get("authors")) if a != DEFAULT_AUTHOR_PLACEHOLDER]
    has_r1 = (lic in OPEN_LICENSES) and len(authors) > 0
    add_check("R1", "R", "Approved SPDX open license and explicit non-placeholder authorship", has_r1, 7,
              f"license='{lic}' (open={lic in OPEN_LICENSES}), authors={len(authors)}",
              f"Use an approved open license ({', '.join(OPEN_LICENSES[:5])}...) and specify explicit author(s).")

    exec_counts: list[int] = []
    unexecuted_code_cells = 0
    error_cells = 0
    for cell in non_empty_code_cells:
        ec = cell.get("execution_count")
        if isinstance(ec, int) and ec > 0:
            exec_counts.append(ec)
        else:
            unexecuted_code_cells += 1
        for out in cell.get("outputs", []):
            if isinstance(out, dict) and out.get("output_type") == "error":
                error_cells += 1

    monotonic_exec = (
        len(non_empty_code_cells) > 0
        and unexecuted_code_cells == 0
        and exec_counts == sorted(exec_counts)
        and len(set(exec_counts)) == len(exec_counts)
    )
    has_r2 = monotonic_exec and error_cells == 0 and len(ast_info["silent_except_pass"]) == 0 and len(ast_info["syntax_errors"]) == 0
    add_check("R2", "R", "Complete monotonic execution, zero errors, zero silent except:pass", has_r2, 7,
              f"code_cells={len(non_empty_code_cells)}, executed={len(exec_counts)}, unexecuted={unexecuted_code_cells}, errors={error_cells}, silent_except={len(ast_info['silent_except_pass'])}",
              "Execute ALL non-empty code cells monotonically (1..N) with zero error outputs and no silent except:pass handlers.")

    has_r3 = ast_info["repro_controls"] and len(ast_info["print_df_calls"]) == 0 and len(exec_counts) > 0
    add_check("R3", "R", "Executable reproducibility controls (seed/versions/ipympl, no print(df*))", has_r3, 6,
              f"repro_controls={ast_info['repro_controls']}, print_df_calls={len(ast_info['print_df_calls'])}, executed={len(exec_counts)}",
              "Execute reproducibility controls (SEED/sys.version/%matplotlib ipympl) and avoid print(df*).")

    limit_tokens = ("limitaci", "limitation", "validez", "validity", "interpretaci", "interpretation", "sesgo", "bias", "incertidumbre", "uncertainty", "control")
    limit_hits = [ln for ln in non_boilerplate_md.splitlines() if any(tok in ln.lower() for tok in limit_tokens) and len(ln.strip()) >= 20]
    has_r4 = len(limit_hits) >= 1
    add_check("R4", "R", "Substantive interpretation, controls, or validity threats documented", has_r4, 5,
              f"substantive_validity_lines={len(limit_hits)}",
              "Write substantive Markdown sentences (>=20 chars) discussing interpretation, controls, or threats to validity.")

    pillar_scores = {"F": 0, "A": 0, "I": 0, "R": 0}
    for chk in checks:
        pillar_scores[chk.pillar] += chk.points
    total = sum(pillar_scores.values())
    return FairAuditReport(
        notebook_path=notebook_path,
        score=total,
        max_score=100,
        pillar_scores=pillar_scores,
        checks=tuple(checks),
        recommendations=tuple(recommendations),
        is_fair=(
            total >= 75
            and error_cells == 0
            and unexecuted_code_cells == 0
            and len(ast_info["silent_except_pass"]) == 0
            and len(ast_info["syntax_errors"]) == 0
        ),
    )


def format_fair_audit_markdown(report: FairAuditReport) -> str:
    status = "PASS (FAIR)" if report.is_fair else "NEEDS WORK"
    lines = [
        f"### FAIR Audit: {report.score}/{report.max_score} — {status}",
        f"- **Findable:** {report.pillar_scores['F']}/25 | **Accessible:** {report.pillar_scores['A']}/25 | **Interoperable:** {report.pillar_scores['I']}/25 | **Reusable:** {report.pillar_scores['R']}/25",
        "",
        "| Check | Pillar | Score | Status | Detail |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for c in report.checks:
        icon = "PASS" if c.passed else "FAIL"
        lines.append(f"| {c.code} | {c.pillar} | {c.points}/{c.max_points} | {icon} | {c.detail} |")
    if report.recommendations:
        lines.append("\n#### Next Fixes")
        for rec in report.recommendations:
            lines.append(f"- {rec}")
    return "\n".join(lines)


def _format_cff_author(author: str) -> dict[str, str]:
    lower = author.lower()
    if any(hint in lower for hint in _ORG_AUTHOR_HINTS):
        return {"name": author}
    parts = author.split()
    if len(parts) >= 2:
        return {"given-names": " ".join(parts[:-1]), "family-names": parts[-1]}
    return {"name": author}


def _validate_within_root(path: Path, workspace_root: Path | None) -> Path:
    resolved = path.resolve()
    if workspace_root is not None:
        root_resolved = workspace_root.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise ValueError(f"Path '{resolved}' escapes workspace root '{root_resolved}'.") from exc
    return resolved


def _lookup_policy(file_path: Path, resource_policies: dict[str, str] | None) -> str:
    if not resource_policies:
        return "allow_all"
    for key in (str(file_path), file_path.name, file_path.stem):
        if key in resource_policies:
            return str(resource_policies[key]).strip().lower()
    return "allow_all"


def export_fair_bundle_files(
    nb_dict: dict[str, Any],
    nb_filename: str,
    output_dir: Path,
    data_files: list[Path] | None = None,
    input_files: list[Path] | None = None,
    output_files: list[Path] | None = None,
    resource_policies: dict[str, str] | None = None,
    falsification_report: dict[str, Any] | None = None,
    environment_info: dict[str, Any] | None = None,
    workspace_root: Path | None = None,
    generated_by: str = "process:bolivia-research-agent/fair-notebook-tools-cli",
) -> FairExportResult:
    out_root = _validate_within_root(output_dir, workspace_root)
    nb_copy = json.loads(json.dumps(nb_dict))
    raw_fair = nb_copy.get("metadata", {}).get("fair")
    if isinstance(raw_fair, dict) and raw_fair:
        meta = normalize_fair_metadata(raw_fair, preserve_timestamps=True)
    else:
        meta = normalize_fair_metadata({"title": Path(nb_filename).stem})
        nb_copy.setdefault("metadata", {})["fair"] = meta

    audit = audit_fair_notebook_dict(nb_copy, notebook_path=nb_filename)
    (out_root / "notebooks").mkdir(parents=True, exist_ok=True)
    (out_root / "data").mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    safe_nb_name = Path(nb_filename).name
    if not safe_nb_name.endswith(".ipynb"):
        safe_nb_name += ".ipynb"
    nb_dest = out_root / "notebooks" / safe_nb_name
    nb_dest.write_text(json.dumps(nb_copy, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    nb_hash = sha256_file(nb_dest)
    written.append(nb_dest)

    resources: list[dict[str, Any]] = [{
        "name": slugify(Path(safe_nb_name).stem) + "_notebook",
        "path": f"notebooks/{safe_nb_name}",
        "format": "ipynb",
        "mediatype": "application/x-ipynb+json",
        "bytes": nb_dest.stat().st_size,
        "hash": nb_hash,
        "description": "Reproducible Jupyter Notebook artifact",
        "x-policy": "allow_all",
    }]

    seen_data_names: set[str] = set()
    manifest_inputs: list[dict[str, Any]] = [
        {"id": s.get("id", ""), "title": s.get("title", ""), "triad": s.get("triad", ""), "url": s.get("url", ""), "doi": s.get("doi", ""), "kind": "remote_source"}
        for s in meta["sources"]
    ]
    manifest_outputs: list[dict[str, Any]] = []

    def package_local_file(src_file: Path, role: str) -> None:
        src_resolved = _validate_within_root(src_file, workspace_root)
        if not src_resolved.exists() or not src_resolved.is_file():
            raise FileNotFoundError(f"Data file not found: {src_file}")
        policy = _lookup_policy(src_resolved, resource_policies)
        fmt, mtype = _MEDIA_TYPES.get(src_resolved.suffix.lower(), (src_resolved.suffix.lstrip(".") or "bin", "application/octet-stream"))
        src_hash = sha256_file(src_resolved)
        src_bytes = src_resolved.stat().st_size
        inferred = infer_table_schema(src_resolved)

        if policy in RESTRICTED_POLICIES:
            entry = {"name": src_resolved.name, "role": role, "x-policy": policy, "bundled": False, "reason": "Raw microdata withheld per x-policy governance; aggregate outputs or metadata only.", "sha256": src_hash, "bytes": src_bytes, "format": fmt, **({"schema": inferred} if inferred else {})}
            (manifest_inputs if role == "input" else manifest_outputs).append(entry)
            return

        if src_resolved.name in seen_data_names:
            return
        seen_data_names.add(src_resolved.name)
        dest_file = out_root / "data" / src_resolved.name
        if src_resolved != dest_file:
            shutil.copy2(src_resolved, dest_file)
        dest_hash = sha256_file(dest_file)
        dest_bytes = dest_file.stat().st_size
        res_entry: dict[str, Any] = {"name": slugify(dest_file.stem), "path": f"data/{dest_file.name}", "format": fmt, "mediatype": mtype, "bytes": dest_bytes, "hash": dest_hash, "x-policy": policy}
        if inferred:
            res_entry["schema"] = inferred
        resources.append(res_entry)
        written.append(dest_file)
        m_item = {"path": f"data/{dest_file.name}", "role": role, "format": fmt, "bytes": dest_bytes, "sha256": dest_hash, "x-policy": policy, "bundled": True}
        (manifest_inputs if role == "input" else manifest_outputs).append(m_item)

    for f in input_files or []:
        package_local_file(f, "input")
    for f in output_files or []:
        package_local_file(f, "output")
    for f in data_files or []:
        package_local_file(f, "output")

    if environment_info is not None:
        env_dest = out_root / "environment.json"
        env_dest.write_text(json.dumps(environment_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(env_dest)
        resources.append({"name": "runtime_environment", "path": "environment.json", "format": "json", "mediatype": "application/json", "bytes": env_dest.stat().st_size, "hash": sha256_file(env_dest), "description": "Captured Python and library versions", "x-policy": "allow_all"})

    _, _, code_cells = _extract_notebook_texts(nb_copy)
    ast_info = inspect_code_cells_ast(code_cells)
    non_empty_code = [c for c in code_cells if ("".join(c.get("source", [])) if isinstance(c.get("source"), list) else str(c.get("source") or "")).strip()]
    exec_counts = [c.get("execution_count") for c in non_empty_code if isinstance(c.get("execution_count"), int)]
    error_count = sum(1 for c in non_empty_code for o in c.get("outputs", []) if isinstance(o, dict) and o.get("output_type") == "error")
    execution_manifest = {
        "schema_version": "1.0",
        "generated_by": generated_by,
        "generated_at": utc_now_iso(),
        "notebook": {"path": f"notebooks/{safe_nb_name}", "sha256": nb_hash, "bytes": nb_dest.stat().st_size, "code_cells": len(non_empty_code), "executed_cells": len(exec_counts), "monotonic_execution": len(non_empty_code) > 0 and len(exec_counts) == len(non_empty_code) and exec_counts == sorted(exec_counts) and len(set(exec_counts)) == len(exec_counts), "error_cells": error_count, "silent_except_pass": len(ast_info["silent_except_pass"])},
        "inputs": manifest_inputs,
        "outputs": manifest_outputs,
        "fair_audit": {"score": audit.score, "max_score": audit.max_score, "pillar_scores": audit.pillar_scores, "is_fair": audit.is_fair},
        **({"falsification": falsification_report} if falsification_report else {}),
    }
    manifest_path = out_root / "execution_manifest.json"
    manifest_path.write_text(json.dumps(execution_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(manifest_path)
    resources.append({"name": "execution_manifest", "path": "execution_manifest.json", "format": "json", "mediatype": "application/json", "bytes": manifest_path.stat().st_size, "hash": sha256_file(manifest_path), "description": "Verifiable inputs -> notebook execution -> outputs cryptographic manifest", "x-policy": "allow_all"})

    datapackage = {
        "$schema": "https://datapackage.org/profiles/2.0/datapackage.json",
        "name": meta["id"],
        "title": meta["title"],
        "description": meta["description"] or f"FAIR research bundle for {meta['title']}",
        "version": "1.0.0",
        "created": meta["updated_at"],
        "licenses": [{"name": meta["license"]}],
        "keywords": meta["keywords"],
        "contributors": [{"title": a, "roles": ["author"]} for a in meta["authors"]],
        "sources": [{"title": s.get("title", ""), "path": s.get("url") or s.get("triad") or s.get("doi") or ""} for s in meta["sources"] if s.get("title") or s.get("url") or s.get("triad") or s.get("doi")],
        "spatial": meta["spatial"] or {"country": "BO"},
        "temporal": meta["temporal"],
        "resources": resources,
    }
    dp_json_path = out_root / "datapackage.json"
    dp_json_path.write_text(json.dumps(datapackage, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(dp_json_path)

    dp_yaml_path = out_root / "datapackage.yaml"
    dp_yaml_path.write_text(yaml_dump_simple(datapackage) + "\n", encoding="utf-8")
    written.append(dp_yaml_path)

    lineage_sources = [{"url": s["url"], "title": s["title"]} if s.get("url") else {"triad": s.get("triad", ""), "title": s["title"]} for s in meta["sources"]]
    index_frontmatter: dict[str, Any] = {
        "okf_version": "0.2",
        "type": "ResearchNotebook",
        "id": meta["id"],
        "title": meta["title"],
        "description": meta["description"] or f"FAIR research notebook bundle: {meta['title']}",
        "conformsTo": meta["conforms_to"],
        "license": meta["license"],
        "keywords": meta["keywords"],
        "spatial": meta["spatial"] or {"country": "BO"},
        "temporal": meta["temporal"],
        "skos": meta["skos"],
        "contracts": [{"type": "datapackage", "path": "./datapackage.yaml"}],
        "sources": [{"id": s["id"], "title": s["title"], **({"url": s["url"]} if s.get("url") else {}), **({"triad": s["triad"]} if s.get("triad") else {}), **({"doi": s["doi"]} if s.get("doi") else {}), "last_modified": s.get("accessed_at") or meta["updated_at"]} for s in meta["sources"]],
        "generated": {"by": generated_by, "at": meta["updated_at"]},
        "lineage": {"source": lineage_sources, "transformations": [{"tool": f"notebooks/{safe_nb_name}", "type": "jupyter-notebook", "hash": nb_hash}], "version": "1.0.0", "updated_at": meta["updated_at"]},
        "fair_score": audit.score,
    }
    index_body_lines = [
        f"# {meta['title']}", "", meta["description"] or "Investigación científica reproducible empaquetada bajo estándares FAIR y OKF/ODKF v0.2.", "",
        "## Pregunta de Investigación y Metodología",
        f"- **Pregunta de investigación:** {meta['research_question'] or 'No especificada.'}",
        f"- **Metodología:** {meta['methodology'] or 'No especificada.'}",
        f"- **Puntaje FAIR:** `{audit.score}/100` (`{'FAIR' if audit.is_fair else 'En progreso'}`)", "",
        "## Artefactos y Contratos",
        f"- Notebook principal: [`notebooks/{safe_nb_name}`](./notebooks/{safe_nb_name}) (`{nb_hash}`)",
        "- Manifiesto de ejecución verificable: [`execution_manifest.json`](./execution_manifest.json)",
        "- Contrato Frictionless: [`datapackage.yaml`](./datapackage.yaml) | [`datapackage.json`](./datapackage.json)",
        "- Empaquetado RO-Crate 1.1: [`ro-crate-metadata.json`](./ro-crate-metadata.json)",
        "- Citación estándar: [`CITATION.cff`](./CITATION.cff)",
        "- Bitácora OKF: [`log.md`](./log.md)", "",
        "## Validación y Reproducción", "```bash", "datamesh validate .", "```",
    ]
    index_path = out_root / "index.md"
    index_path.write_text(f"---\n{yaml_dump_simple(index_frontmatter)}\n---\n\n" + "\n".join(index_body_lines) + "\n", encoding="utf-8")
    written.append(index_path)

    ro_graph: list[dict[str, Any]] = [
        {"@id": "ro-crate-metadata.json", "@type": "CreativeWork", "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"}, "about": {"@id": "./"}},
        {"@id": "./", "@type": "Dataset", "name": meta["title"], "description": meta["description"] or meta["title"], "datePublished": meta["updated_at"], "license": {"@id": f"https://spdx.org/licenses/{meta['license']}"}, "keywords": meta["keywords"], "hasPart": [{"@id": r["path"]} for r in resources]},
    ]
    for r in resources:
        ro_graph.append({"@id": r["path"], "@type": "File", "name": Path(r["path"]).name, "encodingFormat": r["mediatype"], "contentSize": r["bytes"], "sha256": r["hash"].removeprefix("sha256:")})
    ro_crate_path = out_root / "ro-crate-metadata.json"
    ro_crate_path.write_text(json.dumps({"@context": RO_CRATE_CONTEXT, "@graph": ro_graph}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(ro_crate_path)

    cff_authors = [_format_cff_author(a) for a in meta["authors"]]
    cff_refs = [{"type": "data", "title": s["title"], **({"url": s["url"]} if s.get("url") else {}), **({"doi": s["doi"]} if s.get("doi") else {})} for s in meta["sources"] if s.get("url") or s.get("doi")]
    citation_data: dict[str, Any] = {"cff-version": "1.2.0", "title": meta["title"], "message": "If you use this research notebook bundle, please cite it using these metadata.", "type": "dataset", "authors": cff_authors, "date-released": meta["updated_at"][:10], "license": meta["license"], "keywords": meta["keywords"] or ["fair", "bolivia", "datamesh"]}
    if cff_refs:
        citation_data["references"] = cff_refs
    citation_path = out_root / "CITATION.cff"
    citation_path.write_text(yaml_dump_simple(citation_data) + "\n", encoding="utf-8")
    written.append(citation_path)

    today = meta["updated_at"][:10]
    new_entry = f"## {today}: Exported FAIR bundle `{meta['id']}` (score {audit.score}/100)\n\n- Notebook: `notebooks/{safe_nb_name}` (`{nb_hash}`)\n- Resources packaged: {len(resources)}\n"
    log_path = out_root / "log.md"
    if log_path.exists():
        log_path.write_text(new_entry + "\n" + log_path.read_text(encoding="utf-8").strip() + "\n", encoding="utf-8")
    else:
        log_path.write_text("# Research Bundle Changelog\n\n" + new_entry, encoding="utf-8")
    written.append(log_path)

    return FairExportResult(output_dir=str(out_root), files_written=tuple(str(p.relative_to(out_root)) for p in written), fair_score=audit.score, notebook_sha256=nb_hash, datapackage_path=str(dp_json_path), index_path=str(index_path), ro_crate_path=str(ro_crate_path), citation_path=str(citation_path), execution_manifest_path=str(manifest_path))


def _extract_frontmatter_text(md_text: str) -> str | None:
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return "\n".join(lines[1:i])
    return None


def verify_fair_bundle_dir(bundle_dir: Path) -> BundleVerificationReport:
    bdir = bundle_dir.resolve()
    checks: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []
    verified_resources: list[str] = []

    for fname in ("index.md", "datapackage.json", "datapackage.yaml", "ro-crate-metadata.json", "CITATION.cff", "log.md"):
        fpath = bdir / fname
        if fpath.exists() and fpath.is_file():
            checks.append(f"file:{fname}:OK")
        else:
            errors.append(f"Missing required bundle file: {fname}")

    index_fm: dict[str, Any] = {}
    if (bdir / "index.md").exists():
        fm = _extract_frontmatter_text((bdir / "index.md").read_text(encoding="utf-8"))
        if fm is None:
            errors.append("index.md missing YAML frontmatter delimited by '---'.")
        else:
            for key in ("type:", "conformsTo:", "contracts:", "lineage:"):
                if key not in fm:
                    errors.append(f"index.md frontmatter missing '{key[:-1]}'.")
            for ts in re.findall(r"(?:at|updated_at|last_modified):\s*[\"']?([^\s\"'\n]+)[\"']?", fm):
                if not _ISO_UTC_RE.match(ts):
                    errors.append(f"Non-UTC or invalid ISO 8601 timestamp in index.md: '{ts}'")
            try:
                parsed_fm = parse_simple_yaml(fm)
                if isinstance(parsed_fm, dict):
                    index_fm = parsed_fm
            except ValueError as exc:
                errors.append(f"Invalid YAML in index.md frontmatter: {exc}")
            checks.append("index.md:frontmatter:checked")

    dp_json_hashes: dict[str, tuple[str, int | None]] = {}
    if (bdir / "datapackage.json").exists():
        try:
            dp = json.loads((bdir / "datapackage.json").read_text(encoding="utf-8"))
            res_list = dp.get("resources", [])
            if not isinstance(res_list, list) or not res_list:
                errors.append("datapackage.json declares no resources.")
            else:
                for res in res_list:
                    rel = str(res.get("path", "") or "")
                    declared_hash = str(res.get("hash", "") or "")
                    declared_bytes = res.get("bytes")
                    res_path = (bdir / rel).resolve()
                    try:
                        res_path.relative_to(bdir)
                    except ValueError:
                        errors.append(f"Resource path escapes bundle root: {rel}")
                        continue
                    if not res_path.exists():
                        errors.append(f"Declared resource missing on disk: {rel}")
                        continue
                    if declared_bytes is not None and res_path.stat().st_size != declared_bytes:
                        errors.append(f"Byte size mismatch in datapackage.json for {rel}: expected {declared_bytes}, got {res_path.stat().st_size}")
                    if declared_hash:
                        actual_hash = sha256_file(res_path)
                        dp_json_hashes[rel] = (actual_hash, declared_bytes)
                        if actual_hash != declared_hash:
                            errors.append(f"SHA-256 mismatch for {rel}: expected {declared_hash}, got {actual_hash}")
                        else:
                            verified_resources.append(f"{rel} ({actual_hash})")
                    else:
                        warnings.append(f"Resource {rel} has no SHA-256 hash.")
                checks.append("datapackage.json:hashes:checked")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in datapackage.json: {exc}")

    if (bdir / "datapackage.yaml").exists():
        try:
            dp_y = parse_simple_yaml((bdir / "datapackage.yaml").read_text(encoding="utf-8"))
            if not isinstance(dp_y, dict) or not isinstance(dp_y.get("resources"), list):
                errors.append("datapackage.yaml missing resources list.")
            else:
                yaml_map = {str(r.get("path", "")): str(r.get("hash", "")) for r in dp_y["resources"] if isinstance(r, dict)}
                for rel, (actual_hash, _) in dp_json_hashes.items():
                    if rel not in yaml_map:
                        errors.append(f"datapackage.yaml missing resource declared in datapackage.json: {rel}")
                    elif yaml_map[rel] != actual_hash:
                        errors.append(f"datapackage.yaml SHA-256 mismatch for {rel}: expected {actual_hash}, got {yaml_map[rel]}")
                checks.append("datapackage.yaml:parity:checked")
        except ValueError as exc:
            errors.append(f"Invalid YAML syntax in datapackage.yaml: {exc}")

    if (bdir / "ro-crate-metadata.json").exists():
        try:
            ro = json.loads((bdir / "ro-crate-metadata.json").read_text(encoding="utf-8"))
            graph = ro.get("@graph", [])
            ids = {item.get("@id") for item in graph if isinstance(item, dict)}
            if "@context" not in ro or "./" not in ids or "ro-crate-metadata.json" not in ids:
                errors.append("ro-crate-metadata.json missing required @context, './', or descriptor entry.")
            else:
                for node in graph:
                    if not isinstance(node, dict) or node.get("@type") != "File":
                        continue
                    rel = str(node.get("@id", "") or "")
                    fpath = (bdir / rel).resolve()
                    try:
                        fpath.relative_to(bdir)
                    except ValueError:
                        errors.append(f"RO-Crate File path escapes bundle root: {rel}")
                        continue
                    if not fpath.exists():
                        errors.append(f"RO-Crate File missing on disk: {rel}")
                        continue
                    expected_hex = str(node.get("sha256", "") or "")
                    actual_hex = sha256_file(fpath).removeprefix("sha256:")
                    if not expected_hex or expected_hex != actual_hex:
                        errors.append(f"RO-Crate SHA-256 mismatch for {rel}: expected {expected_hex or '<empty>'}, got {actual_hex}")
                    if "contentSize" in node and fpath.stat().st_size != node["contentSize"]:
                        errors.append(f"RO-Crate contentSize mismatch for {rel}: expected {node['contentSize']}, got {fpath.stat().st_size}")
                checks.append("ro-crate-metadata.json:OK")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in ro-crate-metadata.json: {exc}")

    lineage = index_fm.get("lineage") if isinstance(index_fm.get("lineage"), dict) else {}
    for tr in (lineage.get("transformations") if isinstance(lineage.get("transformations"), list) else []):
        if not isinstance(tr, dict):
            continue
        nb_rel = str(tr.get("tool", "") or "")
        tr_hash = str(tr.get("hash", "") or "")
        if nb_rel:
            nb_file = (bdir / nb_rel).resolve()
            if not nb_file.exists():
                errors.append(f"index.md lineage notebook missing on disk: {nb_rel}")
            else:
                actual_nb_hash = sha256_file(nb_file)
                if tr_hash and tr_hash != actual_nb_hash:
                    errors.append(f"index.md lineage SHA-256 mismatch for {nb_rel}: expected {tr_hash}, got {actual_nb_hash}")
                if "fair_score" in index_fm:
                    try:
                        reaudit = audit_fair_notebook_dict(json.loads(nb_file.read_text(encoding="utf-8")), notebook_path=nb_rel)
                        if int(index_fm["fair_score"]) != reaudit.score:
                            errors.append(f"index.md fair_score ({index_fm['fair_score']}) disagrees with notebook re-audit ({reaudit.score})")
                    except Exception as exc:
                        errors.append(f"Unable to re-audit packaged notebook {nb_rel}: {exc}")

    if (bdir / "execution_manifest.json").exists():
        try:
            em = json.loads((bdir / "execution_manifest.json").read_text(encoding="utf-8"))
            nb_em = em.get("notebook", {})
            nb_rel = str(nb_em.get("path", "") or "")
            if nb_rel:
                nb_file = (bdir / nb_rel).resolve()
                if not nb_file.exists():
                    errors.append(f"execution_manifest.json notebook missing: {nb_rel}")
                elif nb_em.get("sha256") != sha256_file(nb_file):
                    errors.append(f"execution_manifest.json notebook SHA-256 mismatch for {nb_rel}")
            for group_name in ("inputs", "outputs"):
                for item in em.get(group_name, []):
                    if not isinstance(item, dict) or not item.get("bundled"):
                        continue
                    rel = str(item.get("path", "") or "")
                    fpath = (bdir / rel).resolve()
                    if not fpath.exists() or item.get("sha256") != sha256_file(fpath):
                        errors.append(f"execution_manifest.json SHA-256 mismatch or missing for {rel}")
            checks.append("execution_manifest.json:OK")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in execution_manifest.json: {exc}")
    else:
        warnings.append("execution_manifest.json not present (legacy bundle).")

    if (bdir / "CITATION.cff").exists():
        cit_text = (bdir / "CITATION.cff").read_text(encoding="utf-8")
        for key in ("cff-version:", "title:", "message:", "authors:"):
            if key not in cit_text:
                errors.append(f"CITATION.cff missing '{key[:-1]}'.")
        checks.append("CITATION.cff:checked")

    if (bdir / "log.md").exists():
        log_text = (bdir / "log.md").read_text(encoding="utf-8")
        if not re.search(r"^##\s+\d{4}-\d{2}-\d{2}", log_text, flags=re.MULTILINE):
            warnings.append("log.md has no '## YYYY-MM-DD' entry heading.")
        else:
            checks.append("log.md:OK")

    return BundleVerificationReport(bundle_dir=str(bdir), valid=len(errors) == 0, checks=tuple(checks), errors=tuple(errors), warnings=tuple(warnings), verified_resources=tuple(verified_resources))


def execute_notebook_stdlib(nb_path: Path) -> tuple[dict[str, Any], int, int]:
    """Execute all code cells of a notebook cleanly top-to-bottom in a fresh Python subprocess."""
    runner_code = r"""
import ast, contextlib, io, json, os, sys, traceback
from pathlib import Path

nb_path = Path(sys.argv[1]).resolve()
nb = json.loads(nb_path.read_text(encoding="utf-8"))
os.chdir(str(nb_path.parent))

def strip_magics(src):
    return "\n".join(
        (ln[:len(ln)-len(ln.lstrip())] + "# __magic__: " + ln.lstrip()) if ln.lstrip().startswith(("%", "!")) else ln
        for ln in src.splitlines()
    )

ns = {"__name__": "__main__"}
ec = 0
passed = 0
failed = 0

for cell in nb.get("cells", []):
    if cell.get("cell_type") != "code":
        continue
    raw = cell.get("source", "")
    src = "".join(raw) if isinstance(raw, list) else str(raw or "")
    if not src.strip():
        cell["outputs"] = []
        cell["execution_count"] = None
        continue
    ec += 1
    cell["execution_count"] = ec
    cell_outputs = []
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    cleaned = strip_magics(src)
    try:
        tree = ast.parse(cleaned)
        body = tree.body
        last_expr = None
        if body and isinstance(body[-1], ast.Expr):
            last_expr = ast.Expression(body.pop().value)
        mod = ast.Module(body=body, type_ignores=[])
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            exec(compile(mod, f"<cell-{ec}>", "exec"), ns)
            if last_expr is not None:
                val = eval(compile(last_expr, f"<cell-{ec}>", "eval"), ns)
                if val is not None:
                    cell_outputs.append({
                        "output_type": "execute_result",
                        "execution_count": ec,
                        "metadata": {},
                        "data": {"text/plain": repr(val)},
                    })
        if stdout_buf.getvalue():
            cell_outputs.insert(0, {"output_type": "stream", "name": "stdout", "text": stdout_buf.getvalue()})
        if stderr_buf.getvalue():
            cell_outputs.append({"output_type": "stream", "name": "stderr", "text": stderr_buf.getvalue()})
        passed += 1
    except Exception as exc:
        if stdout_buf.getvalue():
            cell_outputs.append({"output_type": "stream", "name": "stdout", "text": stdout_buf.getvalue()})
        cell_outputs.append({
            "output_type": "error",
            "ename": type(exc).__name__,
            "evalue": str(exc),
            "traceback": traceback.format_exc().splitlines(),
        })
        failed += 1
    cell["outputs"] = cell_outputs

nb_path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps({"passed": passed, "failed": failed, "executed": ec}))
"""
    proc = subprocess.run([sys.executable, "-c", runner_code, str(nb_path.resolve())], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Subprocess execution failed: {proc.stderr or proc.stdout}")
    summary = json.loads(proc.stdout.strip().splitlines()[-1])
    nb_updated = json.loads(nb_path.read_text(encoding="utf-8"))
    return nb_updated, int(summary["passed"]), int(summary["failed"])


def cmd_init(args: argparse.Namespace) -> int:
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    spatial_val: Any = {"country": "BO"} if args.template == "fair_bolivia" else {}
    if args.spatial:
        spatial_val = json.loads(args.spatial) if args.spatial.strip().startswith("{") else args.spatial
    temporal_val: Any = {}
    if args.temporal:
        temporal_val = json.loads(args.temporal) if args.temporal.strip().startswith("{") else args.temporal
    meta = normalize_fair_metadata({
        "id": args.id,
        "title": args.title or out_path.stem.replace("_", " ").replace("-", " ").title(),
        "description": args.description,
        "license": args.license,
        "keywords": args.keywords,
        "research_question": args.question,
        "methodology": args.methodology,
        "spatial": spatial_val,
        "temporal": temporal_val,
        "skos": args.skos,
        "sources": args.sources,
        "authors": args.authors or None,
    })
    cells = build_research_notebook_cells(args.template, meta)
    nb_dict = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"kernelspec": {"display_name": "Python 3 (.venv)", "language": "python", "name": "python3"}, "language_info": {"name": "python"}, "fair": meta},
        "cells": cells,
    }
    out_path.write_text(json.dumps(nb_dict, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "created", "path": str(out_path), "template": args.template, "cells": len(cells)}, indent=2, ensure_ascii=False))
    return 0


def cmd_set_metadata(args: argparse.Namespace) -> int:
    nb_path = Path(args.notebook).resolve()
    nb_dict = json.loads(nb_path.read_text(encoding="utf-8"))
    existing = nb_dict.get("metadata", {}).get("fair") if isinstance(nb_dict.get("metadata"), dict) else {}
    spatial_val: Any = None
    if args.spatial:
        spatial_val = json.loads(args.spatial) if args.spatial.strip().startswith("{") else args.spatial
    temporal_val: Any = None
    if args.temporal:
        temporal_val = json.loads(args.temporal) if args.temporal.strip().startswith("{") else args.temporal
    updated = normalize_fair_metadata(
        {
            "id": args.id,
            "title": args.title,
            "description": args.description,
            "license": args.license,
            "keywords": args.keywords or None,
            "research_question": args.question,
            "methodology": args.methodology,
            "spatial": spatial_val,
            "temporal": temporal_val,
            "skos": args.skos or None,
            "sources": args.sources or None,
            "authors": args.authors or None,
        },
        existing=existing if isinstance(existing, dict) else {},
    )
    nb_dict.setdefault("metadata", {})["fair"] = updated
    nb_path.write_text(json.dumps(nb_dict, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "updated", "path": str(nb_path), "fair": updated}, indent=2, ensure_ascii=False))
    return 0


def cmd_execute(args: argparse.Namespace) -> int:
    nb_path = Path(args.notebook).resolve()
    _, passed, failed = execute_notebook_stdlib(nb_path)
    out = {"path": str(nb_path), "passed": passed, "failed": failed, "reproducible": failed == 0}
    print(json.dumps(out, indent=2, ensure_ascii=False) if args.json else f"Executed {nb_path}: passed={passed}, failed={failed}")
    return 0 if failed == 0 else 1


def cmd_audit(args: argparse.Namespace) -> int:
    nb_path = Path(args.notebook).resolve()
    nb_dict = json.loads(nb_path.read_text(encoding="utf-8"))
    report = audit_fair_notebook_dict(nb_dict, notebook_path=str(nb_path))
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False) if args.json else format_fair_audit_markdown(report))
    return 2 if report.score < args.min_score else 0


def cmd_export(args: argparse.Namespace) -> int:
    nb_path = Path(args.notebook).resolve()
    nb_dict = json.loads(nb_path.read_text(encoding="utf-8"))
    policies: dict[str, str] = {}
    for item in args.policies or []:
        if "=" in item:
            k, _, v = item.partition("=")
            policies[k.strip()] = v.strip()
    res = export_fair_bundle_files(
        nb_dict=nb_dict,
        nb_filename=nb_path.name,
        output_dir=Path(args.out).resolve(),
        data_files=[Path(p).resolve() for p in (args.data or [])],
        input_files=[Path(p).resolve() for p in (args.inputs or [])],
        output_files=[Path(p).resolve() for p in (args.outputs or [])],
        resource_policies=policies or None,
        environment_info={"python": sys.version.split()[0], "exported_by": "fair_notebook_tools.py"},
    )
    print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False) if args.json else f"Exported FAIR bundle to {res.output_dir} (score={res.fair_score}/100, sha256={res.notebook_sha256})")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    report = verify_fair_bundle_dir(Path(args.bundle_dir))
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(f"Bundle {report.bundle_dir}: {'VALID' if report.valid else 'INVALID'} ({len(report.verified_resources)} verified resource(s))")
        for err in report.errors:
            print(f"  ERROR: {err}")
    return 0 if report.valid else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FAIR Research Notebook scaffolding, execution, auditing, export, and verification CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a structured FAIR notebook")
    p_init.add_argument("output")
    p_init.add_argument("--template", choices=["fair_bolivia", "imrad", "blank"], default="fair_bolivia")
    p_init.add_argument("--title", default=None)
    p_init.add_argument("--id", default=None)
    p_init.add_argument("--description", default=None)
    p_init.add_argument("--license", default="CC-BY-4.0")
    p_init.add_argument("--keywords", action="append", default=[])
    p_init.add_argument("--question", default=None)
    p_init.add_argument("--methodology", default=None)
    p_init.add_argument("--spatial", default=None)
    p_init.add_argument("--temporal", default=None)
    p_init.add_argument("--skos", action="append", default=[])
    p_init.add_argument("--source", action="append", dest="sources", default=[])
    p_init.add_argument("--author", action="append", dest="authors", default=[])

    p_meta = sub.add_parser("set-metadata", help="Update metadata.fair inside an existing notebook")
    p_meta.add_argument("notebook")
    p_meta.add_argument("--id", default=None)
    p_meta.add_argument("--title", default=None)
    p_meta.add_argument("--description", default=None)
    p_meta.add_argument("--license", default=None)
    p_meta.add_argument("--keywords", action="append", default=[])
    p_meta.add_argument("--question", default=None)
    p_meta.add_argument("--methodology", default=None)
    p_meta.add_argument("--spatial", default=None)
    p_meta.add_argument("--temporal", default=None)
    p_meta.add_argument("--skos", action="append", default=[])
    p_meta.add_argument("--source", action="append", dest="sources", default=[])
    p_meta.add_argument("--author", action="append", dest="authors", default=[])

    p_exec = sub.add_parser("execute", help="Execute all code cells cleanly in a fresh Python subprocess")
    p_exec.add_argument("notebook")
    p_exec.add_argument("--json", action="store_true")

    p_audit = sub.add_parser("audit", help="Audit a notebook against 14 hardened FAIR checks (0-100)")
    p_audit.add_argument("notebook")
    p_audit.add_argument("--min-score", type=int, default=0)
    p_audit.add_argument("--json", action="store_true")

    p_export = sub.add_parser("export", help="Export notebook as OKF v0.2 + DataPackage + RO-Crate + CITATION.cff + execution_manifest.json")
    p_export.add_argument("notebook")
    p_export.add_argument("--out", required=True)
    p_export.add_argument("--data", action="append", default=[])
    p_export.add_argument("--input", action="append", dest="inputs", default=[])
    p_export.add_argument("--output", action="append", dest="outputs", default=[])
    p_export.add_argument("--policy", action="append", dest="policies", default=[], help="file=allow_all|zero_microdata|deny")
    p_export.add_argument("--json", action="store_true")

    p_verify = sub.add_parser("verify-bundle", help="Verify FAIR bundle metadata, cross-file parity, and SHA-256 integrity")
    p_verify.add_argument("bundle_dir")
    p_verify.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "set-metadata":
        return cmd_set_metadata(args)
    if args.command == "execute":
        return cmd_execute(args)
    if args.command == "audit":
        return cmd_audit(args)
    if args.command == "export":
        return cmd_export(args)
    if args.command == "verify-bundle":
        return cmd_verify(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
