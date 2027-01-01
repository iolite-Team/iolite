# Form benchmark example

Minimal contact-form example for the iolite v0.1.0 benchmark set (see `docs/ROADMAP.md`).

## Files

- [`form.iol`](form.iol) — iolite source (the benchmark input).
- [`index.html`](index.html) — hand-written HTML/CSS/JS equivalent for comparison (single-file).
- [`form.html`](form.html), [`form.css`](form.css), [`form.js`](form.js) — generated outputs produced by `iolite build`.

## Reproduce

Build the `.iol` source into HTML/CSS/JS outputs next to the source:

```sh
cargo run -- build examples/form/form.iol
# or, with an installed/built binary:
iolite build examples/form/form.iol
```

Token counts (source-size baseline, whitespace-delimited) are recorded in
[`../TOKENS.md`](../TOKENS.md). Regenerate them with:

```sh
python3 examples/count_tokens.py
```
