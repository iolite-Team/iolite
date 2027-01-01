# Iolite

**One tiny source. Three outputs: HTML + CSS + JS.**

Iolite is a programming language designed for AI agents first. It aims to
say the same thing as hand-written HTML, CSS, and JavaScript in far fewer
characters and tokens — with no boilerplate, no imports, no file skeletons,
and no syntax the reader has to decode. A transpiler turns one `.iol` file
into the three files a browser needs.

> **Status: Phase 0 — design only, grammar sketch frozen.** There is no
> compiler yet. This repository holds the language's name, principles,
> draft spec, and the grammar sketch frozen at v0.1.0 in
> [docs/GRAMMAR.md](docs/GRAMMAR.md) — stable enough for the Phase 1
> lexer/parser to implement against. Semantics and output shape are
> still draft, and nothing here runs yet.

## Why "Iolite"?

Iolite is a dichroic mineral: a single crystal that shows different colours
depending on the angle you view it from. That is the whole idea of the
language in one stone — **one source, viewed from three angles, produces
three outputs**: structure becomes HTML, style becomes CSS, behaviour
becomes JS.

## The idea

AI agents write most new code now, and they pay for every token. HTML, CSS,
and JS each repeat themselves: tags open and close, selectors restate class
names, entry points and imports frame every file. Iolite removes that
duplication at the language level:

- **No boilerplate** — no doctype, no `<head>`, no script tags, no import
  ceremony. The transpiler emits all of it.
- **One file** — structure, style, and behaviour live together, so nothing
  is said twice and no tokens are spent keeping three files in sync.
- **Fewest characters that still read clearly** — short keywords and
  symbols where they are unambiguous, full words where brevity would force
  the reader (human or agent) to guess.
- **One way to write it** — a canonical formatter, so agents never spend
  tokens deciding between equivalent spellings, and diffs stay tiny.

The full design constraints are in [docs/SPEC.md](docs/SPEC.md), and the
build order is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Frozen grammar sketch (v0.1.0 — see docs/GRAMMAR.md)

```iolite
props title = "Counter"

<h1>{title}
<p>Count: {count}
<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<style>
  button { padding: .5rem 1rem; border-radius: .5rem; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = `${title}: ${count}` })
</script>
```

The same app in separate HTML, CSS, and JS files repeats the element names,
the wiring, and the scaffolding several times over. Iolite states each fact
once.

## For agents

- Read [docs/GRAMMAR.md](docs/GRAMMAR.md) for the frozen v0.1.0 syntax,
  [docs/SPEC.md](docs/SPEC.md) for the principles behind it, and
  [docs/COMPILATION.md](docs/COMPILATION.md) for the `.iol` file mapping to
  HTML, CSS, and JS outputs — all kept short enough to fit in a context window
  whole.
- Trust the formatter's shape over your habits: prefer the shortest form
  that a human could still read at a glance.
- Never emit boilerplate "for safety" — if the spec says the transpiler
  generates it, don't write it.
- Follow [CONTRIBUTING.md](CONTRIBUTING.md): issue → branch → PR against
  `development`, commits reference the issue ID.

## Autonomous agent loop

The [agentic loop](https://github.com/iolite-Team/agentic-loop) works
this repo's issues end-to-end: it syncs every org repo, assigns itself
an issue, adds it to the next milestone, codes it with rotating
OpenCode/Kilo providers, writes and runs tests, opens a PR, answers
review feedback, and merges under the gate in its README. Language
work (lexer, parser, transpiler) arrives as issues here and the loop
picks it up like any other repo — see `docs/ROADMAP.md` for the phases
it will be building toward.

## Editor support

Editor/language support for `.iol` files lives in [`editors/`](editors/):

- `editors/iolite.tmLanguage.json` — TextMate grammar (scope `source.iolite`) covering the v0.1.0 lexical rules from `docs/GRAMMAR.md`.
- `editors/language-configuration.json` — comment/bracket configuration.
- `editors/package.json` — a VS Code extension manifest that maps the `.iol` extension to the `iolite` language and this grammar.

To use it in VS Code, load the `editors/` directory as a local extension (for example: run `code --extensionDevelopmentPath=/path/to/iolite/editors`, or symlink/copy `editors/` into your VS Code extensions folder) and open any `.iol` file. VS Code will apply the Iolite grammar for syntax highlighting. No marketplace package is published.

## Repository layout

```
README.md          this file
CONTRIBUTING.md    roles, branch/commit/PR rules, agent workflow
CODEOWNERS         maintainers auto-review every PR
.github/           PR + issue templates (blank issues disabled)
docs/COMPILATION.md .iol file mapping to HTML, CSS, and JS outputs
docs/GRAMMAR.md    frozen v0.1.0 grammar sketch (syntax to implement against)
docs/SPEC.md       principles, targets, open design questions
docs/ROADMAP.md    phases from spec to transpiler
editors/           TextMate grammar, VS Code language manifest, and .iol fixtures
LICENSE            MIT
```

No source code exists yet, by design: the spec comes first, so the
transpiler implements a language instead of inventing one as it goes.
The grammar sketch is now frozen (GRAMMAR.md v0.1.0); the lexer/parser
is the next roadmap phase.

## License

MIT — see [LICENSE](LICENSE).
