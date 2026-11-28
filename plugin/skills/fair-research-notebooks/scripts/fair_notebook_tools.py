#!/usr/bin/env python3
"""Standalone pure-stdlib CLI for scaffolding, auditing, exporting, and verifying FAIR notebooks.

Provides exact algorithmic parity with `data_shield_mcp.fair` without requiring
external packages, making it usable anywhere the plugin is installed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OKF_CONFORMS_TO = "https://openknowledge.org/okf/v0.2"
RO_CRATE_CONTEXT = "https://w3id.org/ro/crate/1.1/context"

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

_HARDCODED_PATH_RE = re.compile(
    r"""(['"])(?:/home/[^/\s'"]+/|/Users/[^/\s'"]+/|[A-Za-z]:\\Users\\[^\\\s'"]+\\)"""
)
_TRIAD_RE = re.compile(r"""['"][a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+(?::[a-zA-Z0-9._-]+)?['"]""")
_ISO_UTC_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
_PRINT_DF_RE = re.compile(r"\bprint\s*\(\s*(?:df|data|frame|table)\b")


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
                    vals = [str(row.get(key, "")) for row in data[:sample_rows] if isinstance(row, dict) and row.get(key) is not None]
                    fields.append({"name": str(key), "type": _infer_scalar_type(vals)})
                return {"fields": fields}
        except (OSError, json.JSONDecodeError):
            return None
    return None


def _yaml_needs_quotes(text: str) -> bool:
    if text == "":
        return True
    if text.lower() in {"true", "false", "null", "none", "~", "yes", "no", "on", "off"}:
        return True
    if text[0] in "-?:,[]{}#&*!|>'\"%@`" or text[-1].isspace() or text[0].isspace():
        return True
    if any(ch in text for ch in (": ", " #", "\n", "\r", "\t")):
        return True
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text):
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
                if not v:
                    lines.append(f"{prefix}{key_str}: {{}}")
                else:
                    lines.append(f"{prefix}{key_str}:")
                    lines.append(yaml_dump_simple(v, indent + 2))
            elif isinstance(v, list):
                if not v:
                    lines.append(f"{prefix}{key_str}: []")
                else:
                    lines.append(f"{prefix}{key_str}:")
                    lines.append(yaml_dump_simple(v, indent + 2))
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


def _coerce_str_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [p.strip() for p in val.split(",") if p.strip()]
    if isinstance(val, (list, tuple, set)):
        return [str(x).strip() for x in val if str(x).strip()]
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
            normalized.append({
                "id": f"source-{idx}",
                "title": text,
                "url": text if is_url else "",
                "triad": text if (":" in text and not is_url) else "",
                "accessed_at": now,
                "license": "",
            })
        elif isinstance(item, dict):
            url = str(item.get("url", "") or "").strip()
            triad = str(item.get("triad", "") or "").strip()
            title = str(item.get("title") or item.get("name") or triad or url or f"source-{idx}").strip()
            sid = str(item.get("id") or slugify(title) or f"source-{idx}").strip()
            normalized.append({
                "id": sid,
                "title": title,
                "url": url,
                "triad": triad,
                "accessed_at": str(item.get("accessed_at") or now),
                "license": str(item.get("license", "") or "").strip(),
            })
    return normalized


