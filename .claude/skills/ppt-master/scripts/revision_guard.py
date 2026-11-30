#!/usr/bin/env python3
"""
PPT Master - Revision Guard

Record a chat revision of specific generated pages before editing, then verify
afterwards that nothing outside the declared pages and top-level units changed.
`start` stores a baseline (page hashes plus a full svg_output/ copy) and keeps
the pre-edit target pages as live-preview page versions; `check` compares the
current pages against that baseline unit by unit, byte for byte. See
workflows/revise-pages.md for the procedure that runs it.

Usage:
    python3 scripts/revision_guard.py start <project_path> --pages <spec> --mode local|page [--groups <ids>]
    python3 scripts/revision_guard.py check <project_path> [--also <ids> --reason <text>]
    python3 scripts/revision_guard.py abort <project_path> --reason <text>

Examples:
    python3 scripts/revision_guard.py start projects/demo --pages 3 --mode local --groups title-slot
    python3 scripts/revision_guard.py start projects/demo --pages 5 --mode page
    python3 scripts/revision_guard.py check projects/demo
    python3 scripts/revision_guard.py check projects/demo --also subtitle --reason "title wrapped to two lines"

Dependencies:
    None (only uses standard library)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
import xml.parsers.expat
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from console_encoding import configure_utf8_stdio
from svg_quality_checker import _filter_svg_pages

configure_utf8_stdio()

REVISIONS_DIR = Path("backup") / "revisions"
# Same layout as svg_editor/server.py PAGE_VERSIONS_DIR, so its Restore lists these.
PAGE_VERSIONS_DIR = Path("backup") / "pages"
MODES = ("local", "page")
ROOT_KEY = "@root"
BETWEEN_KEY = "@between"
# Structured-template atoms the exporter compiles once per Master / Layout for every slide using it.
SHARED_LAYERS = ("master", "layout")

_WS_RE = re.compile(rb"\s+")
_XMLNS_RE = re.compile(rb"\sxmlns(?::[\w.-]+)?\s*=\s*(?:\"[^\"]*\"|'[^']*')")
_PAGE_TOKEN_RE = re.compile(r"(\d+):(.+)")
_LEADING_NUMBER_RE = re.compile(r"(\d+)")


class PageParseError(ValueError):
    """An SVG page is not well-formed XML."""


@dataclass
class Unit:
    key: str
    tag: str
    layer: str
    raw: bytes


@dataclass
class PageParse:
    root_tag: bytes
    master_key: str
    layout_key: str
    units: dict[str, Unit]
    between: bytes


@dataclass
class UnitDiff:
    changed: list[str]
    added: list[str]
    removed: list[str]
    unchanged: int
    moved: list[str] = field(default_factory=list)


def _tag_end(data: bytes, start: int) -> int:
    """Return the index just past the ``>`` that closes the start tag at ``start``."""
    quote = 0
    for index in range(start + 1, len(data)):
        byte = data[index]
        if quote:
            if byte == quote:
                quote = 0
        elif byte in (0x22, 0x27):
            quote = byte
        elif byte == 0x3E:
            return index + 1
    raise PageParseError("unterminated start tag")


def _unique_key(key: str, units: dict[str, Unit]) -> str:
    if key not in units:
        return key
    suffix = 2
    while f"{key}#{suffix}" in units:
        suffix += 1
    return f"{key}#{suffix}"


def parse_page(data: bytes) -> PageParse:
    """Split one SVG page into its root start tag and the exact bytes of each direct child.

    A child is keyed by its ``id``; an unnamed child by its tag name, with
    ``tag[2]``, ``tag[3]`` for later unnamed siblings of the same tag.
    ``between`` holds every byte outside the root start tag and the children,
    with whitespace removed, so re-indentation between units is not a change.
    """
    parser = xml.parsers.expat.ParserCreate()
    depth = 0
    root: dict = {}
    spans: list[list] = []

    def on_start(name, attrs):
        nonlocal depth
        depth += 1
        if depth == 1:
            root.update(start=parser.CurrentByteIndex, attrs=attrs)
        elif depth == 2:
            spans.append([parser.CurrentByteIndex, -1, name, attrs])

    def on_end(_name):
        nonlocal depth
        if depth == 1:
            root["close"] = parser.CurrentByteIndex
        elif depth == 2:
            spans[-1][1] = parser.CurrentByteIndex
        depth -= 1

    parser.StartElementHandler = on_start
    parser.EndElementHandler = on_end
    try:
        parser.Parse(data, True)
    except xml.parsers.expat.ExpatError as exc:
        raise PageParseError(str(exc)) from exc

    root_start = root["start"]
    root_tag_end = _tag_end(data, root_start)
    attrs = root["attrs"]
    units: dict[str, Unit] = {}
    unnamed: dict[str, int] = {}
    pieces = [data[:root_start]]
    if data[root_tag_end - 2:root_tag_end] == b"/>":
        pieces.append(data[root_tag_end:])
    else:
        cursor = root_tag_end
        for start, close, name, child_attrs in spans:
            tag_end = _tag_end(data, start)
            end = tag_end if data[tag_end - 2:tag_end] == b"/>" else data.index(b">", close) + 1
            pieces.append(data[cursor:start])
            cursor = end
            key = child_attrs.get("id")
            if not key:
                unnamed[name] = unnamed.get(name, 0) + 1
                key = name if unnamed[name] == 1 else f"{name}[{unnamed[name]}]"
            key = _unique_key(key, units)
            units[key] = Unit(key=key, tag=name,
                              layer=child_attrs.get("data-pptx-layer", ""),
                              raw=data[start:end])
        pieces.append(data[cursor:])
    return PageParse(
        root_tag=data[root_start:root_tag_end],
        master_key=attrs.get("data-pptx-master", ""),
        layout_key=attrs.get("data-pptx-layout", ""),
        units=units,
        between=_WS_RE.sub(b"", b"".join(pieces)),
    )


def _moved_keys(before_keys: list[str], after_keys: list[str], declared: set[str]) -> list[str]:
    """Keys whose stacking order changed: the complement of a heaviest common subsequence.

    Undeclared keys outweigh all declared keys together, so when a reorder can be explained
    by moving declared units only, only declared units are reported as moved.
    """
    common = set(before_keys) & set(after_keys)
    old = [key for key in before_keys if key in common]
    new = [key for key in after_keys if key in common]
    if old == new:
        return []
    weight = {key: 1 if key in declared else len(old) + 1 for key in old}
    rows, cols = len(old), len(new)
    best = [[0] * (cols + 1) for _ in range(rows + 1)]
    for i in range(rows - 1, -1, -1):
        for j in range(cols - 1, -1, -1):
            if old[i] == new[j]:
                best[i][j] = weight[old[i]] + best[i + 1][j + 1]
            else:
                best[i][j] = max(best[i + 1][j], best[i][j + 1])
    kept: set[str] = set()
    i = j = 0
    while i < rows and j < cols:
        if old[i] == new[j]:
            kept.add(old[i])
            i += 1
            j += 1
        elif best[i + 1][j] >= best[i][j + 1]:
            i += 1
        else:
            j += 1
    return [key for key in new if key not in kept]


def diff_units(before: PageParse, after: PageParse, declared: Optional[set[str]] = None) -> UnitDiff:
    """Compare two parses of one page: changed / added / removed / moved keys and the unchanged count.

    ``declared`` only steers which side of an ambiguous reorder counts as moved.
    """
    moved = _moved_keys(list(before.units), list(after.units), declared or set())
    changed: list[str] = []
    added: list[str] = []
    unchanged = 0
    if before.root_tag != after.root_tag:
        changed.append(ROOT_KEY)
    if before.between != after.between:
        changed.append(BETWEEN_KEY)
    for key, unit in after.units.items():
        old = before.units.get(key)
        if old is None:
            added.append(key)
        elif old.raw != unit.raw:
            changed.append(key)
        elif key not in moved:
            unchanged += 1
    removed = [key for key in before.units if key not in after.units]
    return UnitDiff(changed=changed, added=added, removed=removed, unchanged=unchanged, moved=moved)


def _canonical(raw: bytes, root_tag: bytes) -> bytes:
    """C14N form of one unit, wrapped in the page's namespace declarations; raw bytes if unparsable."""
    declarations = b" ".join(match.group(0).strip() for match in _XMLNS_RE.finditer(root_tag))
    wrapped = b"<_unit " + declarations + b">" + raw + b"</_unit>"
    try:
        return ET.canonicalize(xml_data=wrapped.decode("utf-8"), strip_text=True).encode("utf-8")
    except (ET.ParseError, UnicodeDecodeError):
        return raw


