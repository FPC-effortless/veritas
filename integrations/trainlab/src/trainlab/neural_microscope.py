"""Local-only expandable microscope for explicitly pinned neural JSON reports."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
from pathlib import Path

MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_NODES = 100_000
MAX_DEPTH = 32


def _escape(value):
    return html.escape(str(value), quote=True)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"nonfinite JSON constant: {value}")


def _render(value, depth, budget):
    if depth > MAX_DEPTH:
        raise ValueError("report nesting exceeds microscope limit")
    budget[0] += 1
    if budget[0] > MAX_NODES:
        raise ValueError("report node budget exceeded")
    if isinstance(value, dict):
        rows = []
        for key, child in value.items():
            rows.append(f"<dt>{_escape(key)}</dt><dd>{_render(child, depth+1, budget)}</dd>")
        return f'<details><summary>Object ({len(value)} fields)</summary><dl>' + (
            "".join(rows) + "</dl></details>"
        )
    if isinstance(value, list):
        children = "".join(f"<li>{_render(v, depth+1, budget)}</li>" for v in value)
        return f'<details><summary>Array ({len(value)} entries)</summary><ol>' + (
            children + "</ol></details>"
        )
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return "<code>" + _escape(json.dumps(value, ensure_ascii=True, allow_nan=False)) + "</code>"


def build_microscope(reports, output, *, authorized_local_only=False):
    """Build a single offline page from pinned, local JSON reports.

    Each (path, sha256) must identify an operator-authorized report.
    This does not sanitize private data, launch a server or authenticate authors.
    The resulting page contains the report values: keep it in authorized storage.
    """
    if authorized_local_only is not True:
        raise ValueError("explicit authorization for local report processing required")
    if not isinstance(reports, list) or not 1 <= len(reports) <= 16:
        raise ValueError("one to sixteen pinned reports required")
    total, budget, sections, pins = 0, [0], [], set()
    for path, sha in reports:
        if (not isinstance(sha, str) or len(sha) != 64
                or any(c not in "0123456789abcdef" for c in sha)):
            raise ValueError("lowercase SHA256 pin required")
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("local regular report file required")
        with path.open("rb") as source:
            data = source.read(MAX_FILE + 1)
        total += len(data)
        if len(data) > MAX_FILE or total > MAX_TOTAL:
            raise ValueError("microscope file budget exceeded")
        if hashlib.sha256(data).hexdigest() != sha or sha in pins:
            raise ValueError("report hash mismatch or duplicate report")
        pins.add(sha)
        try:
            report = json.loads(data, object_pairs_hook=_pairs, parse_constant=_invalid_constant)
        except (UnicodeError, RecursionError) as exc:
            raise ValueError("invalid report JSON") from exc
        if not isinstance(report, dict):
            raise ValueError("top-level report object required")
        rendered = _render(report, 0, budget)
        sections.append(
            "<section><h2>" + _escape(path.name) + "</h2><p>Schema: "
            + _escape(report.get("schema", "unspecified")) + " · Status: "
            + _escape(report.get("status", "unspecified")) + "</p>"
            + "<p>Scientific qualification: "
            + _escape(report.get("scientific_qualification", "unspecified")) + "</p>"
            + "<p class=pin>SHA-256: " + sha + "</p>" + rendered + "</section>"
        )
    page = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">
<title>Veritas local neural microscope</title><style>
*{box-sizing:border-box}body{margin:0 auto;max-width:1100px;padding:24px;
font:16px/1.5 system-ui,sans-serif;background:#fafafa;color:#172033}
h1{font-size:1.65rem}h2{font-size:1.2rem;overflow-wrap:anywhere}
section{border:1px solid #b8c3d4;border-radius:8px;background:white;padding:16px;margin:16px 0}
.pin,code{overflow-wrap:anywhere;white-space:pre-wrap}details{padding:6px 0}
summary{cursor:pointer;font-weight:600}dt{font-weight:600;color:#28445e}
dd{margin:0 0 8px 12px}ol{padding-left:24px}li{margin:4px 0}
@media(max-width:480px){body{padding:12px}section{padding:10px}}
</style></head><body><h1>Veritas local neural microscope</h1>
<p>Private/local inspection only. Report contents are embedded in this file.
Do not publish it without authorization. Expand objects and arrays to examine
the original values. These reports do not prove execution or scientific validity.</p>
""" + "".join(sections) + "</body></html>"
    output = Path(output)
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as target:
        target.write(page)
    return {"reports": len(sections), "nodes": budget[0],
            "output_sha256": hashlib.sha256(page.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", nargs=2, action="append", required=True,
                        metavar=("PATH", "SHA256"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--authorized-local-only", action="store_true")
    args = parser.parse_args()
    result = build_microscope(
        args.report, args.output, authorized_local_only=args.authorized_local_only,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
