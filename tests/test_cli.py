import json
import subprocess
import sys
from pathlib import Path

import pytest

from schema_forge.cli import build_all, main
from schema_forge.render import render, to_script_tag
from schema_forge.types import SchemaError

ROOT = Path(__file__).resolve().parents[1]


def test_single_node_gets_context_at_the_top():
    document = json.loads(render([{"@type": "Thing", "name": "X"}]))

    assert document["@context"] == "https://schema.org"
    assert document["@type"] == "Thing"
    assert "@graph" not in document


def test_several_nodes_go_into_a_graph():
    document = json.loads(render([{"@type": "A"}, {"@type": "B"}]))

    assert len(document["@graph"]) == 2
    assert document["@graph"][0]["@type"] == "A"


def test_render_refuses_an_empty_list():
    with pytest.raises(ValueError):
        render([])


def test_script_tag_escapes_closing_tags():
    tag = to_script_tag([{"@type": "Thing", "name": "</script><b>x</b>"}])

    assert "</script><b>" not in tag.replace('</script>\n', '', 1).replace('\n</script>', '')
    assert "<\\/script>" in tag
    # Still valid JSON once unescaped.
    body = tag.split("\n", 1)[1].rsplit("\n", 1)[0]
    assert json.loads(body.replace("<\\/", "</"))["name"].startswith("</script>")


def test_build_all_reads_a_single_node_file():
    nodes = build_all({"type": "localbusiness", "name": "X"})
    assert len(nodes) == 1


def test_build_all_reads_a_schemas_list():
    nodes = build_all({
        "schemas": [
            {"type": "localbusiness", "name": "X"},
            {"type": "faq", "questions": [{"q": "Q?", "a": "A long enough answer here."}]},
        ]
    })

    assert [node["@type"] for node in nodes] == ["LocalBusiness", "FAQPage"]


def test_build_all_needs_a_type():
    with pytest.raises(SchemaError, match="top-level 'type'"):
        build_all({"name": "no type here"})

    with pytest.raises(SchemaError, match=r"schemas\[1\] has no 'type'"):
        build_all({"schemas": [{"type": "localbusiness", "name": "X"}, {"name": "Y"}]})


def test_cli_writes_a_file(tmp_path, capsys):
    source = tmp_path / "in.yaml"
    source.write_text(
        "type: localbusiness\nname: X\nphone: '+44 20 7946 0100'\naddress:\n  city: Porto Verde\n",
        encoding="utf-8",
    )
    target = tmp_path / "out.json"

    assert main([str(source), "-o", str(target), "--quiet"]) == 0

    document = json.loads(target.read_text(encoding="utf-8"))
    assert document["name"] == "X"


def test_cli_reports_a_missing_file(tmp_path, capsys):
    assert main([str(tmp_path / "nope.yaml")]) == 1
    assert "not found" in capsys.readouterr().err


def test_strict_mode_fails_on_warnings(tmp_path, capsys):
    source = tmp_path / "in.yaml"
    source.write_text("type: localbusiness\nname: X\nurl: /relative\n", encoding="utf-8")

    assert main([str(source), "--quiet"]) == 0
    assert main([str(source), "--strict", "--quiet"]) == 1


def test_the_bundled_examples_build_cleanly():
    for example in sorted((ROOT / "examples").glob("*.yaml")):
        result = subprocess.run(
            [sys.executable, "-m", "schema_forge.cli", str(example), "--quiet"],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )

        assert result.returncode == 0, result.stderr
        json.loads(result.stdout)
