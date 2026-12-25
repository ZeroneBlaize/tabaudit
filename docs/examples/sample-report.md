## tabaudit WCAG 2.2 Report — **FAIL** (`0/100`)

- **Target:** `docs/examples/broken-demo.html` (`1280x800`, `8` Tab stops)
- **Counts:** Critical `1` · High `5` · Medium `1` · Low `0`

| Severity | Rule | WCAG | Step | Selector | Message |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `CRITICAL` | `WCAG_2411_FOCUS_OBSCURED` | 2.4.11 (Level AA) | #4 | `#obscured-cta` | Focused element `Covered By Sticky Header` is completely obscured (100% covered). |
| `HIGH` | `WCAG_243_POSITIVE_TABINDEX` | 2.4.3 (Level A) | #1 | `#btn-priority` | Positive `tabindex=2` hijacks natural DOM focus sequence. |
| `HIGH` | `WCAG_243_FOCUS_ORDER` | 2.4.3 (Level A) | #4 | `#obscured-cta` | Backward horizontal focus jump in same row: step #3 -> #4 (moved 770px left). |
| `HIGH` | `WCAG_243_FOCUS_ORDER` | 2.4.3 (Level A) | #6 | `#btn-draft` | Backward horizontal focus jump in same row: step #5 -> #6 (moved 136px left). |
| `HIGH` | `WCAG_243_FOCUS_ORDER` | 2.4.3 (Level A) | #7 | `#btn-back` | Backward horizontal focus jump in same row: step #6 -> #7 (moved 161px left). |
| `HIGH` | `WCAG_247_FOCUS_INVISIBLE` | 2.4.7 (Level AA) | #7 | `#btn-back` | Focused control `Back (No Focus Ring)` has no visible focus indicator. |
| `MEDIUM` | `WCAG_258_TARGET_SIZE` | 2.5.8 (Level AA) | #8 | `#btn-tiny` | Interactive target `Close` is 16x16px (below 24x24px minimum). |