def normalize_fair_metadata(raw: dict[str, Any] | None = None, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    base = dict(existing or {})
    incoming = dict(raw or {})
    merged: dict[str, Any] = {**base, **{k: v for k, v in incoming.items() if v is not None}}
    now = utc_now_iso()
    title = str(merged.get("title") or "Investigación FAIR Reproducible").strip()
    fair_id = slugify(str(merged.get("id") or title))
    authors = _coerce_str_list(merged.get("authors")) or ["Investigador Bolivia Research Agent"]
    spatial_raw = merged.get("spatial")
    if isinstance(spatial_raw, dict):
        spatial = dict(spatial_raw)
    elif isinstance(spatial_raw, str) and spatial_raw.strip():
        spatial = {"country": "BO", "regions": [spatial_raw.strip()]}
    else:
        spatial = {}
    temporal_raw = merged.get("temporal")
    if isinstance(temporal_raw, dict):
        temporal = dict(temporal_raw)
    elif isinstance(temporal_raw, str) and temporal_raw.strip():
        temporal = {"period": temporal_raw.strip()}
    else:
        temporal = {}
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
        "created_at": str(merged.get("created_at") or now),
        "updated_at": now,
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
            _make_cell(
                "markdown",
                (
                    f"# {title}\n\n"
                    f"- **ID FAIR:** `{meta['id']}`\n"
                    f"- **Autores:** {authors}\n"
                    f"- **Licencia:** `{lic}`\n"
                    f"- **Pregunta de Investigación:** {rq}\n"
                    f"- **Metodología:** {meth}\n"
                    f"- **Estándar:** OKF / ODKF v0.2 (`{meta['conforms_to']}`)"
                ),
            ),
            _make_cell("code", setup_code),
            _make_cell(
                "markdown",
                (
                    "## 1. Introduction & Literature Context\n\n"
                    "- Synthesize prior evidence from Antigravity `science` literature skills "
                    "(OpenAlex, PubMed, EuropePMC, arXiv, bioRxiv) and `notebooklm`.\n"
                    "- Record DOIs, ontology terms (`embl-ebi-ols`), and explicit hypotheses."
                ),
            ),
            _make_cell(
                "markdown",
                (
                    "## 2. Methods & Schema Verification\n\n"
                    "- Verify schemas before querying (`LIMIT 1`, `df.info()`, `.dtypes`).\n"
                    "- Use portable relative paths (`../data/...`), HTTPS URIs, or DataMesh triads."
                ),
            ),
            _make_cell(
                "code",
                (
                    "# Verificación de esquema y carga reproducible\n"
                    "# import pandas as pd\n"
                    "# df = pd.read_parquet('../data/dataset.parquet')\n"
                    "# df.info()\n"
                    "'Listo para cargar datos y verificar esquemas'"
                ),
            ),
            _make_cell(
                "markdown",
                (
                    "## 3. Results (Facts vs. Interpretation)\n\n"
                    "Present observed metrics strictly grounded in executed outputs, followed by "
                    "explicitly labeled statistical/domain interpretations."
                ),
            ),
            _make_cell(
                "markdown",
                (
                    "## 4. Discussion, Threats to Validity & FAIR Export\n\n"
                    "- Document limitations, biases, and reproducibility controls.\n"
                    "- Run `audit_fair_notebook` and `export_fair_bundle` before sharing."
                ),
            ),
        ]

    return [
        _make_cell(
            "markdown",
            (
                f"# {title}\n\n"
                f"## Ficha FAIR y Metodológica\n"
                f"- **ID FAIR:** `{meta['id']}`\n"
                f"- **Autores:** {authors}\n"
                f"- **Licencia:** `{lic}`\n"
                f"- **Pregunta de Investigación:** {rq}\n"
                f"- **Diseño Metodológico:** {meth}\n"
                f"- **Cobertura Espacial:** Bolivia (`ISO 3166-2:BO`)\n"
                f"- **Estándar:** OKF / ODKF v0.2 (`{meta['conforms_to']}`)"
            ),
        ),
        _make_cell("code", setup_code),
        _make_cell(
            "markdown",
            (
                "## 1. Marco Teórico y Antecedentes (`science` + `notebooklm`)\n\n"
                "- **Literatura científica:** Consultar literatura primaria mediante las skills de `science` "
                "(`literature-search-openalex`, `literature-search-pubmed`, `literature-search-europepmc`, "
                "`literature-search-arxiv`) y contrastar en memoria persistente con `notebooklm`.\n"
                "- **Anclaje semántico / ontológico:** Mapear conceptos biomédicos/ambientales con `embl-ebi-ols` "
                "y códigos territoriales bolivianos (`ISO 3166-2:BO`, códigos INE, Wikidata SKOS)."
            ),
        ),
        _make_cell(
            "markdown",
            (
                "## 2. Descubrimiento Soberano y Verificación de Esquemas (`datosbolivia.github.io` + `datamesh`)\n\n"
                "- Descubrir nodos federados vía `datamesh_discover_catalogs` / `datosbolivia.github.io/llms.txt`.\n"
                "- Verificar esquema real antes de analizar (`datamesh_get_dataproduct` / `LIMIT 1`).\n"
                "- Respetar políticas de gobernanza (`x-policy`: `allow_all` vs `zero_microdata`)."
            ),
        ),
        _make_cell(
            "code",
            (
                "# Plantilla de descubrimiento y verificación de esquema con DataMesh SDK\n"
                "try:\n"
                "    import datamesh as dm\n"
                "    catalogo = dm.discover('https://datosbolivia.github.io/llms.txt')\n"
                "    print(f\"Nodos descubiertos en Datos Bolivia: {len(catalogo.get('entries', []))}\")\n"
                "except ImportError:\n"
                "    print('datamesh-sdk no instalado en este .venv; usa herramientas MCP datamesh_* o uv add.')\n"
                "except Exception as exc:\n"
                "    print(f'Consulta diferida: {exc}')"
            ),
        ),
        _make_cell(
            "markdown",
            (
                "## 3. Diagnóstico de Calidad de Datos y Armonización Territorial\n\n"
                "- Reportar dimensionalidad (`shape`), completitud (`NULL` / `NaN`), duplicados y valores atípicos.\n"
                "- Normalizar nombres de departamentos/municipios (`BO-L`, `BO-C`, `BO-S`, códigos INE) antes de unir tablas."
            ),
        ),
        _make_cell(
            "markdown",
            (
                "## 4. Análisis Principal: Hechos Observados vs. Interpretación\n\n"
                "- **Hechos observados:** Cifras exactas devueltas por el kernel o `datamesh_sql_query`, citando tríadas canónicas.\n"
                "- **Interpretación e hipótesis:** Explicaciones contextuales claramente separadas de los datos crudos."
            ),
        ),
        _make_cell(
            "markdown",
            (
                "## 5. Síntesis, Amenazas a la Validez, Limitaciones y Empaquetado FAIR\n\n"
                "- Documentar amenazas a la validez interna/externa, sesgos de cobertura y limitaciones.\n"
                "- Verificar reproducibilidad de arriba a abajo (`verify_reproducibility`), auditar con "
                "`audit_fair_notebook` y exportar el paquete ODKF v0.2 + RO-Crate + `CITATION.cff` mediante `export_fair_bundle`."
            ),
        ),
    ]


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


