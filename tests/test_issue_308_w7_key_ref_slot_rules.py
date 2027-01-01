"""Acceptance tests for issue #308: enforce W7 key/ref constraints and slot
assignment rules.

Covers:
- `key={...}` outside a direct `#for` body child is rejected.
- Scalar `ref={...}` inside a `#for` body is rejected.
- Invalid `slot=` assignment / `<slot>` `name` combinations are rejected.
- Valid uses still parse.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"

# Test sources are written to a temp dir. Prefer /tmp/opencode (repo
# convention), but fall back to /tmp when /tmp/opencode is not writable.
_TEST_TMP = Path("/tmp/opencode")
if not os.access(_TEST_TMP, os.W_OK):
    _TEST_TMP = Path("/tmp")


def iolite_cmd(*args: str) -> list[str]:
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def parse_source(source: str, name: str = "case.iol") -> tuple[int, str, str]:
    path = _TEST_TMP / name
    path.write_text(source, encoding="utf-8")
    result = subprocess.run(
        iolite_cmd("parse", str(path)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


def parse_ok(source: str, name: str = "ok.iol") -> None:
    code, out, err = parse_source(source, name)
    assert code == 0, f"expected parse to succeed\nstdout:\n{out}\nstderr:\n{err}"


def parse_err(source: str, name: str = "err.iol") -> str:
    code, out, err = parse_source(source, name)
    assert code != 0, f"expected parse to fail\nstdout:\n{out}\nstderr:\n{err}"
    return out + err


def test_key_on_direct_for_child_is_valid() -> None:
    parse_ok(
        "#for item in items\n  <li key={item.id}>{item.text}\n",
        "key_direct.iol",
    )


def test_key_outside_for_body_is_rejected() -> None:
    diag = parse_err("<div key={id}>hello\n", "key_outside.iol")
    assert "`key={...}` is only allowed on a direct child of a `#for` body" in diag
    assert "key_outside.iol:1:6:" in diag


def test_key_nested_inside_for_but_not_direct_child_is_rejected() -> None:
    diag = parse_err(
        "#for item in items\n  <div>\n    <span key={item.id}>x\n",
        "key_nested.iol",
    )
    assert "`key={...}` is only allowed on a direct child of a `#for` body" in diag


def test_scalar_ref_outside_for_is_valid() -> None:
    parse_ok('<input ref={el}>\n<script>\nconst el = ref()\n</script>\n', "ref_ok.iol")


def test_scalar_ref_inside_for_body_is_rejected() -> None:
    diag = parse_err(
        "#for item in items\n  <input ref={el}>\n",
        "ref_in_for.iol",
    )
    assert "scalar `ref={...}` is not allowed inside a `#for` body" in diag
    assert "ref_in_for.iol:2:10:" in diag


def test_slot_assignment_static_string_is_valid() -> None:
    parse_ok(
        "<Card>\n  <span slot=\"header\">Hi\n",
        "slot_assign_ok.iol",
    )


def test_slot_outlet_default_and_named_are_valid() -> None:
    parse_ok(
        "<Card>\n  <slot>fallback\n  <slot name=\"header\">Head\n",
        "slot_outlet_ok.iol",
    )


def test_slot_assignment_expression_is_rejected() -> None:
    diag = parse_err("<div slot={name}>x\n", "slot_expr.iol")
    assert "`slot` assignment must be a static string" in diag


def test_slot_name_expression_is_rejected() -> None:
    diag = parse_err("<slot name={header}>\n", "slot_name_expr.iol")
    assert "slot `name` on `<slot>` must be a static string" in diag


def test_slot_attribute_on_slot_element_is_rejected() -> None:
    diag = parse_err('<slot slot="x">\n', "slot_on_slot.iol")
    assert "`slot` attribute is not valid on a `<slot>` element" in diag
