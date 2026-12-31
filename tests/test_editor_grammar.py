"""Acceptance tests for the .iol editor TextMate grammar (issue #29).

Deliverable: a TextMate grammar (JSON) under editors/ covering the v0.1.0
lexical surface from docs/GRAMMAR.md §2, plus a sample fixture and this
lightweight scope check.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAMMAR_PATH = REPO_ROOT / "editors" / "iolite.tmLanguage.json"
FIXTURE_PATH = REPO_ROOT / "editors" / "fixtures" / "sample.iol"
README_PATH = REPO_ROOT / "README.md"


# --- minimal TextMate-style tokenizer (just enough for this grammar) ---

def _compile(pattern: str) -> re.Pattern[str]:
    # TextMate patterns are Oniguruma-flavoured; the subset we use is
    # compatible with Python re. MULTILINE makes ^/$ line-anchored.
    try:
        return re.compile(pattern, re.MULTILINE)
    except re.error:
        # Fall back to a never-matching regex so one odd pattern doesn't crash.
        return re.compile(r"(?!)")


def _rule(grammar: dict, rule: dict) -> dict:
    if "include" in rule:
        name = rule["include"]
        if name.startswith("#"):
            return grammar["repository"][name[1:]]
        if name == "$self":
            return {"patterns": grammar.get("patterns", [])}
        raise KeyError(f"unsupported include: {name}")
    return rule


def _match_first(grammar: dict, rules: list[dict], text: str, pos: int):
    best = None
    for rule in rules:
        r = _rule(grammar, rule)
        m = _match_rule_begin(grammar, r, text, pos)
        if m is None:
            continue
        if best is None or m["start"] < best["start"] or (
            m["start"] == best["start"] and not best.get("_is_end") and False
        ):
            best = m
        # leftmost wins; tie keeps first (TextMate rule order) unless earlier is end
        if best["start"] == pos:
            break
    return best


def _match_rule_begin(grammar: dict, rule: dict, text: str, pos: int):
    if "match" in rule:
        rx = _compile(rule["match"])
        m = rx.search(text, pos)
        if not m:
            return None
        if m.end() == m.start() and rule.get("name") is None and "captures" not in rule:
            # avoid some zero-width loops on bare rules
            pass
        return {
            "kind": "match",
            "rule": rule,
            "start": m.start(),
            "end": m.end(),
            "m": m,
        }
    if "begin" in rule:
        rx = _compile(rule["begin"])
        m = rx.search(text, pos)
        if not m:
            return None
        return {
            "kind": "begin",
            "rule": rule,
            "start": m.start(),
            "end": m.end(),
            "m": m,
        }
    if "patterns" in rule:
        return _match_first(grammar, rule["patterns"], text, pos)
    return None


def _push_scopes(scopes: list[str], name: str | None):
    if name:
        scopes.append(name)


def _pop_scopes(scopes: list[str], name: str | None):
    if name and scopes and scopes[-1] == name:
        scopes.pop()
    elif name:
        # defensive: remove last matching occurrence
        for i in range(len(scopes) - 1, -1, -1):
            if scopes[i] == name:
                scopes.pop(i)
                break


def _capture_tokens(tokens: list[dict], line_num: int, line: str, m: re.Match[str], captures: dict, base_scopes: list[str]):
    # record capture scopes as tokens for assertion purposes (approximate but useful)
    for gname, cap in captures.items():
        if gname == "0":
            continue
        try:
            gi = int(gname)
        except ValueError:
            continue
        if gi > len(m.groups()):
            continue
        s, e = m.start(gi), m.end(gi)
        if s < 0 or e < s:
            continue
        name = cap.get("name")
        if name and e > s:
            tokens.append(
                {
                    "line": line_num,
                    "start": s,
                    "end": e,
                    "text": line[s:e] if 0 <= s < len(line) and e <= len(line) else text_slice(m.string, s, e),
                    "scopes": base_scopes + [name],
                }
            )


def text_slice(s: str, start: int, end: int) -> str:
    return s[max(0, start):max(0, end)]


def tokenize(grammar: dict, source: str) -> list[dict]:
    tokens: list[dict] = []
    # We tokenize line-oriented for easier assertions while still respecting
    # multi-line begin/end (style/script facets).
    stack: list[dict] = []  # each: {rule, end_rx, end_captures, name, contentName}
    base_scopes = [grammar["scopeName"]]

    def active_patterns():
        if stack:
            rule = stack[-1]["rule"]
            pats = list(rule.get("patterns", []))
            # end is handled specially
            return pats, stack[-1]
        return list(grammar.get("patterns", [])), None

    pos = 0
    line_num = 0
    # iterate by lines but keep absolute pos
    lines = source.splitlines(keepends=True)
    for line_num, line in enumerate(lines, start=1):
        i = 0
        while i < len(line):
            abs_pos = pos + i
            pats, ctx = active_patterns()

            end_match = None
            if ctx is not None:
                end_rx = ctx["end_rx"]
                end_match = end_rx.search(line, i)

            best = _match_first(grammar, pats, line, i)

            # choose end vs pattern: end wins on tie at same position
            if end_match is not None and (best is None or end_match.start() < best["start"] or end_match.start() == best["start"]):
                # emit end token
                m = end_match
                scopes = base_scopes + [f["name"] for f in stack if f.get("name")] + [f["contentName"] for f in stack if f.get("contentName")]
                if m.end() > m.start():
                    tok = {
                        "line": line_num,
                        "start": m.start(),
                        "end": m.end(),
                        "text": line[m.start():m.end()],
                        "scopes": scopes + ([ctx["rule"].get("name")] if ctx["rule"].get("name") and not ctx.get("name_pushed_separately") else []),
                    }
                    # apply endCaptures
                    caps = ctx["rule"].get("endCaptures") or ctx["rule"].get("captures") or {}
                    for gname, cap in caps.items():
                        try:
                            gi = int(gname)
                        except ValueError:
                            continue
                        if gi == 0:
                            name = cap.get("name")
                            if name:
                                tok["scopes"] = scopes + [name]
                        else:
                            if gi <= len(m.groups()) and m.start(gi) >= 0:
                                name = cap.get("name")
                                if name:
                                    tokens.append({
                                        "line": line_num,
                                        "start": m.start(gi),
                                        "end": m.end(gi),
                                        "text": line[m.start(gi):m.end(gi)],
                                        "scopes": scopes + [name],
                                    })
                    # also record whole-end token
                    name0 = (caps.get("0") or {}).get("name")
                    if name0:
                        tokens.append({
                            "line": line_num,
                            "start": m.start(),
                            "end": m.end(),
                            "text": line[m.start():m.end()],
                            "scopes": scopes + [name0],
                        })
                    elif ctx["rule"].get("name"):
                        tokens.append({
                            "line": line_num,
                            "start": m.start(),
                            "end": m.end(),
                            "text": line[m.start():m.end()],
                            "scopes": scopes + [ctx["rule"]["name"]],
                        })
                i = m.end() if m.end() > m.start() else m.start() + 1
                stack.pop()
                continue

            if best is None:
                # no match; emit plain char scope
                i += 1
                continue

            rule = best["rule"]
            m = best["m"]
            scopes = base_scopes + [f["name"] for f in stack if f.get("name")] + [f["contentName"] for f in stack if f.get("contentName")]
            if best["kind"] == "match":
                caps = rule.get("captures") or {}
                name0 = (caps.get("0") or {}).get("name") or rule.get("name")
                if name0:
                    tokens.append({
                        "line": line_num,
                        "start": m.start(),
                        "end": m.end(),
                        "text": line[m.start():m.end()],
                        "scopes": scopes + [name0],
                    })
                # non-zero captures
                for gname, cap in caps.items():
                    if gname == "0":
                        continue
                    try:
                        gi = int(gname)
                    except ValueError:
                        continue
                    if gi <= len(m.groups()) and m.start(gi) >= 0 and m.end(gi) > m.start(gi):
                        cap_name = cap.get("name")
                        if cap_name:
                            tokens.append({
                                "line": line_num,
                                "start": m.start(gi),
                                "end": m.end(gi),
                                "text": line[m.start(gi):m.end(gi)],
                                "scopes": (scopes + [name0] if name0 else scopes) + [cap_name],
                            })
                i = m.end() if m.end() > m.start() else m.start() + 1
            else:
                # begin/end
                caps = rule.get("beginCaptures") or rule.get("captures") or {}
                name0 = (caps.get("0") or {}).get("name")
                begin_scopes = scopes + ([rule["name"]] if rule.get("name") else [])
                if name0:
                    tokens.append({
                        "line": line_num,
                        "start": m.start(),
                        "end": m.end(),
                        "text": line[m.start():m.end()],
                        "scopes": begin_scopes + [name0],
                    })
                elif rule.get("name"):
                    tokens.append({
                        "line": line_num,
                        "start": m.start(),
                        "end": m.end(),
                        "text": line[m.start():m.end()],
                        "scopes": begin_scopes,
                    })
                for gname, cap in caps.items():
                    if gname == "0":
                        continue
                    try:
                        gi = int(gname)
                    except ValueError:
                        continue
                    if gi <= len(m.groups()) and m.start(gi) >= 0 and m.end(gi) > m.start(gi):
                        cap_name = cap.get("name")
                        if cap_name:
                            tokens.append({
                                "line": line_num,
                                "start": m.start(gi),
                                "end": m.end(gi),
                                "text": line[m.start(gi):m.end(gi)],
                                "scopes": begin_scopes + [cap_name],
                            })
                stack.append({
                    "rule": rule,
                    "end_rx": _compile(rule["end"]),
                    "name": rule.get("name"),
                    "contentName": rule.get("contentName"),
                })
                # zero-width begin: don't advance, let inner patterns consume
                i = m.end() if m.end() > m.start() else i

        pos += len(line)

    return tokens


def has_token(tokens: list[dict], *, text: str | None = None, scope: str, line: int | None = None, text_contains: str | None = None) -> bool:
    for t in tokens:
        if line is not None and t["line"] != line:
            continue
        if text is not None and t["text"] != text:
            continue
        if text_contains is not None and text_contains not in t["text"]:
            continue
        if any(s == scope or s.endswith(scope) or scope in s for s in t["scopes"]):
            return True
    return False


def tokens_on_line(tokens: list[dict], line: int) -> list[dict]:
    return [t for t in tokens if t["line"] == line]


class EditorGrammarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.grammar = json.loads(GRAMMAR_PATH.read_text(encoding="utf-8"))
        cls.fixture = FIXTURE_PATH.read_text(encoding="utf-8")
        cls.tokens = tokenize(cls.grammar, cls.fixture)

    def test_grammar_is_valid_json_with_required_shape(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), "editors/iolite.tmLanguage.json must exist")
        self.assertEqual(self.grammar["scopeName"], "source.iolite")
        self.assertEqual(self.grammar["name"], "Iolite")
        self.assertIn("iol", self.grammar.get("fileTypes", []))
        self.assertIsInstance(self.grammar.get("patterns"), list)
        self.assertIsInstance(self.grammar.get("repository"), dict)

    def test_grammar_declares_no_v010_absent_syntax(self) -> None:
        # The grammar must not invent syntax that does not exist in v0.1.0.
        serialized = json.dumps(self.grammar)
        for banned in ("#else if", "entity.name.tag.closing", "meta.tag.self-closing"):
            self.assertNotIn(banned, serialized)

    def test_fixture_exists_and_covers_required_constructs(self) -> None:
        self.assertTrue(FIXTURE_PATH.is_file())
        for needle in (
            "<style>",
            "<script>",
            "props ",
            "// markup starts here",
            "#if ",
            "#else",
            "#for ",
            "#html ",
            "{...props}",
            'slot="label"',
            "state(0)",
            "0.5rem",
            "/* block comment */",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.fixture)

    def test_fixture_has_no_out_of_scope_syntax(self) -> None:
        # No v0.1.0-excluded syntax in the fixture.
        self.assertNotIn("/>", self.fixture)
        self.assertNotIn("#else if", self.fixture)
        self.assertNotIn('app "', self.fixture)

    def test_scopes_style_facet_tag_and_raw_css(self) -> None:
        self.assertTrue(has_token(self.tokens, text="style", scope="entity.name.tag.facet.style.iolite"))
        self.assertTrue(has_token(self.tokens, text="<", scope="punctuation.definition.tag.begin.iolite"))
        # raw CSS content should be scoped as embedded CSS
        self.assertTrue(has_token(self.tokens, scope="source.css.embedded.iolite"))
        self.assertTrue(has_token(self.tokens, scope="support.type.property-name.css.iolite", text="padding"))
        self.assertTrue(any("comment.block.css.iolite" in s for t in self.tokens for s in t["scopes"]))

    def test_scopes_script_facet_tag_and_raw_js(self) -> None:
        self.assertTrue(has_token(self.tokens, text="script", scope="entity.name.tag.facet.script.iolite"))
        self.assertTrue(has_token(self.tokens, scope="source.js.embedded.iolite"))
        self.assertTrue(has_token(self.tokens, text="state", scope="storage.type.js.iolite"))
        self.assertTrue(has_token(self.tokens, text="derived", scope="storage.type.js.iolite"))
        self.assertTrue(has_token(self.tokens, text="ref", scope="storage.type.js.iolite"))
        self.assertTrue(has_token(self.tokens, text="effect", scope="storage.type.js.iolite"))
        self.assertTrue(has_token(self.tokens, scope="comment.line.double-slash.js.iolite", text_contains="counter state"))
        self.assertTrue(any("comment.block.js.iolite" in s for t in self.tokens for s in t["scopes"]))

    def test_scopes_markup_tags(self) -> None:
        self.assertTrue(has_token(self.tokens, text="h1", scope="entity.name.tag.html.iolite"))
        self.assertTrue(has_token(self.tokens, text="button", scope="entity.name.tag.html.iolite"))
        self.assertTrue(has_token(self.tokens, text="TodoItem", scope="entity.name.tag.component.iolite"))

    def test_scopes_attributes_and_values(self) -> None:
        self.assertTrue(has_token(self.tokens, text="class", scope="entity.other.attribute-name.iolite"))
        self.assertTrue(has_token(self.tokens, text="onclick", scope="entity.other.attribute-name.iolite"))
        self.assertTrue(has_token(self.tokens, text="data-id", scope="entity.other.attribute-name.iolite"))
        self.assertTrue(has_token(self.tokens, text="slot", scope="entity.other.attribute-name.iolite"))
        self.assertTrue(has_token(self.tokens, text="disabled", scope="entity.other.attribute-name.iolite"))
        # attribute string values
        self.assertTrue(has_token(self.tokens, scope="string.quoted.double.iolite"))
        self.assertTrue(has_token(self.tokens, scope="string.quoted.single.iolite"))

    def test_scopes_props_declaration(self) -> None:
        self.assertTrue(has_token(self.tokens, text="props", scope="keyword.declaration.props.iolite"))
        self.assertTrue(has_token(self.tokens, scope="meta.props.iolite"))
        # prop names/values
        self.assertTrue(has_token(self.tokens, text="title", scope="variable.other.prop.iolite"))
        self.assertTrue(has_token(self.tokens, text="=", scope="keyword.operator.assignment.iolite"))

    def test_scopes_strings_numbers_comments(self) -> None:
        self.assertTrue(has_token(self.tokens, scope="string.quoted.double.iolite"))
        self.assertTrue(has_token(self.tokens, scope="string.quoted.single.iolite"))
        self.assertTrue(has_token(self.tokens, text="0", scope="constant.numeric.iolite"))
        self.assertTrue(has_token(self.tokens, text="42", scope="constant.numeric.iolite"))
        self.assertTrue(has_token(self.tokens, text="1", scope="constant.numeric.iolite"))
        # markup line comment
        self.assertTrue(
            has_token(self.tokens, scope="comment.line.double-slash.iolite", text_contains="markup starts here")
        )

    def test_scopes_directives_and_interpolation(self) -> None:
        self.assertTrue(has_token(self.tokens, text="#if", scope="keyword.control.directive.iolite"))
        self.assertTrue(has_token(self.tokens, text="#else", scope="keyword.control.directive.iolite"))
        self.assertTrue(has_token(self.tokens, text="#for", scope="keyword.control.directive.iolite"))
        self.assertTrue(has_token(self.tokens, text="#html", scope="keyword.control.directive.iolite"))
        # Interpolations/embedded expressions appear as {expr} in markup.
        self.assertTrue(
            has_token(self.tokens, scope="meta.interpolation.iolite")
            or has_token(self.tokens, scope="meta.embedded.expression.iolite")
        )
        self.assertTrue(
            has_token(self.tokens, scope="punctuation.section.interpolation.begin.iolite", text="{")
            or has_token(self.tokens, scope="punctuation.section.embedded.begin.iolite", text="{")
        )

    def test_scopes_imports(self) -> None:
        self.assertTrue(has_token(self.tokens, text="import", scope="keyword.control.import.iolite"))
        self.assertTrue(has_token(self.tokens, text="from", scope="keyword.control.import.iolite"))
        self.assertTrue(has_token(self.tokens, scope="meta.import.iolite"))


class ReadmeEditorNoteTests(unittest.TestCase):
    def test_readme_mentions_editor_grammar(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8")
        lower = readme.lower()
        self.assertIn("editors/iolite.tmlanguage.json", lower)
        # install note for VS Code
        self.assertIn("vs code", lower)
        self.assertIn("textmate", lower)


if __name__ == "__main__":
    unittest.main()