def audit_fair_notebook_dict(nb_dict: dict[str, Any], notebook_path: str = "") -> FairAuditReport:
    metadata = nb_dict.get("metadata") or {}
    raw_fair = metadata.get("fair") if isinstance(metadata.get("fair"), dict) else {}
    md_texts, code_texts, code_cells = _extract_notebook_texts(nb_dict)
    all_md = "\n".join(md_texts)
    all_code = "\n".join(code_texts)
    all_text = all_md + "\n" + all_code

    checks: list[FairCheckResult] = []
    recommendations: list[str] = []

    def add_check(code: str, pillar: str, label: str, passed: bool, max_pts: int, detail: str, rec: str) -> None:
        pts = max_pts if passed else 0
        checks.append(FairCheckResult(code=code, pillar=pillar, label=label, passed=passed, points=pts, max_points=max_pts, detail=detail))
        if not passed:
            recommendations.append(f"[{code}] {rec}")

    has_f1 = all(bool(str(raw_fair.get(k, "")).strip()) for k in ("id", "title", "description"))
    add_check("F1", "F", "Metadata identity (id, title, description)", has_f1, 8,
              "metadata.fair contains id, title, description" if has_f1 else "Missing id, title, or description in metadata.fair",
              "Set metadata.fair id, title, and description via set_fair_metadata.")

    kws = _coerce_str_list(raw_fair.get("keywords"))
    has_rq_or_meth = bool(str(raw_fair.get("research_question", "")).strip() or str(raw_fair.get("methodology", "")).strip())
    has_f2 = len(kws) >= 2 and has_rq_or_meth
    add_check("F2", "F", "Discovery keywords (>=2) & research framing", has_f2, 6,
              f"{len(kws)} keywords, research framing={'yes' if has_rq_or_meth else 'no'}",
              "Add at least 2 keywords and research_question/methodology in metadata.fair.")

    has_spatial_temporal = bool(raw_fair.get("spatial")) or bool(raw_fair.get("temporal"))
    has_skos = len(_coerce_str_list(raw_fair.get("skos"))) > 0
    has_f3 = has_spatial_temporal or has_skos
    add_check("F3", "F", "Spatial/temporal coverage or SKOS anchors", has_f3, 6,
              "Spatial/temporal or SKOS metadata present" if has_f3 else "No spatial, temporal, or SKOS metadata declared",
              "Declare spatial (e.g. country='BO'), temporal, or skos semantic URIs.")

    has_h1 = bool(re.search(r"^#\s+\S+", all_md, flags=re.MULTILINE))
    h2_count = len(re.findall(r"^##\s+\S+", all_md, flags=re.MULTILINE))
    has_f4 = has_h1 and h2_count >= 2
    add_check("F4", "F", "Structured Markdown headings (H1 + >=2 H2 sections)", has_f4, 5,
              f"H1={'yes' if has_h1 else 'no'}, H2 sections={h2_count}",
              "Add a top-level '# Title' and at least two '##' Markdown sections.")

    has_a1 = len(_HARDCODED_PATH_RE.findall(all_code)) == 0
    add_check("A1", "A", "Zero hardcoded user/home filesystem paths in code", has_a1, 10,
              "No hardcoded user paths found" if has_a1 else "Detected hardcoded /home/, /Users/, or C:\\Users\\ path",
              "Replace absolute user paths in code cells with relative '../data/' paths, HTTPS URLs, or DataMesh triads.")

    has_portable_ref = bool(
        _TRIAD_RE.search(all_code) or "https://" in all_code or "http://" in all_code
        or "../data/" in all_code or "./" in all_code or raw_fair.get("sources")
    )
    add_check("A2", "A", "Portable data access references (triads, HTTPS, relative)", has_portable_ref, 8,
              "Portable data access references detected" if has_portable_ref else "No DataMesh triad, HTTPS URL, or relative data path detected",
              "Reference inputs using DataMesh triads ('catalogo:dataset:recurso'), HTTPS URLs, or relative '../data/' paths.")

    open_fmt_tokens = ("parquet", "csv", "tsv", "json", "geojson", "duckdb", "sqlite", "datapackage", "datamesh")
    has_a3 = any(tok in all_text.lower() for tok in open_fmt_tokens)
    add_check("A3", "A", "Open, non-proprietary data formats referenced", has_a3, 7,
              "Open format tokens found" if has_a3 else "No open formats (Parquet, CSV, JSON, DuckDB, DataPackage) referenced",
              "Use and document open formats such as Parquet, CSV, JSON, GeoJSON, or DuckDB/DataMesh.")

    sources = raw_fair.get("sources") if isinstance(raw_fair.get("sources"), list) else []
    has_source_ref = any(isinstance(s, dict) and (s.get("url") or s.get("triad") or s.get("title")) for s in sources)
    add_check("I1", "I", "Structured provenance sources declared", has_source_ref, 9,
              f"{len(sources)} source(s) declared" if has_source_ref else "metadata.fair.sources is empty",
              "Register dataset triads, URLs, or DOIs in metadata.fair.sources.")

    onto_tokens = ("wd:q", "wikidata.org", "schema.org", "purl.obolibrary.org", "bo-", "skos", "okf")
    has_i2 = has_skos or any(tok in all_text.lower() for tok in onto_tokens) or str(raw_fair.get("conforms_to", "")).startswith("http")
    add_check("I2", "I", "Semantic/ontological interoperability (SKOS/Wikidata/ISO-BO/OKF)", has_i2, 8,
              "Semantic anchors or OKF conformance detected" if has_i2 else "No ontological anchors (SKOS, Wikidata, ISO 3166-2:BO, OBO) found",
              "Add SKOS/Wikidata/OBO URIs or ISO 3166-2:BO codes in metadata.fair.skos or notebook cells.")

    schema_tokens = (".info(", ".dtypes", ".columns", "limit 1", "limit 5", "describe ", "datamesh_get_dataproduct", "dm.get(", "dm.inspect")
    nbformat_ok = int(nb_dict.get("nbformat", 4) or 0) >= 4
    has_schema_check = any(tok in all_code.lower() for tok in schema_tokens)
    has_i3 = nbformat_ok and has_schema_check
    add_check("I3", "I", "Schema-first inspection and valid nbformat>=4", has_i3, 8,
              f"nbformat={nb_dict.get('nbformat', 4)}, schema_check={'yes' if has_schema_check else 'no'}",
              "Include explicit schema inspection (.info(), .dtypes, .columns, LIMIT 1, or dm.get()) in code cells.")

    lic = str(raw_fair.get("license", "")).strip()
    authors = _coerce_str_list(raw_fair.get("authors"))
    has_r1 = bool(lic) and len(authors) > 0
    add_check("R1", "R", "Explicit open license and authorship metadata", has_r1, 7,
              f"license='{lic}', authors={len(authors)}" if has_r1 else "Missing license or authors in metadata.fair",
              "Set explicit license (e.g. CC-BY-4.0) and authors in metadata.fair.")

    exec_counts: list[int] = []
    error_cells = 0
    for cell in code_cells:
        ec = cell.get("execution_count")
        if isinstance(ec, int):
            exec_counts.append(ec)
        for out in cell.get("outputs", []):
            if isinstance(out, dict) and out.get("output_type") == "error":
                error_cells += 1
    monotonic_exec = len(exec_counts) > 0 and exec_counts == sorted(exec_counts) and len(set(exec_counts)) == len(exec_counts)
    has_r2 = len(code_cells) > 0 and error_cells == 0 and monotonic_exec
    add_check("R2", "R", "Clean monotonic execution with zero errors", has_r2, 7,
              f"code_cells={len(code_cells)}, executed={len(exec_counts)}, errors={error_cells}, monotonic={monotonic_exec}",
              "Re-run notebook cleanly top-to-bottom (verify_reproducibility) with zero error cells.")

    has_repro_practice = (
        ("seed" in all_code.lower() or "ipympl" in all_code.lower() or "sys.version" in all_code.lower())
        and not bool(_PRINT_DF_RE.search(all_code))
    )
    add_check("R3", "R", "Reproducibility practices (seed/versions/ipympl, no print(df))", has_repro_practice, 6,
              "Reproducibility controls present and clean output hygiene" if has_repro_practice else "Missing seed/version/ipympl setup or unsafe print(df) call detected",
              "Log random SEED and Python/package versions (or %matplotlib ipympl) and avoid print(df).")

    limit_tokens = ("limitaci", "limitation", "validez", "validity", "interpretaci", "interpretation", "sesgo", "bias", "incertidumbre", "uncertainty")
    has_r4 = any(tok in all_md.lower() for tok in limit_tokens)
    add_check("R4", "R", "Interpretation, limitations, or validity threats documented", has_r4, 5,
              "Limitations/validity/interpretation narrative found" if has_r4 else "Missing Markdown discussion of limitations, validity threats, or interpretation",
              "Add a Markdown section documenting interpretation, data limitations, or threats to validity.")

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
        is_fair=total >= 75 and error_cells == 0,
    )


