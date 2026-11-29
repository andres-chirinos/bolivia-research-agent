#!/usr/bin/env python3
"""Pure-stdlib FAIR Deep Research dossier initializer, track merger, and verifier.

Inspired by multi-agent research decomposition workflows (google-gemini/demolab,
Apache-2.0) and tailored to Datos Bolivia DataMesh contracts, scientific
literature locators, BibTeX generation, x-policy protection, and Critic gates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_DOI_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
_TRIAD_RE = re.compile(r"^[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$")
_CITEKEY_IN_MD_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z][A-Za-z0-9_:-]*)")
_CROSSREF_PREFIXES = ("fig-", "tbl-", "eq-", "sec-", "lst-")

_RESTRICTED_POLICIES = {"zero_microdata", "deny"}
_SENSITIVE_PAYLOAD_KEYS = ("microdata", "microdata_rows", "raw_rows", "raw_records", "raw_payload", "records", "rows")
_INCOMPLETE_STATUSES = {"cancelled_straggler", "partial", "stalled", "failed", "timeout"}


def _slugify(text: str, *, sep: str = "-") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", sep, text.strip().lower()).strip(sep)
    return cleaned or "item"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def _is_valid_locator(src: dict[str, Any]) -> bool:
    url = str(src.get("url", "") or "").strip()
    doi = str(src.get("doi", "") or "").strip()
    triad = str(src.get("triad", "") or "").strip()
    return bool(
        (url and _URL_RE.match(url))
        or (doi and _DOI_RE.match(doi))
        or (triad and _TRIAD_RE.match(triad))
    )


def _canonical_locator(src: dict[str, Any]) -> str:
    doi = str(src.get("doi", "") or "").strip().lower()
    if doi:
        return f"doi:{doi}"
    url = str(src.get("url", "") or "").strip().rstrip("/")
    if url:
        return f"url:{url.lower()}"
    triad = str(src.get("triad", "") or "").strip().lower()
    if triad:
        return f"triad:{triad}"
    return f"title:{_slugify(str(src.get('title', 'source')))}"


def _bib_escape(text: str) -> str:
    return text.replace("{", "\\{").replace("}", "\\}").replace("\n", " ").strip()


def _normalize_policy(raw: Any) -> str:
    val = str(raw or "allow_all").strip().lower()
    if val in _RESTRICTED_POLICIES:
        return val
    return "allow_all"


def cmd_init_tracks(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir).resolve()
    tracks_dir = out_dir / "tracks"
    tracks_dir.mkdir(parents=True, exist_ok=True)

    raw_tracks = list(args.tracks or [])
    if not raw_tracks:
        raw_tracks = [
            f"datosbolivia:Empirical datasets & DataPackage schemas on datosbolivia.github.io for '{args.topic}'",
            f"literatura-ciencia:Scholarly literature (OpenAlex/PubMed/arXiv) & ontology terms (OLS) for '{args.topic}'",
            f"contexto-normativo:Official institutional bulletins, methodology notes & primary references for '{args.topic}'",
        ]

    created: list[dict[str, Any]] = []
    for item in raw_tracks:
        if ":" in item:
            slug_raw, _, angle = item.partition(":")
            slug = _slugify(slug_raw, sep="_")
            angle_str = angle.strip() or slug
        else:
            slug = _slugify(item, sep="_")
            angle_str = item.strip()
        track_file = tracks_dir / f"{slug}.json"
        track_doc = {
            "slug": slug,
            "angle": angle_str,
            "budget_max_calls": int(args.budget),
            "status": "pending",
            "time_frame": "",
            "empirical": False,
            "findings": [],
            "sources": [],
            "unresolved": [],
        }
        track_file.write_text(json.dumps(track_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        created.append({"slug": slug, "angle": angle_str, "path": str(track_file)})

    plan_doc = {
        "topic": args.topic,
        "budget_per_track": int(args.budget),
        "tracks": created,
    }
    plan_path = out_dir / "research_plan.json"
    plan_path.write_text(json.dumps(plan_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    payload = {"research_plan": str(plan_path), "tracks": created}
    print(json.dumps(payload, indent=2, ensure_ascii=False) if args.json else f"Initialized {len(created)} tracks under {tracks_dir}")
    return 0


def _load_track_files(inputs: list[str]) -> list[tuple[Path, dict[str, Any]]]:
    paths: list[Path] = []
    for raw in inputs:
        p = Path(raw).resolve()
        if p.is_dir():
            for child in sorted(p.glob("*.json")):
                if child.name != "research_plan.json":
                    paths.append(child)
        elif p.is_file():
            paths.append(p)
        else:
            raise FileNotFoundError(f"Track input not found: {raw}")
    if not paths:
        raise ValueError("No track JSON files found to merge.")
    return [(p, json.loads(p.read_text(encoding="utf-8"))) for p in paths]


def _strip_restricted_payload(obj: dict[str, Any], policy: str) -> tuple[dict[str, Any], bool]:
    """Remove raw payload keys when x-policy is restricted; return sanitized dict and had_payload flag."""
    cleaned = dict(obj)
    had_payload = False
    if policy in _RESTRICTED_POLICIES:
        for k in _SENSITIVE_PAYLOAD_KEYS:
            if k in cleaned and cleaned[k]:
                had_payload = True
            cleaned.pop(k, None)
        cleaned["bundled"] = False
        cleaned["withheld"] = True
        cleaned.setdefault("governance_note", "Raw microdata withheld per x-policy governance; metadata/aggregates only.")
    return cleaned, had_payload


def _assign_citekey(src: dict[str, Any], used_keys: set[str]) -> str:
    raw_base = _slugify(str(src.get("id") or src.get("triad") or src.get("title") or "ref"), sep="_")
    if not raw_base[0].isalpha():
        raw_base = "ref_" + raw_base
    candidate = raw_base[:40]
    n = 2
    while candidate in used_keys:
        candidate = f"{raw_base[:35]}_{n}"
        n += 1
    used_keys.add(candidate)
    return candidate


def cmd_merge(args: argparse.Namespace) -> int:
    loaded = _load_track_files(args.inputs)
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    dedup_sources: dict[str, dict[str, Any]] = {}
    used_citekeys: set[str] = set()
    all_findings: list[dict[str, Any]] = []
    unresolved_items: list[str] = []
    governance_notes: list[dict[str, Any]] = []
    requires_critic = False
    track_summaries: list[dict[str, Any]] = []

    for fpath, tr in loaded:
        slug = str(tr.get("slug") or fpath.stem)
        status = str(tr.get("status") or "completed").strip().lower()
        is_emp = bool(tr.get("empirical"))
        if is_emp:
            requires_critic = True

        track_summaries.append({"slug": slug, "angle": tr.get("angle", ""), "status": status, "empirical": is_emp})

        if status in _INCOMPLETE_STATUSES:
            requires_critic = True
            unresolved_items.append(f"Track `{slug}` ended with status `{status}` (partial evidence; follow-up gap).")

        for gap in tr.get("unresolved") or []:
            gap_str = str(gap).strip()
            if gap_str and gap_str not in unresolved_items:
                unresolved_items.append(gap_str)
                requires_critic = True

        raw_sources = tr.get("sources") or []
        for idx, raw_s in enumerate(raw_sources, start=1):
            if not isinstance(raw_s, dict):
                continue
            pol = _normalize_policy(raw_s.get("x_policy") or raw_s.get("x-policy"))
            sanitized_s, had_payload = _strip_restricted_payload(raw_s, pol)
            if pol in _RESTRICTED_POLICIES:
                requires_critic = True
                governance_notes.append({
                    "track": slug,
                    "title": str(sanitized_s.get("title") or sanitized_s.get("triad") or sanitized_s.get("url") or f"source-{idx}"),
                    "x_policy": pol,
                    "stripped_raw_payload": had_payload,
                })
            if not _is_valid_locator(sanitized_s):
                raise ValueError(f"Track '{slug}' source #{idx} lacks a valid URL, DOI, or 3-part DataMesh triad: {sanitized_s}")

            loc_key = _canonical_locator(sanitized_s)
            if loc_key not in dedup_sources:
                ck = _assign_citekey(sanitized_s, used_citekeys)
                dedup_sources[loc_key] = {
                    "id": str(sanitized_s.get("id") or _slugify(str(sanitized_s.get("title") or ck))),
                    "citekey": ck,
                    "title": str(sanitized_s.get("title") or sanitized_s.get("triad") or sanitized_s.get("url") or sanitized_s.get("doi")),
                    "url": str(sanitized_s.get("url", "") or "").strip(),
                    "doi": str(sanitized_s.get("doi", "") or "").strip(),
                    "triad": str(sanitized_s.get("triad", "") or "").strip(),
                    "author": str(sanitized_s.get("author", "") or "").strip(),
                    "year": str(sanitized_s.get("year", "") or "").strip(),
                    "x-policy": pol,
                    "tracks": [slug],
                    **({"bundled": False, "withheld": True} if pol in _RESTRICTED_POLICIES else {}),
                }
            else:
                if slug not in dedup_sources[loc_key]["tracks"]:
                    dedup_sources[loc_key]["tracks"].append(slug)

        for f_item in tr.get("findings") or []:
            if isinstance(f_item, dict):
                pol = _normalize_policy(f_item.get("x_policy") or f_item.get("x-policy"))
                f_clean, _ = _strip_restricted_payload(f_item, pol)
                claim = str(f_clean.get("claim") or f_clean.get("text") or "").strip()
                quote = str(f_clean.get("quote") or "").strip()
                src_ref = str(f_clean.get("source") or f_clean.get("url") or f_clean.get("doi") or f_clean.get("triad") or "").strip()
                if f_clean.get("metric") is not None or f_clean.get("quantitative"):
                    requires_critic = True
                all_findings.append({"track": slug, "claim": claim, "quote": quote, "source_ref": src_ref, "x_policy": pol})
            elif isinstance(f_item, str) and f_item.strip():
                all_findings.append({"track": slug, "claim": f_item.strip(), "quote": "", "source_ref": "", "x_policy": "allow_all"})

    sources_list = list(dedup_sources.values())
    if not sources_list:
        raise ValueError("Merged tracks yielded zero verifiable primary sources.")

    # Resolve source_ref to deterministic citekey
    locator_to_ck: dict[str, str] = {}
    for s in sources_list:
        for candidate in (s["url"], s["doi"], s["triad"], s["id"], s["citekey"]):
            if candidate:
                locator_to_ck[candidate.strip().lower()] = s["citekey"]

    # Build references.bib
    bib_blocks: list[str] = []
    for s in sources_list:
        entry_type = "article" if s["doi"] else "misc"
        lines = [f"@{entry_type}{{{s['citekey']},", f"  title = {{{{{_bib_escape(s['title'])}}}}},"]
        if s["author"]:
            lines.append(f"  author = {{{_bib_escape(s['author'])}}},")
        if s["year"]:
            lines.append(f"  year = {{{s['year']}}},")
        if s["doi"]:
            lines.append(f"  doi = {{{s['doi']}}},")
        if s["url"]:
            lines.append(f"  url = {{{s['url']}}},")
        note_parts = [f"x-policy: {s['x-policy']}"]
        if s["triad"]:
            note_parts.append(f"DataMesh triad: {s['triad']}")
        lines.append(f"  note = {{{'; '.join(note_parts)}}},")
        lines.append("}")
        bib_blocks.append("\n".join(lines))

    bib_path = out_dir / "references.bib"
    bib_path.write_text("\n\n".join(bib_blocks) + "\n", encoding="utf-8")

    # Export FAIR-compatible metadata.fair.sources payload
    fair_sources = [
        {
            "id": s["id"],
            "title": s["title"],
            **({"url": s["url"]} if s["url"] else {}),
            **({"doi": s["doi"]} if s["doi"] else {}),
            **({"triad": s["triad"]} if s["triad"] else {}),
            "x-policy": s["x-policy"],
        }
        for s in sources_list
    ]
    fair_sources_path = out_dir / "fair_sources.json"
    fair_sources_path.write_text(json.dumps(fair_sources, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Build dossier.md with mandatory summary, inline citations, and Unresolved section
    md_lines = [
        f"# {args.title}",
        "",
        "## Executive Summary",
        "",
        args.summary.strip(),
        "",
        "## Research Tracks",
        "",
        "| Track | Status | Empirical | Angle |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for ts in track_summaries:
        md_lines.append(f"| `{ts['slug']}` | `{ts['status']}` | {'Yes' if ts['empirical'] else 'No'} | {ts['angle']} |")

    md_lines.extend(["", "## Verified Evidence & Findings", ""])
    for f in all_findings:
        ref_key = locator_to_ck.get(f["source_ref"].lower(), sources_list[0]["citekey"])
        quote_part = f" — *\"{f['quote']}\"* " if f["quote"] else ""
        md_lines.append(f"- **[{f['track']}]** {f['claim']}{quote_part}(@{ref_key})")

    md_lines.extend(["", "## Primary Sources & Data Governance", ""])
    for s in sources_list:
        loc = s["triad"] or s["doi"] or s["url"]
        policy_badge = f" (`x-policy: {s['x-policy']}`, withheld)" if s["x-policy"] in _RESTRICTED_POLICIES else f" (`x-policy: {s['x-policy']}`)"
        md_lines.append(f"- **@{s['citekey']}**: {s['title']} — `{loc}`{policy_badge}")

    md_lines.extend(["", "## Unresolved", ""])
    if unresolved_items:
        for gap in unresolved_items:
            md_lines.append(f"- {gap}")
    else:
        md_lines.append("- None identified across completed tracks within scope.")

    dossier_path = out_dir / "dossier.md"
    dossier_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "title": args.title,
        "requires_critic_review": requires_critic,
        "critic_verdict": args.critic_verdict or ("PENDING" if requires_critic else "NOT_REQUIRED"),
        "source_count": len(sources_list),
        "track_count": len(track_summaries),
        "governance": governance_notes,
        "artifacts": {
            "dossier.md": _sha256_file(dossier_path),
            "fair_sources.json": _sha256_file(fair_sources_path),
            "references.bib": _sha256_file(bib_path),
        },
    }
    manifest_path = out_dir / "dossier_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    result = {
        "dossier_dir": str(out_dir),
        "sources": len(sources_list),
        "findings": len(all_findings),
        "unresolved": len(unresolved_items),
        "requires_critic_review": requires_critic,
        "artifacts": list(manifest["artifacts"].keys()) + ["dossier_manifest.json"],
    }
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else f"Merged {len(sources_list)} sources into {out_dir}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    ddir = Path(args.dossier_dir).resolve()
    errors: list[str] = []
    checks: list[str] = []

    required = ("dossier.md", "fair_sources.json", "references.bib", "dossier_manifest.json")
    for fname in required:
        if not (ddir / fname).is_file():
            errors.append(f"Missing required dossier file: {fname}")
        else:
            checks.append(f"file:{fname}:OK")

    manifest: dict[str, Any] = {}
    if (ddir / "dossier_manifest.json").is_file():
        try:
            manifest = json.loads((ddir / "dossier_manifest.json").read_text(encoding="utf-8"))
            for rel, expected_sha in (manifest.get("artifacts") or {}).items():
                fpath = ddir / rel
                if not fpath.is_file():
                    errors.append(f"Manifest artifact missing: {rel}")
                elif _sha256_file(fpath) != expected_sha:
                    errors.append(f"SHA-256 mismatch for {rel}: expected {expected_sha}")
                else:
                    checks.append(f"sha256:{rel}:OK")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in dossier_manifest.json: {exc}")

    bib_keys: set[str] = set()
    if (ddir / "references.bib").is_file():
        bib_text = (ddir / "references.bib").read_text(encoding="utf-8")
        bib_keys = set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", bib_text))
        checks.append(f"references.bib:entries={len(bib_keys)}")

    if (ddir / "fair_sources.json").is_file():
        try:
            fs = json.loads((ddir / "fair_sources.json").read_text(encoding="utf-8"))
            if not isinstance(fs, list) or not fs:
                errors.append("fair_sources.json must be a non-empty list.")
            else:
                for idx, src in enumerate(fs, start=1):
                    if not isinstance(src, dict) or not _is_valid_locator(src):
                        errors.append(f"fair_sources.json entry #{idx} lacks valid URL, DOI, or 3-part triad.")
                        continue
                    pol = _normalize_policy(src.get("x-policy") or src.get("x_policy"))
                    if pol in _RESTRICTED_POLICIES:
                        for bad_k in _SENSITIVE_PAYLOAD_KEYS:
                            if bad_k in src and src[bad_k]:
                                errors.append(f"Restricted x-policy source #{idx} leaks '{bad_k}' microdata payload.")
                checks.append(f"fair_sources.json:count={len(fs)}:OK")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in fair_sources.json: {exc}")

    if (ddir / "dossier.md").is_file():
        md_text = (ddir / "dossier.md").read_text(encoding="utf-8")
        if not re.search(r"^##\s+Unresolved\b", md_text, flags=re.IGNORECASE | re.MULTILINE):
            errors.append("dossier.md missing required '## Unresolved' section.")
        else:
            checks.append("section:Unresolved:OK")
        non_code = re.sub(r"```.*?```", "", md_text, flags=re.DOTALL)
        for m in _CITEKEY_IN_MD_RE.finditer(non_code):
            ck = m.group(1)
            if not ck.startswith(_CROSSREF_PREFIXES) and ck not in bib_keys:
                errors.append(f"Orphan citation '@{ck}' in dossier.md missing from references.bib.")

    if args.strict_critic and manifest.get("requires_critic_review"):
        if manifest.get("critic_verdict") != "VERIFIED":
            errors.append(
                f"Critic gate required (requires_critic_review=true) but critic_verdict is '{manifest.get('critic_verdict')}'."
            )
        else:
            checks.append("critic_verdict:VERIFIED")

    report = {
        "dossier_dir": str(ddir),
        "valid": len(errors) == 0,
        "requires_critic_review": bool(manifest.get("requires_critic_review", False)),
        "critic_verdict": manifest.get("critic_verdict", "UNKNOWN"),
        "checks": checks,
        "errors": errors,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else f"Dossier verify: {'VALID' if report['valid'] else 'INVALID'}")
    return 0 if report["valid"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FAIR Deep Research track organizer, merger, and verifier.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-tracks", help="Initialize multi-track deep research manifests")
    p_init.add_argument("out_dir")
    p_init.add_argument("--topic", required=True)
    p_init.add_argument("--track", action="append", dest="tracks", default=[], help="slug:angle")
    p_init.add_argument("--budget", type=int, default=10)
    p_init.add_argument("--json", action="store_true")

    p_merge = sub.add_parser("merge", help="Merge tracks into dossier.md, fair_sources.json, and references.bib")
    p_merge.add_argument("inputs", nargs="+", help="Track directory or JSON files")
    p_merge.add_argument("--out", required=True)
    p_merge.add_argument("--title", required=True)
    p_merge.add_argument("--summary", required=True)
    p_merge.add_argument("--critic-verdict", default=None)
    p_merge.add_argument("--json", action="store_true")

    p_ver = sub.add_parser("verify", help="Verify dossier SHA-256 hashes, citations, x-policy, and Unresolved section")
    p_ver.add_argument("dossier_dir")
    p_ver.add_argument("--strict-critic", action="store_true")
    p_ver.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init-tracks":
        return cmd_init_tracks(args)
    if args.command == "merge":
        return cmd_merge(args)
    if args.command == "verify":
        return cmd_verify(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