def shared_map(page: PageParse, layer: str) -> dict[str, bytes]:
    """Map each top-level unit of a shared ``layer`` (master / layout) to its canonical bytes."""
    return {unit.key: _canonical(unit.raw, page.root_tag)
            for unit in page.units.values() if unit.layer == layer}


def _shared_key(page: PageParse, layer: str) -> tuple[str, ...]:
    return (page.master_key,) if layer == "master" else (page.master_key, page.layout_key)


def _shared_violations(
    name: str,
    before: PageParse,
    after: PageParse,
    others: dict[str, PageParse],
) -> list[str]:
    """Flag shared atoms this revision made differ from other pages using the same Master/Layout."""
    violations: list[str] = []
    for layer in SHARED_LAYERS:
        after_map = shared_map(after, layer)
        key = _shared_key(after, layer)
        unchanged = (list(shared_map(before, layer).items()) == list(after_map.items())
                     and _shared_key(before, layer) == key)
        if unchanged or not all(key):
            continue
        conflicts: dict[str, list[str]] = {}
        for other_name, other in others.items():
            if other_name == name or _shared_key(other, layer) != key:
                continue
            other_map = shared_map(other, layer)
            if list(other_map) != list(after_map):
                conflicts.setdefault(f"{layer} atoms", []).append(other_name)
                continue
            for atom, canonical in after_map.items():
                if other_map[atom] != canonical:
                    conflicts.setdefault(atom, []).append(other_name)
                    break
        for atom, pages in conflicts.items():
            verb = "differ" if atom == f"{layer} atoms" else "differs"
            more = f" (and {len(pages) - 1} more)" if len(pages) > 1 else ""
            violations.append(f"{name}: {atom} {verb} from {pages[0]} sharing {layer} '{key[-1]}'{more}")
    return violations


