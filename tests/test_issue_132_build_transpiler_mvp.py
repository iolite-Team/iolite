"""Acceptance tests for issue #132: Ship transpiler MVP (v0.4.0).

Covers:
- representative programs (counter, todo, form) build end-to-end via
  ``iolite build`` to HTML + CSS + JS next to the source,
- each output is runnable plain HTML / plain CSS / plain JavaScript,
- no framework dependency: the emitted output does not import or load any
  frontend framework (React, Vue, Angular, Svelte, etc.),
- the build is deterministic: the same source produces identical bytes.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "target" / "debug" / "iolite"

EXAMPLES = ("counter", "todo", "form")

# Tokens that would indicate a framework dependency in the emitted JS/CSS.
FRAMEWORK_MARKERS = (
    "react",
    "vue",
    "angular",
    "svelte",
    "preact",
    "lit",
    "htmx",
    "alpine",
    "solid",
    "cdnjs.cloudflare.com",
    "unpkg.com",
    "cdn.jsdelivr.net",
)


def iolite_cmd(*args: str) -> list[str]:
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def build_example(name: str, tmp_path: Path) -> dict[str, str]:
    """Build ``examples/<name>/<name>.iol`` into ``tmp_path`` and return outputs."""
    src = REPO_ROOT / "examples" / name / f"{name}.iol"
    assert src.is_file(), f"missing representative program {src}"
    destination = tmp_path / f"{name}.iol"
    destination.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    res = subprocess.run(
        iolite_cmd("build", str(destination)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, (
        f"iolite build failed for {name} (rc={res.returncode}):\n"
        f"stderr:\n{res.stderr}\nstdout:\n{res.stdout}"
    )

    outputs = {}
    for ext in ("html", "css", "js"):
        out_path = tmp_path / f"{name}.{ext}"
        assert out_path.is_file(), f"iolite build did not produce {out_path}"
        outputs[ext] = out_path.read_text(encoding="utf-8")
    return outputs


def outputs_digest(outputs: dict[str, str]) -> str:
    h = hashlib.sha256()
    for ext in ("html", "css", "js"):
        h.update(ext.encode())
        h.update(b"\0")
        h.update(outputs[ext].encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def assert_no_framework_dependency(text: str, *, label: str, name: str) -> None:
    lowered = text.lower()
    for marker in FRAMEWORK_MARKERS:
        assert marker not in lowered, (
            f"{name} {label} contains framework dependency marker {marker!r}:\n{text}"
        )


def test_build_produces_html_css_js_for_each_representative_program(
    tmp_path: Path,
) -> None:
    for name in EXAMPLES:
        outputs = build_example(name, tmp_path)
        for ext in ("html", "css", "js"):
            assert outputs[ext].strip(), (
                f"{name} {ext.upper()} output must not be empty"
            )


def test_html_output_is_plain_runnable_markup(tmp_path: Path) -> None:
    for name in EXAMPLES:
        html = build_example(name, tmp_path)["html"]
        # Plain HTML: handlers are bound in JS, not inline HTML attributes,
        # and there is no framework script tag.
        assert "onclick=" not in html, (
            f"{name} HTML must not leak handlers as inline attributes:\n{html}"
        )
        assert_no_framework_dependency(html, label="HTML", name=name)


def test_css_output_is_plain_css(tmp_path: Path) -> None:
    for name in EXAMPLES:
        css = build_example(name, tmp_path)["css"]
        assert_no_framework_dependency(css, label="CSS", name=name)
        # Plain CSS: at least one rule emitted for styled examples.
        assert "{" in css and "}" in css, f"{name} CSS is not valid CSS:\n{css}"


def test_js_output_is_plain_javascript_without_framework(tmp_path: Path) -> None:
    for name in EXAMPLES:
        js = build_example(name, tmp_path)["js"]
        assert_no_framework_dependency(js, label="JS", name=name)
        # Plain JavaScript: no ES module imports of external packages.
        assert "import " not in js, f"{name} JS must not import packages:\n{js}"
        assert "require(" not in js, f"{name} JS must not require packages:\n{js}"


def test_build_is_deterministic(tmp_path: Path) -> None:
    for name in EXAMPLES:
        first = build_example(name, tmp_path)
        second = build_example(name, tmp_path)
        assert outputs_digest(first) == outputs_digest(
            second
        ), f"{name} build is not deterministic"
