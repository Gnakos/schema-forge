from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from .check import check
from .render import render, to_script_tag
from .types import SchemaError, build


def load(path: Path) -> dict:
    if str(path) == "-":
        return yaml.safe_load(sys.stdin) or {}

    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def build_all(document: dict) -> list[dict]:
    """A file holds either one node (with a top-level `type`) or a list of them."""
    if "type" in document:
        entries = [document]
    elif isinstance(document.get("schemas"), list):
        entries = document["schemas"]
    else:
        raise SchemaError("expected a top-level 'type' key or a 'schemas' list")

    nodes = []
    for i, entry in enumerate(entries):
        kind = entry.get("type")
        if not kind:
            raise SchemaError(f"schemas[{i}] has no 'type'")
        nodes.append(build(kind, entry))

    return nodes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="schema-forge",
        description="Build schema.org JSON-LD from a YAML file.",
    )
    parser.add_argument("source", type=Path, help="YAML file, or - for stdin")
    parser.add_argument("-o", "--out", type=Path, help="write here instead of stdout")
    parser.add_argument("--tag", action="store_true", help="wrap in a <script> tag")
    parser.add_argument("--compact", action="store_true", help="no indentation")
    parser.add_argument("--strict", action="store_true", help="exit non-zero on warnings")
    parser.add_argument("--quiet", action="store_true", help="suppress warnings")

    args = parser.parse_args(argv)

    try:
        document = load(args.source)
    except FileNotFoundError:
        print(f"schema-forge: {args.source} not found", file=sys.stderr)
        return 1
    except yaml.YAMLError as err:
        print(f"schema-forge: could not read {args.source}: {err}", file=sys.stderr)
        return 1

    try:
        nodes = build_all(document)
    except SchemaError as err:
        print(f"schema-forge: {err}", file=sys.stderr)
        return 1

    warnings = [warning for node in nodes for warning in check(node)]

    if warnings and not args.quiet:
        for warning in warnings:
            print(f"warning: {warning}", file=sys.stderr)

    indent = None if args.compact else 2
    output = to_script_tag(nodes, indent) if args.tag else render(nodes, indent)

    if args.out:
        args.out.write_text(output + "\n", encoding="utf-8")
        if not args.quiet:
            print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(output)

    return 1 if (warnings and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
