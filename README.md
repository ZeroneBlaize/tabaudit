# tabaudit

![tabaudit — WCAG 2.2 keyboard focus geometry, occlusion & visual tab-order auditor](docs/social-preview.png)

**WCAG 2.2 keyboard focus geometry, occlusion & visual tab-order auditor — Playwright CLI, GitHub Action, SARIF 2.1.0, annotated `tab-path.png` overlay, and interactive browser Playground.**

[Live Interactive Playground](https://zeroneblaize.github.io/tabaudit/) · [Sample Report](docs/examples/sample-report.md) · [Security Policy](SECURITY.md)

---

## Why `tabaudit`?

Static accessibility scanners (`axe-core`, Lighthouse, WAVE, Pa11y) inspect DOM attributes and contrast, but they do not press `Tab` across the rendered page to verify **layout geometry**. Real keyboard regressions regularly slip through CI with a `100/100` Lighthouse score:

- **WCAG 2.4.3 (Focus Order)** — `flex-direction: row-reverse`, CSS `order`, Grid placement, or positive `tabindex` makes focus jump backward across the screen.
- **WCAG 2.4.11 / 2.4.12 (Focus Not Obscured)** — sticky headers, cookie banners, or chat launchers cover the focused button (`elementsFromPoint()` 3×3 interior occlusion sampling).
- **WCAG 2.4.7 (Focus Visible)** — `outline: none` strips keyboard visibility (measured via computed style delta + before/after focused pixel crop comparison).
- **WCAG 2.1.2 (No Keyboard Trap)** — custom modal or widget `keydown` handlers lock `Tab` inside a closed loop.
- **WCAG 2.4.1 (Bypass Blocks / Skip Link)** — checks whether pages with navigation landmarks expose a working Skip-to-Main link in the first two `Tab` stops.
- **WCAG 2.5.8 (Target Size Minimum)** — non-inline interactive controls render smaller than `24×24` CSS px.

---

## Annotated `tab-path.png` Output

Running `tabaudit check` against [`docs/examples/broken-demo.html`](docs/examples/broken-demo.html) produces a numbered focus-sequence overlay showing backward jumps (red dashed arrows), occluded controls (amber boxes), and missing focus rings (red boxes):

![tabaudit annotated focus path overlay](docs/examples/tab-path.png)

---

## Interactive Browser Playground

Try the 100% client-side Playground live at **[https://zeroneblaize.github.io/tabaudit/](https://zeroneblaize.github.io/tabaudit/)** — inspect real `elementsFromPoint()` occlusion, live SVG focus-path arrows, and export JSON or SARIF 2.1.0 reports without leaving the browser.

| Desktop (`1440×900`) | Mobile (`390×844`) |
| :---: | :---: |
| ![tabaudit desktop playground](docs/screenshots/desktop.png) | ![tabaudit mobile playground](docs/screenshots/mobile.png) |

---

## Quick Start (CLI)

```bash
pip install "git+https://github.com/ZeroneBlaize/tabaudit.git"
playwright install chromium

tabaudit check https://staging.example.com \
  --viewport 1440x900 \
  --overlay-out tab-path.png \
  --format sarif \
  --out tabaudit.sarif \
  --fail-on high

# Baseline regression gate (fail CI only on NEW focus regressions)
tabaudit diff baseline.json current.json --format markdown --fail-on high
```

### CLI Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--viewport` | `1440x900` | Headless Chromium viewport dimensions (`WIDTHxHEIGHT`). |
| `--viewports` | none | Comma-separated responsive viewports (e.g. `1440x900,390x844`). |
| `--click` | none | Optional CSS selector clicked before walking `Tab` (e.g. dismiss cookie banner). |
| `--wait-for` | none | Optional CSS selector waited on before starting the audit. |
| `--header` | none | Optional extra HTTP header (`Name: Value`, repeatable) for authenticated staging URLs. |
| `--max-tabs` | `80` | Maximum sequential `Tab` presses before terminating. |
| `--format` | `text` | Report output format: `text`, `json`, `markdown`, or `sarif` (2.1.0). |
| `--out` | stdout | Optional file path to write the formatted report. |
| `--overlay-out` | none | Write annotated full-page `tab-path.png` focus overlay. |
| `--no-pixel-focus` | `false` | Skip before/after focus crop pixel diffs for faster runs. |
| `--fail-on` | `high` | Exit with code `1` at or above `critical`, `high`, `medium`, `low`, or `none`. |

---

## GitHub Action

Drop `tabaudit` into pull-request CI to upload SARIF findings to GitHub Code Scanning and attach the annotated `tab-path.png` visual diff:

```yaml
name: WCAG 2.2 Keyboard Focus Audit
on: [pull_request]

jobs:
  tabaudit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ZeroneBlaize/tabaudit@main
        with:
          target: https://preview.example.com
          viewport: 1440x900
          format: sarif
          output: tabaudit.sarif
          overlay-out: tab-path.png
          fail-on: high
```

---

## Local Development

```bash
# Python CLI & Playwright test suite
pip install -e ".[dev]"
playwright install chromium
ruff check src tests
mypy src
pytest -v

# Interactive Playground PWA
cd playground
npm ci
npm run verify
```

---

## License & Credits

MIT License — see [LICENSE](LICENSE), [CREDITS.md](CREDITS.md), and [SECURITY.md](SECURITY.md).