def _parse_pages(current: dict[str, Path]) -> dict[str, PageParse]:
    """Parse every current page, other targets included; skip pages that do not parse."""
    pages: dict[str, PageParse] = {}
    for name, path in current.items():
        try:
            pages[name] = parse_page(path.read_bytes())
        except PageParseError:
            continue
    return pages


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _now_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _page_number(name: str) -> Optional[int]:
    match = _LEADING_NUMBER_RE.match(name)
    return int(match.group(1)) if match else None


def _parse_named(path: Path, name: str) -> PageParse:
    try:
        return parse_page(path.read_bytes())
    except PageParseError as exc:
        raise PageParseError(f"{name}: {exc}") from exc


def parse_tokens(value: str, pages: list[str]) -> dict[str, set[str]]:
    """Map each target page to declared unit keys; ``N:id`` limits ``id`` to page N."""
    result: dict[str, set[str]] = {page: set() for page in pages}
    for token in (part.strip() for part in value.split(",")):
        if not token:
            continue
        match = _PAGE_TOKEN_RE.fullmatch(token)
        if match:
            number, key = int(match.group(1)), match.group(2).strip()
            matched = [page for page in pages if _page_number(page) == number]
            if not matched:
                raise ValueError(f"{token}: page {number} is not a target page of this revision")
            for page in matched:
                result[page].add(key)
        else:
            for page in pages:
                result[page].add(token)
    return result


def store_page_version(project: Path, name: str, data: bytes) -> Optional[str]:
    """Keep ``data`` as the newest live-preview version of page ``name`` unless it already is."""
    version_dir = project / PAGE_VERSIONS_DIR / Path(name).stem
    existing = sorted(version_dir.glob("*.svg")) if version_dir.is_dir() else []
    if existing and existing[-1].read_bytes() == data:
        return None
    version_dir.mkdir(parents=True, exist_ok=True)
    version_id = _now_id()
    (version_dir / f"{version_id}.svg").write_bytes(data)
    return version_id


def find_open_revision(project: Path) -> Optional[dict]:
    """Return the newest manifest whose status is ``open``, or None."""
    root = project / REVISIONS_DIR
    if not root.is_dir():
        return None
    for manifest_path in sorted(root.glob("*/manifest.json"), reverse=True):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"warning: skipping unreadable {manifest_path}: {exc}", file=sys.stderr)
            continue
        if manifest.get("status") == "open":
            return manifest
    return None