def format_fair_audit_markdown(report: FairAuditReport) -> str:
    status = "PASS (FAIR)" if report.is_fair else "NEEDS WORK"
    lines = [
        f"### FAIR Audit: {report.score}/{report.max_score} — {status}",
        (
            f"- **Findable:** {report.pillar_scores['F']}/25 | "
            f"**Accessible:** {report.pillar_scores['A']}/25 | "
            f"**Interoperable:** {report.pillar_scores['I']}/25 | "
            f"**Reusable:** {report.pillar_scores['R']}/25"
        ),
        "",
        "| Check | Pillar | Score | Status | Detail |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for c in report.checks:
        icon = "PASS" if c.passed else "FAIL"
        lines.append(f"| {c.code} | {c.pillar} | {c.points}/{c.max_points} | {icon} | {c.detail} |")
    if report.recommendations:
        lines.append("")
        lines.append("#### Next Fixes")
        for rec in report.recommendations:
            lines.append(f"- {rec}")
    return "\n".join(lines)


def _validate_within_root(path: Path, workspace_root: Path | None) -> Path:
    resolved = path.resolve()
    if workspace_root is not None:
        root_resolved = workspace_root.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise ValueError(f"Path '{resolved}' escapes workspace root '{root_resolved}'.") from exc
    return resolved


def export_fair_bundle_files(
    nb_dict: dict[str, Any],
    nb_filename: str,
    output_dir: Path,
    data_files: list[Path] | None = None,
    environment_info: dict[str, Any] | None = None,
    workspace_root: Path | None = None,
) -> FairExportResult:
    out_root = _validate_within_root(output_dir, workspace_root)
    nb_copy = json.loads(json.dumps(nb_dict))
    meta = normalize_fair_metadata(nb_copy.get("metadata", {}).get("fair"), existing={"title": Path(nb_filename).stem})
    nb_copy.setdefault("metadata", {})["fair"] = meta
    audit = audit_fair_notebook_dict(nb_copy, notebook_path=nb_filename)

    nb_dir = out_root / "notebooks"
    data_dir = out_root / "data"
    nb_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    safe_nb_name = Path(nb_filename).name
    if not safe_nb_name.endswith(".ipynb"):
        safe_nb_name += ".ipynb"
    nb_dest = nb_dir / safe_nb_name
    nb_dest.write_text(json.dumps(nb_copy, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    nb_hash = sha256_file(nb_dest)
    written.append(nb_dest)

    resources: list[dict[str, Any]] = [
        {
            "name": slugify(Path(safe_nb_name).stem) + "_notebook",
            "path": f"notebooks/{safe_nb_name}",
            "format": "ipynb",
            "mediatype": "application/x-ipynb+json",
            "bytes": nb_dest.stat().st_size,
            "hash": nb_hash,
            "description": "Reproducible Jupyter Notebook artifact",
            "x-policy": "allow_all",
        }
    ]

    for src_file in data_files or []:
        src_resolved = _validate_within_root(src_file, workspace_root)
        if not src_resolved.exists() or not src_resolved.is_file():
            raise FileNotFoundError(f"Data file not found: {src_file}")
        dest_file = data_dir / src_resolved.name
        if src_resolved != dest_file:
            shutil.copy2(src_resolved, dest_file)
        fmt, mtype = _MEDIA_TYPES.get(dest_file.suffix.lower(), (dest_file.suffix.lstrip(".") or "bin", "application/octet-stream"))
        res_entry: dict[str, Any] = {
            "name": slugify(dest_file.stem),
            "path": f"data/{dest_file.name}",
            "format": fmt,
            "mediatype": mtype,
            "bytes": dest_file.stat().st_size,
            "hash": sha256_file(dest_file),
            "x-policy": "allow_all",
        }
        inferred = infer_table_schema(dest_file)
        if inferred:
            res_entry["schema"] = inferred
        resources.append(res_entry)
        written.append(dest_file)

    if environment_info is not None:
        env_dest = out_root / "environment.json"
        env_dest.write_text(json.dumps(environment_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(env_dest)
        resources.append({
            "name": "runtime_environment",
            "path": "environment.json",
            "format": "json",
            "mediatype": "application/json",
            "bytes": env_dest.stat().st_size,
            "hash": sha256_file(env_dest),
            "description": "Captured Python and library versions",
            "x-policy": "allow_all",
        })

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
        "sources": [
            {"title": s.get("title", ""), "path": s.get("url") or s.get("triad") or ""}
            for s in meta["sources"]
            if s.get("title") or s.get("url") or s.get("triad")
        ],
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

    lineage_sources = [
        {"url": s["url"], "title": s["title"]} if s.get("url") else {"triad": s.get("triad", ""), "title": s["title"]}
        for s in meta["sources"]
    ]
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
        "sources": [
            {
                "id": s["id"],
                "title": s["title"],
                **({"url": s["url"]} if s.get("url") else {}),
                **({"triad": s["triad"]} if s.get("triad") else {}),
                "last_modified": s.get("accessed_at") or meta["updated_at"],
            }
            for s in meta["sources"]
        ],
        "generated": {"by": "process:bolivia-research-agent/data-shield-mcp", "at": meta["updated_at"]},
        "lineage": {
            "source": lineage_sources,
            "transformations": [{"tool": f"notebooks/{safe_nb_name}", "type": "jupyter-notebook", "hash": nb_hash}],
            "version": "1.0.0",
            "updated_at": meta["updated_at"],
        },
        "fair_score": audit.score,
    }
    index_body_lines = [
        f"# {meta['title']}",
        "",
        meta["description"] or "Investigación científica reproducible empaquetada bajo estándares FAIR y OKF/ODKF v0.2.",
        "",
        "## Pregunta de Investigación y Metodología",
        f"- **Pregunta de investigación:** {meta['research_question'] or 'No especificada.'}",
        f"- **Metodología:** {meta['methodology'] or 'No especificada.'}",
        f"- **Puntaje FAIR:** `{audit.score}/100` (`{'FAIR' if audit.is_fair else 'En progreso'}`)",
        "",
        "## Artefactos y Contratos",
        f"- Notebook principal: [`notebooks/{safe_nb_name}`](./notebooks/{safe_nb_name}) (`{nb_hash}`)",
        "- Contrato Frictionless: [`datapackage.yaml`](./datapackage.yaml) | [`datapackage.json`](./datapackage.json)",
        "- Empaquetado RO-Crate 1.1: [`ro-crate-metadata.json`](./ro-crate-metadata.json)",
        "- Citación estándar: [`CITATION.cff`](./CITATION.cff)",
        "- Bitácora OKF: [`log.md`](./log.md)",
        "",
        "## Validación y Reproducción",
        "```bash",
        "datamesh validate .",
        "```",
    ]
    index_path = out_root / "index.md"
    index_path.write_text(f"---\n{yaml_dump_simple(index_frontmatter)}\n---\n\n" + "\n".join(index_body_lines) + "\n", encoding="utf-8")
    written.append(index_path)

    ro_graph: list[dict[str, Any]] = [
        {
            "@id": "ro-crate-metadata.json",
            "@type": "CreativeWork",
            "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"},
            "about": {"@id": "./"},
        },
        {
            "@id": "./",
            "@type": "Dataset",
            "name": meta["title"],
            "description": meta["description"] or meta["title"],
            "datePublished": meta["updated_at"],
            "license": {"@id": f"https://spdx.org/licenses/{meta['license']}"},
            "keywords": meta["keywords"],
            "hasPart": [{"@id": r["path"]} for r in resources],
        },
    ]
    for r in resources:
        ro_graph.append({
            "@id": r["path"],
            "@type": "File",
            "name": Path(r["path"]).name,
            "encodingFormat": r["mediatype"],
            "contentSize": r["bytes"],
            "sha256": r["hash"].removeprefix("sha256:"),
        })
    ro_crate_path = out_root / "ro-crate-metadata.json"
    ro_crate_path.write_text(json.dumps({"@context": RO_CRATE_CONTEXT, "@graph": ro_graph}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(ro_crate_path)

    cff_authors = []
    for author in meta["authors"]:
        parts = author.split()
        if len(parts) >= 2:
            cff_authors.append({"given-names": " ".join(parts[:-1]), "family-names": parts[-1]})
        else:
            cff_authors.append({"name": author})
    citation_data = {
        "cff-version": "1.2.0",
        "title": meta["title"],
        "message": "If you use this research notebook bundle, please cite it using these metadata.",
        "type": "dataset",
        "authors": cff_authors,
        "date-released": meta["updated_at"][:10],
        "license": meta["license"],
        "keywords": meta["keywords"] or ["fair", "bolivia", "datamesh"],
    }
    citation_path = out_root / "CITATION.cff"
    citation_path.write_text(yaml_dump_simple(citation_data) + "\n", encoding="utf-8")
    written.append(citation_path)

    today = meta["updated_at"][:10]
    new_entry = (
        f"## {today}: Exported FAIR bundle `{meta['id']}` (score {audit.score}/100)\n\n"
        f"- Notebook: `notebooks/{safe_nb_name}` (`{nb_hash}`)\n"
        f"- Resources packaged: {len(resources)}\n"
    )
    log_path = out_root / "log.md"
    if log_path.exists():
        prev = log_path.read_text(encoding="utf-8").strip()
        log_path.write_text(new_entry + "\n" + prev + "\n", encoding="utf-8")
    else:
        log_path.write_text("# Research Bundle Changelog\n\n" + new_entry, encoding="utf-8")
    written.append(log_path)

    return FairExportResult(
        output_dir=str(out_root),
        files_written=tuple(str(p.relative_to(out_root)) for p in written),
        fair_score=audit.score,
        notebook_sha256=nb_hash,
        datapackage_path=str(dp_json_path),
        index_path=str(index_path),
        ro_crate_path=str(ro_crate_path),
        citation_path=str(citation_path),
    )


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

    required = ("index.md", "datapackage.json", "datapackage.yaml", "ro-crate-metadata.json", "CITATION.cff", "log.md")
    for fname in required:
        fpath = bdir / fname
        if fpath.exists() and fpath.is_file():
            checks.append(f"file:{fname}:OK")
        else:
            errors.append(f"Missing required bundle file: {fname}")

    index_path = bdir / "index.md"
    if index_path.exists():
        fm = _extract_frontmatter_text(index_path.read_text(encoding="utf-8"))
        if fm is None:
            errors.append("index.md missing YAML frontmatter delimited by '---'.")
        else:
            for key in ("type:", "conformsTo:", "contracts:", "lineage:"):
                if key not in fm:
                    errors.append(f"index.md frontmatter missing '{key[:-1]}'.")
            ts_matches = re.findall(r"(?:at|updated_at|last_modified):\s*[\"']?([^\s\"'\n]+)[\"']?", fm)
            for ts in ts_matches:
                if not _ISO_UTC_RE.match(ts):
                    errors.append(f"Non-UTC or invalid ISO 8601 timestamp in index.md: '{ts}'")
            checks.append("index.md:frontmatter:checked")

    dp_path = bdir / "datapackage.json"
    if dp_path.exists():
        try:
            dp = json.loads(dp_path.read_text(encoding="utf-8"))
            res_list = dp.get("resources", [])
            if not isinstance(res_list, list) or not res_list:
                errors.append("datapackage.json declares no resources.")
            else:
                for res in res_list:
                    rel = res.get("path", "")
                    declared_hash = res.get("hash", "")
                    res_path = (bdir / rel).resolve()
                    try:
                        res_path.relative_to(bdir)
                    except ValueError:
                        errors.append(f"Resource path escapes bundle root: {rel}")
                        continue
                    if not res_path.exists():
                        errors.append(f"Declared resource missing on disk: {rel}")
                        continue
                    if declared_hash:
                        actual_hash = sha256_file(res_path)
                        if actual_hash != declared_hash:
                            errors.append(f"SHA-256 mismatch for {rel}: expected {declared_hash}, got {actual_hash}")
                        else:
                            verified_resources.append(f"{rel} ({actual_hash})")
                    else:
                        warnings.append(f"Resource {rel} has no SHA-256 hash.")
                checks.append("datapackage.json:hashes:checked")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in datapackage.json: {exc}")

    ro_path = bdir / "ro-crate-metadata.json"
    if ro_path.exists():
        try:
            ro = json.loads(ro_path.read_text(encoding="utf-8"))
            graph = ro.get("@graph", [])
            ids = {item.get("@id") for item in graph if isinstance(item, dict)}
            if "@context" not in ro or "./" not in ids or "ro-crate-metadata.json" not in ids:
                errors.append("ro-crate-metadata.json missing required @context, './', or descriptor entry.")
            else:
                checks.append("ro-crate-metadata.json:OK")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in ro-crate-metadata.json: {exc}")

    cit_path = bdir / "CITATION.cff"
    if cit_path.exists():
        cit_text = cit_path.read_text(encoding="utf-8")
        for key in ("cff-version:", "title:", "message:", "authors:"):
            if key not in cit_text:
                errors.append(f"CITATION.cff missing '{key[:-1]}'.")
        checks.append("CITATION.cff:checked")

    log_path = bdir / "log.md"
    if log_path.exists():
        log_text = log_path.read_text(encoding="utf-8")
        if not re.search(r"^##\s+\d{4}-\d{2}-\d{2}", log_text, flags=re.MULTILINE):
            warnings.append("log.md has no '## YYYY-MM-DD' entry heading.")
        else:
            checks.append("log.md:OK")

    return BundleVerificationReport(
        bundle_dir=str(bdir),
        valid=len(errors) == 0,
        checks=tuple(checks),
        errors=tuple(errors),
        warnings=tuple(warnings),
        verified_resources=tuple(verified_resources),
    )


def cmd_init(args: argparse.Namespace) -> int:
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    meta = normalize_fair_metadata({
        "id": args.id,
        "title": args.title or out_path.stem.replace("_", " ").replace("-", " ").title(),
        "license": args.license,
        "research_question": args.question,
        "authors": args.authors or None,
        "spatial": {"country": "BO"} if args.template == "fair_bolivia" else {},
    })
    cells = build_research_notebook_cells(args.template, meta)
    nb_dict = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3 (.venv)", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "fair": meta,
        },
        "cells": cells,
    }
    out_path.write_text(json.dumps(nb_dict, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "created", "path": str(out_path), "template": args.template, "cells": len(cells)}, indent=2, ensure_ascii=False))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    nb_path = Path(args.notebook).resolve()
    nb_dict = json.loads(nb_path.read_text(encoding="utf-8"))
    report = audit_fair_notebook_dict(nb_dict, notebook_path=str(nb_path))
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(format_fair_audit_markdown(report))
    if report.score < args.min_score:
        return 2
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    nb_path = Path(args.notebook).resolve()
    nb_dict = json.loads(nb_path.read_text(encoding="utf-8"))
    data_paths = [Path(p).resolve() for p in (args.data or [])]
    res = export_fair_bundle_files(
        nb_dict=nb_dict,
        nb_filename=nb_path.name,
        output_dir=Path(args.out).resolve(),
        data_files=data_paths,
        environment_info={"python": sys.version.split()[0], "exported_by": "fair_notebook_tools.py"},
    )
    if args.json:
        print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(f"Exported FAIR bundle to {res.output_dir} (score={res.fair_score}/100, sha256={res.notebook_sha256})")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    report = verify_fair_bundle_dir(Path(args.bundle_dir))
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        status = "VALID" if report.valid else "INVALID"
        print(f"Bundle {report.bundle_dir}: {status} ({len(report.verified_resources)} verified resource(s))")
        for err in report.errors:
            print(f"  ERROR: {err}")
    return 0 if report.valid else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FAIR Research Notebook scaffolding, auditing, export, and verification CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a structured FAIR notebook")
    p_init.add_argument("output", help="Path to output .ipynb file")
    p_init.add_argument("--template", choices=["fair_bolivia", "imrad", "blank"], default="fair_bolivia")
    p_init.add_argument("--title", default=None)
    p_init.add_argument("--id", default=None)
    p_init.add_argument("--license", default="CC-BY-4.0")
    p_init.add_argument("--question", default=None)
    p_init.add_argument("--author", action="append", dest="authors", default=[])

    p_audit = sub.add_parser("audit", help="Audit a notebook against 14 FAIR checks (0-100)")
    p_audit.add_argument("notebook")
    p_audit.add_argument("--min-score", type=int, default=0)
    p_audit.add_argument("--json", action="store_true")

    p_export = sub.add_parser("export", help="Export notebook as OKF v0.2 + DataPackage + RO-Crate + CITATION.cff bundle")
    p_export.add_argument("notebook")
    p_export.add_argument("--out", required=True, help="Output bundle directory")
    p_export.add_argument("--data", action="append", default=[], help="Local data file to bundle with SHA-256")
    p_export.add_argument("--json", action="store_true")

    p_verify = sub.add_parser("verify-bundle", help="Verify FAIR bundle metadata and SHA-256 integrity")
    p_verify.add_argument("bundle_dir")
    p_verify.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "audit":
        return cmd_audit(args)
    if args.command == "export":
        return cmd_export(args)
    if args.command == "verify-bundle":
        return cmd_verify(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
