#!/usr/bin/env python3
"""Zero-dependency CLI to discover and inspect datosbolivia.github.io and DataMesh nodes.

Uses pure Python 3.10+ stdlib (urllib, json, re, ipaddress, unicodedata).
Includes SSRF protection on remote URLs and supports accent-insensitive search,
OKF/ODKF v0.2 index.md parsing, and Frictionless datapackage schema extraction.
"""

from __future__ import annotations

import argparse
import importlib.util
import ipaddress
import json
import re
import shutil
import socket
import sys
import unicodedata
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = "https://datosbolivia.github.io"
DEFAULT_LLMS_URL = f"{DEFAULT_BASE_URL}/llms.txt"
DEFAULT_TIMEOUT = 15
USER_AGENT = "bolivia-research-agent/1.2 (datosbolivia-cli)"

_ENTRY_RE = re.compile(
    r"^- \[(?P<title>[^\]]+)\]\((?P<href>[^)]+)\):\s*(?P<rest>.+)$"
)
_DOMAIN_RES_RE = re.compile(
    r"\(Dominio:\s*(?P<domain>[^.]+)\.\s*Recursos:\s*(?P<resources>[^)]+)\)\s*$"
)


def strip_accents(text: str) -> str:
    """Normalize text for accent-insensitive search."""
    norm = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()