def _write_manifest(project: Path, manifest: dict) -> None:
    path = project / REVISIONS_DIR / manifest["revision_id"] / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def check_revision(
    project: Path,
    manifest: dict,
    also: dict[str, set[str]],
    reason: str = "",
) -> tuple[list[str], list[str]]:
    """Compare current pages with the revision baseline.

    Returns:
        ``(report_lines, violation_lines)``; the revision passes when the second list is empty.
    """
    baseline_dir = project / REVISIONS_DIR / manifest["revision_id"] / "svg_output"
    current = {path.name: path for path in sorted((project / "svg_output").glob("*.svg"))}
    baseline_hashes: dict[str, str] = manifest["page_hashes"]
    targets: list[str] = manifest["pages"]
    report: list[str] = []
    violations: list[str] = []
    all_pages: Optional[dict[str, PageParse]] = None
    local = manifest["mode"] == "local"

    for name in targets:
        if name not in current:
            violations.append(f"{name}: removed during the revision")
            continue
        before = _parse_named(baseline_dir / name, name)
        after = _parse_named(current[name], name)
        extra = also.get(name, set())
        declared = set(manifest["groups"].get(name, [])) | extra if local else set()
        diff = diff_units(before, after, declared)
        if any(unit.layer in SHARED_LAYERS for unit in (*before.units.values(), *after.units.values())):
            if all_pages is None:
                all_pages = _parse_pages(current)
            violations.extend(_shared_violations(name, before, after, all_pages))
        line = f"{name}: changed {', '.join(diff.changed) or 'nothing'}"
        for label, keys in (("added", diff.added), ("removed", diff.removed), ("moved", diff.moved)):
            if keys:
                line += f"; {label} {', '.join(keys)}"
        report.append(f"{line}; {diff.unchanged} unchanged")
        if not local:
            continue
        for label, keys in (("change", diff.changed), ("addition", diff.added),
                            ("removal", diff.removed), ("move", diff.moved)):
            violations.extend(f"{name}: undeclared {label}: {key}" for key in keys if key not in declared)
        touched = diff.changed + diff.added + diff.removed + diff.moved
        used_extra = list(dict.fromkeys(key for key in touched if key in extra))
        if used_extra:
            report.append(f"{name}: allowed extra {', '.join(used_extra)} (reason: {reason})")

    unchanged_pages = 0
    for name, path in current.items():
        if name in targets:
            continue
        if name not in baseline_hashes:
            violations.append(f"{name}: added during the revision")
        elif _sha256(path.read_bytes()) != baseline_hashes[name]:
            violations.append(f"{name}: changed outside the revision")
        else:
            unchanged_pages += 1
    violations.extend(f"{name}: removed during the revision"
                      for name in baseline_hashes if name not in current and name not in targets)
    report.append(f"other pages: {unchanged_pages} unchanged")
    return report, violations


def cmd_start(args: argparse.Namespace) -> int:
    project = Path(args.project_path)
    svg_dir = project / "svg_output"
    files = sorted(svg_dir.glob("*.svg")) if svg_dir.is_dir() else []
    if not files:
        print(f"Error: no SVG pages in {svg_dir}. Run start on a generated project.", file=sys.stderr)
        return 2
    open_revision = find_open_revision(project)
    if open_revision:
        rid = open_revision["revision_id"]
        print(f'An open revision {rid} exists for {", ".join(open_revision["pages"])}. '
              f'Run "revision_guard.py check {project}" to close it. If its request was cancelled '
              f"or its pages changed outside it (browser Apply / Restore, update_spec.py), run "
              f'"revision_guard.py abort {project} --reason <why>" instead; abort leaves svg_output/ '
              f"as it is. To discard that revision's own edits first, copy the pages back from "
              f"backup/revisions/{rid}/svg_output/.", file=sys.stderr)
        return 2
    targets = [path.name for path in _filter_svg_pages(files, args.pages)]
    if not targets:
        print(f"Error: --pages {args.pages!r} matched no page in {svg_dir}.", file=sys.stderr)
        return 2
    if args.mode == "local" and not args.groups.strip():
        print("Error: local mode needs --groups <ids>: the top-level ids you will edit.", file=sys.stderr)
        return 2
    if args.mode == "page" and args.groups.strip():
        print("Error: page mode takes no --groups; every unit of the target pages may change.",
              file=sys.stderr)
        return 2
    try:
        groups = parse_tokens(args.groups, targets) if args.mode == "local" else {}
        parsed = {name: _parse_named(svg_dir / name, name) for name in targets}
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    for name, keys in groups.items():
        for key in sorted(keys - set(parsed[name].units) - {ROOT_KEY, BETWEEN_KEY}):
            print(f"note: {name}: {key} not present yet; treated as a new unit", file=sys.stderr)

    revision_id = _now_id()
    copy_dir = project / REVISIONS_DIR / revision_id / "svg_output"
    copy_dir.mkdir(parents=True)
    page_hashes = {}
    for path in files:
        data = path.read_bytes()
        (copy_dir / path.name).write_bytes(data)
        page_hashes[path.name] = _sha256(data)
    page_versions = {name: store_page_version(project, name, (svg_dir / name).read_bytes())
                     for name in targets}
    _write_manifest(project, {
        "revision_id": revision_id,
        "status": "open",
        "mode": args.mode,
        "pages": targets,
        "groups": {name: sorted(keys) for name, keys in groups.items()},
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "page_hashes": page_hashes,
        "page_versions": page_versions,
    })
    print(f"Revision {revision_id} started ({args.mode}): {', '.join(targets)}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project = Path(args.project_path)
    manifest = find_open_revision(project)
    if manifest is None:
        print('No open revision. Run "revision_guard.py start" before editing.', file=sys.stderr)
        return 2
    if args.also.strip() and not args.reason.strip():
        print('Error: --also needs --reason "<why these units had to move>".', file=sys.stderr)
        return 2
    if args.also.strip() and manifest["mode"] != "local":
        print("Error: --also applies only to local revisions; page mode already allows every unit "
              "of the target pages.", file=sys.stderr)
        return 2
    rid = manifest["revision_id"]
    if not (project / REVISIONS_DIR / rid / "svg_output").is_dir():
        print(f"Error: baseline copy backup/revisions/{rid}/svg_output/ is missing.", file=sys.stderr)
        return 2
    try:
        also = parse_tokens(args.also, manifest["pages"])
        report, violations = check_revision(project, manifest, also, args.reason.strip())
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"Revision {rid} ({manifest['mode']}): {'FAIL' if violations else 'PASS'}")
    for line in report:
        print(f"  {line}")
    for line in violations:
        print(f"  [FAIL] {line}")
    if violations:
        hint = f"Fix: restore only changes this revision made, from backup/revisions/{rid}/svg_output/"
        if manifest["mode"] == "local" and any(": undeclared " in line for line in violations):
            hint += (', or re-run check with --also <ids> --reason "<why>" for neighbours '
                     "displaced by the declared change")
        print(f"{hint}. If a flagged change came from outside this revision, do not restore it: "
              f'run "revision_guard.py abort {project} --reason <why>" and start again.')
        return 1
    manifest.update(
        status="passed",
        closed_at=datetime.now().isoformat(timespec="seconds"),
        allowed_extra={name: sorted(keys) for name, keys in also.items() if keys},
        reason=args.reason.strip(),
    )
    _write_manifest(project, manifest)
    return 0


