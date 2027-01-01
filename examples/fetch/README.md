# Fetch-and-list benchmark example

Fetch-and-list example for the iolite v0.1.0 benchmark set (see `docs/ROADMAP.md` and `docs/design.md` §9): fetch a list of users and render it, with an empty state.

## Files

- [`fetch.iol`](fetch.iol) — iolite source (the benchmark input).
- [`index.html`](index.html) — hand-written HTML/CSS/JS equivalent for comparison (single-file).

## Reproduce

Build the `.iol` source into HTML/CSS/JS outputs next to the source:

```sh
cargo run -- build examples/fetch/fetch.iol
# or, with an installed/built binary:
iolite build examples/fetch/fetch.iol
```

Token counts (source-size baseline, whitespace-delimited) are recorded in
[`../TOKENS.md`](../TOKENS.md). Regenerate them with:

```sh
python3 examples/count_tokens.py
```