def validate_public_http_url(url: str) -> str:
    """Validate URL scheme and reject loopback/private/link-local hosts (SSRF guard)."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme '{parsed.scheme}'; only http/https allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "localhost.localdomain"):
        raise ValueError(f"Forbidden local hostname in URL: {host!r}")
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved:
            raise ValueError(f"Forbidden private/internal IP in URL: {host}")
    except ValueError as exc:
        if "Forbidden" in str(exc):
            raise
        # Hostname rather than raw IP; resolve only if needed and verify returned IPs
        try:
            infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
            for info in infos:
                addr = info[4][0]
                ip_obj = ipaddress.ip_address(addr)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                    raise ValueError(f"Hostname {host!r} resolves to forbidden internal IP {addr}")
        except OSError:
            # Offline/test environments may not resolve DNS; URL scheme & host checks already ran
            pass
    return url.strip()


def fetch_text(url: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Fetch UTF-8 text from a validated public HTTP(S) URL."""
    safe_url = validate_public_http_url(url)
    req = Request(safe_url, headers={"User-Agent": USER_AGENT, "Accept": "text/plain,text/markdown,application/json,*/*"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def extract_slug(href: str, title: str = "") -> str:
    """Derive a stable node slug from an index.md URL or relative path."""
    parsed = urlparse(href)
    path = parsed.path or href
    m = re.search(r"/nodes/([^/]+)/index\.md$", path)
    if m:
        return m.group(1)
    parts = [p for p in path.split("/") if p]
    if "index.md" in parts:
        idx = parts.index("index.md")
        if idx >= 1:
            candidate = parts[idx - 1]
            if candidate in ("knowledge", "main", "master") and idx >= 2:
                candidate = parts[idx - 2]
            if candidate == "refs" and len(parts) >= 2:
                candidate = parts[1]
            # Handle GitHub raw URLs like /owner/repo/refs/heads/main/knowledge/index.md
            if "github" in parsed.netloc and len(parts) >= 2:
                return parts[1]
            return candidate
    return strip_accents(re.sub(r"[^a-zA-Z0-9]+", "-", title)).strip("-") or "node"


def parse_llms_txt(content: str, base_url: str = DEFAULT_BASE_URL) -> dict[str, Any]:
    """Parse a DataMesh llms.txt catalog into structured entries and doc links."""
    title = "Datos Bolivia"
    summary = ""
    docs: list[dict[str, str]] = []
    entries: list[dict[str, Any]] = []
    section = ""

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# ") and title == "Datos Bolivia":
            title = line[2:].strip()
            continue
        if line.startswith("> ") and not summary:
            summary = line[2:].strip()
            continue
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue

        m = _ENTRY_RE.match(line)
        if not m:
            continue
        item_title = m.group("title").strip()
        href = m.group("href").strip()
        rest = m.group("rest").strip()
        resolved_url = href if href.startswith(("http://", "https://")) else urljoin(base_url.rstrip("/") + "/", href)

        if "dataset" in section or "catálogo" in section or "catalogo" in section or "nodos" in section:
            domain = "General"
            resources: list[str] = []
            desc = rest
            dm = _DOMAIN_RES_RE.search(rest)
            if dm:
                domain = dm.group("domain").strip()
                resources = [r.strip() for r in dm.group("resources").split(",") if r.strip()]
                desc = rest[: dm.start()].strip()
            slug = extract_slug(href, item_title)
            entries.append(
                {
                    "slug": slug,
                    "title": item_title,
                    "uri": href,
                    "resolved_url": resolved_url,
                    "description": desc,
                    "domain": domain,
                    "resources": resources,
                    "triads": [f"bolivia:{slug}:{r}" for r in resources],
                }
            )
        else:
            docs.append({"title": item_title, "uri": href, "resolved_url": resolved_url, "description": rest})

    return {
        "title": title,
        "summary": summary,
        "catalog_url": urljoin(base_url.rstrip("/") + "/", "/llms.txt"),
        "docs": docs,
        "entries": entries,
        "count": len(entries),
    }


def _strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def parse_simple_yaml(text: str) -> Any:
    """Indentation-aware YAML parser (stdlib only) for OKF frontmatter & datapackage.yaml."""
    raw_lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not raw_lines:
        return {}

    tokens: list[tuple[int, str]] = []
    for ln in raw_lines:
        indent = len(ln) - len(ln.lstrip(" "))
        tokens.append((indent, ln.strip()))

    def parse_scalar(s: str) -> Any:
        s = s.strip()
        if s in ("true", "True"):
            return True
        if s in ("false", "False"):
            return False
        if s in ("null", "None", "~", ""):
            return None
        if s.startswith("[") and s.endswith("]"):
            inner = s[1:-1].strip()
            if not inner:
                return []
            return [parse_scalar(part.strip()) for part in inner.split(",")]
        if re.fullmatch(r"[-+]?\d+", s):
            return int(s)
        if re.fullmatch(r"[-+]?\d+\.\d+", s):
            return float(s)
        return _strip_quotes(s)

    def _consume_plain_continuations(start_idx: int, base_indent: int, initial_val: str) -> tuple[str, int]:
        parts = [initial_val]
        j = start_idx
        while j < len(tokens):
            nxt_ind, nxt_txt = tokens[j]
            if nxt_ind <= base_indent or nxt_txt.startswith("- "):
                break
            if re.match(r"^[A-Za-z0-9_.-]+\s*:", nxt_txt):
                break
            parts.append(nxt_txt)
            j += 1
        return " ".join(parts), j

    def _is_child_block(next_idx: int, parent_indent: int) -> bool:
        if next_idx >= len(tokens):
            return False
        nxt_ind, nxt_txt = tokens[next_idx]
        if txt_is_seq := nxt_txt.startswith("- "):
            return nxt_ind >= parent_indent and txt_is_seq
        return nxt_ind > parent_indent

    def parse_block(idx: int, min_indent: int) -> tuple[Any, int]:
        if idx >= len(tokens):
            return {}, idx
        _, first_txt = tokens[idx]
        if first_txt.startswith("- "):
            items: list[Any] = []
            while idx < len(tokens):
                ind, txt = tokens[idx]
                if ind < min_indent or not txt.startswith("- "):
                    break
                if ind > min_indent:
                    break
                item_body = txt[2:].strip()
                idx += 1
                if re.match(r"^[A-Za-z0-9_@$.-]+\s*:(?:\s|$)", item_body):
                    k, _, v = item_body.partition(":")
                    k = _strip_quotes(k.strip())
                    v = v.strip()
                    obj: dict[str, Any] = {}
                    if v:
                        full_v, idx = _consume_plain_continuations(idx, ind + 2, v)
                        obj[k] = parse_scalar(full_v)
                    else:
                        if _is_child_block(idx, ind + 2):
                            sub_val, idx = parse_block(idx, tokens[idx][0])
                            obj[k] = sub_val
                        else:
                            obj[k] = None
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
                idx += 1
                continue
            k, _, v = txt.partition(":")
            key = _strip_quotes(k.strip())
            val_str = v.strip()
            idx += 1
            if val_str:
                full_v, idx = _consume_plain_continuations(idx, ind, val_str)
                mapping[key] = parse_scalar(full_v)
            else:
                if _is_child_block(idx, ind):
                    sub_val, idx = parse_block(idx, tokens[idx][0])
                    mapping[key] = sub_val
                else:
                    mapping[key] = None
        return mapping, idx

    parsed, _ = parse_block(0, tokens[0][0])
    return parsed


def parse_okf_markdown(md_text: str) -> dict[str, Any]:
    """Split an OKF/ODKF Markdown file into parsed YAML frontmatter and body."""
    lines = md_text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                fm_text = "\n".join(lines[1:i])
                body = "\n".join(lines[i + 1 :]).strip()
                return {"frontmatter": parse_simple_yaml(fm_text), "body": body}
    return {"frontmatter": {}, "body": md_text.strip()}


def extract_datapackage_summary(dp_obj: dict[str, Any], contract_url: str = "") -> dict[str, Any]:
    """Flatten top-level and nested zip resources from a datapackage dict."""
    flattened: list[dict[str, Any]] = []

    def resolve_href(raw_path: str) -> str:
        if not raw_path:
            return ""
        if raw_path.startswith(("http://", "https://")):
            return raw_path
        if contract_url.startswith(("http://", "https://")):
            return urljoin(contract_url, raw_path)
        return raw_path

    def walk_resources(res_list: list[Any], container_path: str = "") -> None:
        for res in res_list:
            if not isinstance(res, dict):
                continue
            nested = res.get("resources")
            path = str(res.get("path", "") or "")
            if isinstance(nested, list) and nested:
                walk_resources(nested, container_path=resolve_href(path))
                continue
            schema_fields = []
            schema = res.get("schema")
            if isinstance(schema, dict) and isinstance(schema.get("fields"), list):
                for f in schema["fields"]:
                    if isinstance(f, dict):
                        schema_fields.append(
                            {
                                "name": f.get("name"),
                                "type": f.get("type"),
                                "description": f.get("description", ""),
                                "concept": f.get("concept") or f.get("rdfType") or "",
                            }
                        )
            flattened.append(
                {
                    "name": res.get("name"),
                    "title": res.get("title", ""),
                    "format": res.get("format", ""),
                    "mediatype": res.get("mediatype", ""),
                    "path": path,
                    "resolved_path": container_path or resolve_href(path),
                    "container_path": container_path,
                    "x_policy": res.get("x-policy", "allow_all"),
                    "fields": schema_fields,
                }
            )

    raw_resources = dp_obj.get("resources")
    if isinstance(raw_resources, list):
        walk_resources(raw_resources)

    return {
        "name": dp_obj.get("name", ""),
        "title": dp_obj.get("title", ""),
        "spatial": dp_obj.get("spatial", {}),
        "temporal": dp_obj.get("temporal", {}),
        "quality": dp_obj.get("quality", {}),
        "resources": flattened,
    }


def _resolve_contract_datapackage(node_url: str, frontmatter: dict[str, Any]) -> dict[str, Any] | None:
    candidates: list[str] = []
    contracts = frontmatter.get("contracts")
    if isinstance(contracts, list):
        for c in contracts:
            if isinstance(c, dict) and c.get("type") == "datapackage" and c.get("path"):
                candidates.append(urljoin(node_url, str(c["path"])))
    for fallback in ("datapackage.yaml", "datapackage.yml", "datapackage.json"):
        url = urljoin(node_url, fallback)
        if url not in candidates:
            candidates.append(url)

    for url in candidates:
        try:
            raw = fetch_text(url)
            if url.endswith(".json"):
                parsed = json.loads(raw)
            else:
                parsed = parse_simple_yaml(raw)
            if isinstance(parsed, dict) and parsed.get("resources"):
                summary = extract_datapackage_summary(parsed, contract_url=url)
                summary["contract_url"] = url
                return summary
        except (HTTPError, URLError, ValueError, json.JSONDecodeError):
            continue
    return None


def cmd_well_known(args: argparse.Namespace) -> int:
    base = args.base_url.rstrip("/")
    result: dict[str, Any] = {"base_url": base, "endpoints": {}}
    for ep in ("/.well-known/datamesh.json", "/.well-known/okf.json"):
        url = f"{base}{ep}"
        try:
            result["endpoints"][ep] = json.loads(fetch_text(url))
        except (HTTPError, URLError, ValueError, json.JSONDecodeError) as exc:
            result["endpoints"][ep] = {"error": str(exc)}

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        for ep, data in result["endpoints"].items():
            if "error" in data:
                print(f"{ep}: ERROR ({data['error']})")
            else:
                cat = data.get("catalog", {})
                print(f"{ep}: {cat.get('title')} [{data.get('protocol')}] -> {cat.get('catalog_url')}")
    return 0


def _load_catalog(url: str) -> dict[str, Any]:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else DEFAULT_BASE_URL
    text = fetch_text(url)
    return parse_llms_txt(text, base_url=base)


def cmd_catalog(args: argparse.Namespace) -> int:
    cat = _load_catalog(args.url)
    entries = cat["entries"]
    if args.domain:
        dom_q = strip_accents(args.domain)
        entries = [e for e in entries if dom_q in strip_accents(e.get("domain", ""))]
    output = {**cat, "entries": entries, "count": len(entries)}
    if args.json:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        print(f"{output['title']} ({output['count']} nodos)")
        for e in entries:
            print(f"- {e['slug']}: {e['title']} [{e['domain']}] -> recursos: {', '.join(e['resources'])}")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    cat = _load_catalog(args.url)
    kw = strip_accents(args.keyword)
    dom_q = strip_accents(args.domain) if args.domain else ""
    matches = []
    for e in cat["entries"]:
        if dom_q and dom_q not in strip_accents(e.get("domain", "")):
            continue
        haystack = " ".join(
            [e.get("slug", ""), e.get("title", ""), e.get("description", ""), e.get("domain", ""), " ".join(e.get("resources", []))]
        )
        if kw in strip_accents(haystack):
            matches.append(e)
    if args.json:
        print(json.dumps({"keyword": args.keyword, "count": len(matches), "matches": matches}, indent=2, ensure_ascii=False))
    else:
        print(f"Resultados para '{args.keyword}': {len(matches)}")
        for m in matches:
            print(f"- [{m['slug']}] {m['title']} ({m['domain']})")
            print(f"  URL: {m['resolved_url']}")
            print(f"  Tríadas: {', '.join(m['triads'])}")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    target = args.target.strip()
    if target.startswith(("http://", "https://")):
        node_url = target
    else:
        base = args.base_url.rstrip("/")
        slug = target.strip("/")
        node_url = f"{base}/raw/nodes/{slug}/index.md"
        # Check llms.txt if the default raw/nodes path doesn't resolve (for external GitHub nodes)
        try:
            md_text = fetch_text(node_url)
        except HTTPError:
            cat = _load_catalog(f"{base}/llms.txt")
            found = next((e for e in cat["entries"] if e["slug"] == slug), None)
            if not found:
                raise
            node_url = found["resolved_url"]
            md_text = fetch_text(node_url)
        else:
            parsed = parse_okf_markdown(md_text)
            result: dict[str, Any] = {"url": node_url, "frontmatter": parsed["frontmatter"], "body_preview": parsed["body"][:1500]}
            if args.with_schema:
                result["datapackage"] = _resolve_contract_datapackage(node_url, parsed["frontmatter"])
            _print_inspect(result, args.json)
            return 0

    md_text = fetch_text(node_url)
    parsed = parse_okf_markdown(md_text)
    result = {"url": node_url, "frontmatter": parsed["frontmatter"], "body_preview": parsed["body"][:1500]}
    if args.with_schema:
        result["datapackage"] = _resolve_contract_datapackage(node_url, parsed["frontmatter"])
    _print_inspect(result, args.json)
    return 0


def _print_inspect(result: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    fm = result.get("frontmatter", {})
    print(f"Nodo: {fm.get('title', result['url'])} ({fm.get('type', 'unknown')})")
    print(f"URL: {result['url']}")
    if fm.get("description"):
        print(f"Descripción: {fm['description']}")
    if result.get("datapackage"):
        dp = result["datapackage"]
        print(f"DataPackage: {dp.get('contract_url')}")
        for res in dp.get("resources", []):
            cols = [f"{f['name']}:{f['type']}" for f in res.get("fields", [])[:12]]
            print(f"  - Recurso '{res['name']}' ({res['format']}, policy={res['x_policy']}) -> {res['path']}")
            if cols:
                print(f"    Columnas: {', '.join(cols)}")


def cmd_triads(args: argparse.Namespace) -> int:
    cat = _load_catalog(args.url)
    entries = cat["entries"]
    if args.slug:
        target = strip_accents(args.slug)
        entries = [e for e in entries if target == strip_accents(e["slug"]) or target in strip_accents(e["title"])]
    out = [{"slug": e["slug"], "title": e["title"], "triads": e["triads"]} for e in entries]
    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        for item in out:
            for t in item["triads"]:
                print(f"{t}\t({item['title']})")
    return 0


def cmd_check_env(args: argparse.Namespace) -> int:
    datamesh_bin = shutil.which("datamesh")
    uv_bin = shutil.which("uv")
    mods = {m: importlib.util.find_spec(m) is not None for m in ("datamesh", "duckdb", "pandas", "nbformat", "mcp")}
    remote_ok = False
    remote_err = ""
    try:
        fetch_text(f"{DEFAULT_BASE_URL}/.well-known/datamesh.json", timeout=5)
        remote_ok = True
    except Exception as exc:
        remote_err = str(exc)

    status = {
        "python": sys.version.split()[0],
        "datamesh_cli": datamesh_bin,
        "uv": uv_bin,
        "modules": mods,
        "datosbolivia_reachable": remote_ok,
        "datosbolivia_error": remote_err,
        "install_commands": {
            "datamesh_cli_tool": "uv tool install 'git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python'",
            "datamesh_project_dep": "uv add 'git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python'",
        },
    }
    if args.json:
        print(json.dumps(status, indent=2, ensure_ascii=False))
    else:
        print(f"Python: {status['python']} | uv: {uv_bin or 'missing'} | datamesh CLI: {datamesh_bin or 'missing'}")
        print("Módulos:", ", ".join(f"{k}={'OK' if v else 'no'}" for k, v in mods.items()))
        print(f"datosbolivia.github.io: {'ONLINE' if remote_ok else 'OFFLINE (' + remote_err + ')'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Discover and inspect datosbolivia.github.io & DataMesh nodes.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_wk = sub.add_parser("well-known", help="Inspect /.well-known/datamesh.json and /.well-known/okf.json")
    p_wk.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p_wk.add_argument("--json", action="store_true")

    p_cat = sub.add_parser("catalog", help="List federated nodes from llms.txt")
    p_cat.add_argument("--url", default=DEFAULT_LLMS_URL)
    p_cat.add_argument("--domain", default=None)
    p_cat.add_argument("--json", action="store_true")

    p_search = sub.add_parser("search", help="Accent-insensitive search across federated Bolivia catalog")
    p_search.add_argument("keyword")
    p_search.add_argument("--url", default=DEFAULT_LLMS_URL)
    p_search.add_argument("--domain", default=None)
    p_search.add_argument("--json", action="store_true")

    p_insp = sub.add_parser("inspect", help="Inspect OKF/ODKF index.md and optional datapackage schema")
    p_insp.add_argument("target", help="Node slug (e.g. 'censo-2024') or full index.md URL")
    p_insp.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p_insp.add_argument("--with-schema", action="store_true")
    p_insp.add_argument("--json", action="store_true")

    p_tri = sub.add_parser("triads", help="List canonical DataMesh triads for a node or entire catalog")
    p_tri.add_argument("slug", nargs="?", default=None)
    p_tri.add_argument("--url", default=DEFAULT_LLMS_URL)
    p_tri.add_argument("--json", action="store_true")

    p_env = sub.add_parser("check-env", help="Check DataMesh CLI/SDK availability and portal connectivity")
    p_env.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "well-known":
            return cmd_well_known(args)
        if args.command == "catalog":
            return cmd_catalog(args)
        if args.command == "search":
            return cmd_search(args)
        if args.command == "inspect":
            return cmd_inspect(args)
        if args.command == "triads":
            return cmd_triads(args)
        if args.command == "check-env":
            return cmd_check_env(args)
    except (ValueError, HTTPError, URLError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
