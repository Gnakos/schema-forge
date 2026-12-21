from __future__ import annotations

import json
from typing import Any

CONTEXT = "https://schema.org"


def render(nodes: list[dict], indent: int | None = 2) -> str:
    """Wraps one or more nodes in a JSON-LD document.

    A single node gets @context at the top level. Several nodes go into @graph,
    which keeps them in one script tag instead of several.
    """
    if not nodes:
        raise ValueError("nothing to render")

    if len(nodes) == 1:
        document: dict[str, Any] = {"@context": CONTEXT, **nodes[0]}
    else:
        document = {"@context": CONTEXT, "@graph": nodes}

    return json.dumps(document, indent=indent, ensure_ascii=False)


def to_script_tag(nodes: list[dict], indent: int | None = 2) -> str:
    body = render(nodes, indent)
    # A literal </script> inside JSON would close the tag early; the escaped
    # form is still valid JSON and parses identically.
    body = body.replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{body}\n</script>'