def cmd_abort(args: argparse.Namespace) -> int:
    project = Path(args.project_path)
    manifest = find_open_revision(project)
    if manifest is None:
        print("No open revision to abort.", file=sys.stderr)
        return 2
    reason = args.reason.strip()
    if not reason:
        print('Error: abort needs --reason "<why the revision is abandoned>".', file=sys.stderr)
        return 2
    manifest.update(
        status="abandoned",
        closed_at=datetime.now().isoformat(timespec="seconds"),
        reason=reason,
    )
    _write_manifest(project, manifest)
    rid = manifest["revision_id"]
    print(f"Revision {rid} abandoned ({reason}). svg_output/ is unchanged; the baseline stays in "
          f"backup/revisions/{rid}/svg_output/.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Record a chat page revision, then verify nothing outside it changed.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start", help="record the revision before editing",
                           description="Record target pages, mode, and declared units before editing.")
    start.add_argument("project_path", help="project directory containing svg_output/")
    start.add_argument("--pages", required=True,
                       help="pages to revise: numbers, N-M ranges, or file-name parts "
                            "(same syntax as svg_quality_checker.py --pages)")
    start.add_argument("--mode", required=True, choices=MODES,
                       help="local: only the --groups units may change; page: the target pages "
                            "may be redone")
    start.add_argument("--groups", default="",
                       help="local mode: comma-separated top-level ids you will edit; N:id limits "
                            "an id to page N; @root and @between are also accepted")

    check = sub.add_parser("check", help="verify the open revision after editing",
                           description="Compare current pages with the open revision baseline.")
    check.add_argument("project_path", help="project directory containing svg_output/")
    check.add_argument("--also", default="",
                       help="local mode: extra top-level ids displaced by the declared change "
                            "(requires --reason)")
    check.add_argument("--reason", default="", help="why the --also units had to change")

    abort = sub.add_parser("abort", help="close the open revision without checking it",
                           description="Mark the open revision abandoned; svg_output/ is not touched.")
    abort.add_argument("project_path", help="project directory containing svg_output/")
    abort.add_argument("--reason", required=True,
                       help="why the revision is abandoned (cancelled request, outside edit, ...)")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "start":
        return cmd_start(args)
    if args.command == "abort":
        return cmd_abort(args)
    return cmd_check(args)


if __name__ == "__main__":
    raise SystemExit(main())
