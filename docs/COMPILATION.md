# Iolite — Compilation output mapping (`.iol` → HTML + CSS + JS)

This document defines the **file mapping** for a `.iol` source file. A single
`.iol` file maps to three web outputs: **HTML**, **CSS**, and **JavaScript**.
The mapping is determined by source concern.

This mapping specifies that:

- `.iol` structure maps to HTML output.
- `.iol` style maps to CSS output.
- `.iol` state maps to JavaScript output.
- `.iol` handlers map to JavaScript output.

## Output mapping

| `.iol` concern | Maps to (compiles to) | Notes |
| --- | --- | --- |
| Structure (markup/content) | HTML output | Elements, text, attributes, and structural directives render as HTML. |
| Style | CSS output | The `<style>` facet body is emitted as CSS. |
| State | JavaScript output | Script-facet state declarations (for example `state(...)`) are emitted in JavaScript output. |
| Handlers | JavaScript output | Markup event-handler attributes (for example `onclick={...}`) compile to JavaScript event bindings; handler code is not emitted as HTML attributes. |

## Structure → HTML

- Markup elements compile to HTML elements with the same tag name.
- Text content compiles to HTML text.
- String attributes compile to HTML attributes.
- Non-handler expression attributes are preserved on the rendered HTML element.
- Handler attributes (`on...={...}`) are **not** emitted as HTML attributes; they
  are mapped to JavaScript (see Handlers → JavaScript).
- Structural directives compile to HTML comments that preserve the directive:
  - `#if` / `#else` / `/if`
  - `#for` / `/for`
  - `#html ...` (raw HTML directive marker)
- Simple prop interpolations with known default values are rendered into the
  HTML; other interpolations are preserved as `{expr}` text.

### Example

```iol
<h1>{title}
<button class="primary">+1
```

Compiles to HTML (shape):

```html
<h1>Counter</h1>
<button class="primary">+1</button>
```

## Style → CSS

- The `<style>` facet compiles to CSS output.
- The style body is emitted as CSS (verbatim in the current MVP compiler).

### Example

```iol
<style>
  button { padding: .5rem 1rem; }
</style>
```

Compiles to CSS:

```css
  button { padding: .5rem 1rem; }
```

## State → JavaScript

- The `<script>` facet compiles to JavaScript output.
- State declarations written in the script facet (for example
  `let count = state(0)`) are emitted as JavaScript and form the runtime state
  for the compiled output.

### Example

```iol
<script>
  let count = state(0)
</script>
```

Compiles to JavaScript (includes):

```js
  let count = state(0)
```

## Handlers → JavaScript

- Handler attributes in markup (event attributes whose value is an expression,
  such as `onclick={() => count++}`) compile to JavaScript behavior.
- The compiler emits JavaScript event bindings that attach the handler to the
  corresponding rendered element.
- Handler code runs as JavaScript, not as inline HTML event attributes.

### Example

```iol
<button onclick={() => count++}>+1
```

Compiles to JavaScript (shape):

```js
// iol event bindings
document.querySelectorAll("button")[0].addEventListener("click", () => count++);
```

## Combined output

When a `.iol` source contains structure, style, state, and handlers, compilation
produces all three outputs from the same source:

- structure -> `*.html`
- style -> `*.css`
- state + handlers + script logic -> `*.js`

The `iolite` CLI exposes this mapping via `iolite <file.iol>` (JSON with
`html`/`css`/`js` fields) and `iolite compile <file.iol>` (writes `.html`,
`.css`, `.js` files).

## Debug mode (`build --debug`)

The debug mode is opt-in: `iolite build --debug <file.iol>` (alias
`iolite compile --debug <file.iol>`) writes the same three outputs as a
normal build (`<stem>.html`, `<stem>.css`, `<stem>.js` next to the
source) plus two JSON debug artifacts next to the source:

- `<stem>.ast.json` — the parsed AST as a deterministic JSON document
  (module imports, props, markup nodes, style/script facets, with source
  spans).
- `<stem>.map.json` — a versioned mapping document with the output file
  mapping, and one entry per source construct (`kind`, source span, and
  target output; `null` for constructs with no output of their own,
  such as imports).

Without `--debug`, no debug artifacts are written and the normal build
outputs are byte-identical to a non-debug build.
