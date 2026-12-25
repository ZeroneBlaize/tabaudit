from __future__ import annotations

import json
from pathlib import Path

from tabaudit.cli import main
from tabaudit.geometry import analyze_tab_stops
from tabaudit.models import Rect, TabStop
from tabaudit.runner import audit_url

_CLEAN_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <style>
    body { margin: 40px; font-family: system-ui; }
    .row { display: flex; gap: 16px; margin-bottom: 20px; }
    button { padding: 10px 18px; min-height: 36px; border: 1px solid #333; background: #fff; }
    button:focus-visible { outline: 3px solid #2563eb; outline-offset: 2px; }
  </style>
</head>
<body>
  <div class="row">
    <button id="b1">First</button>
    <button id="b2">Second</button>
    <button id="b3">Third</button>
  </div>
  <div class="row">
    <button id="b4">Fourth</button>
    <button id="b5">Fifth</button>
  </div>
</body>
</html>
"""

_TRAP_HTML = """<!doctype html>
<html lang="en">
<head><meta charset="UTF-8" /></head>
<body>
  <button id="entry">Entry</button>
  <button id="trapped">Trapped Modal Button</button>
  <button id="after">Unreachable</button>
  <script>
    const el = document.getElementById('trapped');
    el.addEventListener('keydown', (e) => {
      if (e.key === 'Tab') { e.preventDefault(); el.focus(); }
    });
  </script>
</body>
</html>
"""


def test_geometry_detects_backward_row_jump_and_allows_clean_ltr() -> None:
    bad_stops = [
        TabStop(
            1, "#right", "button", "Confirm",
            Rect(300, 100, 100, 40), Rect(300, 100, 100, 40), parent_flex_dir="row-reverse",
        ),
        TabStop(
            2, "#left", "button", "Cancel",
            Rect(100, 100, 100, 40), Rect(100, 100, 100, 40), parent_flex_dir="row-reverse",
        ),
    ]
    rep = analyze_tab_stops(bad_stops, target="inline", viewport="1280x800")
    assert any(f.rule_id == "WCAG_243_FOCUS_ORDER" for f in rep.findings)
    assert rep.verdict == "FAIL"

    good_stops = [
        TabStop(1, "#left", "button", "Cancel", Rect(100, 100, 100, 40), Rect(100, 100, 100, 40)),
        TabStop(2, "#right", "button", "Confirm", Rect(300, 100, 100, 40), Rect(300, 100, 100, 40)),
    ]
    clean = analyze_tab_stops(good_stops, target="inline", viewport="1280x800")
    assert clean.findings == []
    assert clean.verdict == "PASS"


def test_playwright_catches_all_wcag22_defects_and_renders_overlay(tmp_path: Path) -> None:
    broken_html = Path(__file__).resolve().parents[1] / "docs" / "examples" / "broken-demo.html"
    overlay_png = tmp_path / "tab-path.png"
    sarif_file = tmp_path / "report.sarif"

    rc = main(
        [
            "check",
            str(broken_html),
            "--viewport",
            "1280x800",
            "--format",
            "sarif",
            "--out",
            str(sarif_file),
            "--overlay-out",
            str(overlay_png),
            "--fail-on",
            "high",
        ]
    )
    assert rc == 1
    assert overlay_png.is_file() and overlay_png.stat().st_size > 10_000

    sarif = json.loads(sarif_file.read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    rule_ids = {r["ruleId"] for r in sarif["runs"][0]["results"]}
    assert "WCAG_243_FOCUS_ORDER" in rule_ids
    assert "WCAG_243_POSITIVE_TABINDEX" in rule_ids
    assert "WCAG_2411_FOCUS_OBSCURED" in rule_ids
    assert "WCAG_247_FOCUS_INVISIBLE" in rule_ids
    assert "WCAG_258_TARGET_SIZE" in rule_ids


def test_playwright_clean_page_passes_with_score_100(tmp_path: Path) -> None:
    clean_file = tmp_path / "clean.html"
    clean_file.write_text(_CLEAN_HTML, encoding="utf-8")
    report = audit_url(str(clean_file), width=1280, height=800)
    assert report.verdict == "PASS"
    assert report.score == 100
    assert len(report.stops) == 5
    assert report.findings == []


def test_playwright_detects_keyboard_trap(tmp_path: Path) -> None:
    trap_file = tmp_path / "trap.html"
    trap_file.write_text(_TRAP_HTML, encoding="utf-8")
    report = audit_url(str(trap_file), width=1280, height=800, max_tabs=12, check_pixel_focus=False)
    assert report.trap_detected is True
    assert any(f.rule_id == "WCAG_212_KEYBOARD_TRAP" for f in report.findings)


def test_p0_multi_viewport_skip_link_and_pre_click(tmp_path: Path) -> None:
    html = """<!doctype html><html lang="en"><body>
      <div id="cookie-banner" style="position:fixed;inset:0;background:rgba(0,0,0,0.8);z-index:99;">
        <button id="dismiss-cookie" onclick="this.parentElement.remove()">Accept</button>
      </div>
      <header><nav>
        <a href="/a">A</a><a href="/b">B</a><a href="/c">C</a>
      </nav></header>
      <main>
        <button id="m1">One</button><button id="m2">Two</button><button id="m3">Three</button>
      </main>
    </body></html>"""
    page_file = tmp_path / "multi.html"
    page_file.write_text(html, encoding="utf-8")
    out_json = tmp_path / "multi.json"
    out_png = tmp_path / "path.png"

    rc = main(
        [
            "check",
            str(page_file),
            "--viewports",
            "1280x800,390x844",
            "--click",
            "#dismiss-cookie",
            "--format",
            "json",
            "--out",
            str(out_json),
            "--overlay-out",
            str(out_png),
            "--no-pixel-focus",
            "--fail-on",
            "none",
        ]
    )
    assert rc == 0
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(data) == 2
    assert any(f["rule_id"] == "WCAG_241_MISSING_SKIP_LINK" for f in data[0]["findings"])
    assert (tmp_path / "path-1280x800.png").is_file()
    assert (tmp_path / "path-390x844.png").is_file()


def test_p1_baseline_diff_fails_only_on_new_regressions(tmp_path: Path) -> None:
    base_json = tmp_path / "baseline.json"
    curr_same = tmp_path / "curr_same.json"
    curr_reg = tmp_path / "curr_reg.json"
    diff_out = tmp_path / "diff.json"

    base_payload = {
        "viewport": "1440x900",
        "findings": [
            {
                "rule_id": "WCAG_243_FOCUS_ORDER",
                "wcag": "2.4.3 (Level A)",
                "severity": "high",
                "selector": "#legacy-btn",
                "message": "Pre-existing jump",
            }
        ],
    }
    reg_payload = {
        "viewport": "1440x900",
        "findings": [
            *base_payload["findings"],
            {
                "rule_id": "WCAG_2411_FOCUS_OBSCURED",
                "wcag": "2.4.11 (Level AA)",
                "severity": "critical",
                "selector": "#new-cta",
                "message": "Newly obscured by sticky header",
            },
        ],
    }
    base_json.write_text(json.dumps(base_payload), encoding="utf-8")
    curr_same.write_text(json.dumps(base_payload), encoding="utf-8")
    curr_reg.write_text(json.dumps(reg_payload), encoding="utf-8")

    # Identical pre-existing debt -> PASS (exit 0)
    assert main(["diff", str(base_json), str(curr_same), "--fail-on", "high"]) == 0

    # New regression introduced -> FAIL (exit 1)
    rc = main(["diff", str(base_json), str(curr_reg), "--format", "json", "--out", str(diff_out), "--fail-on", "high"])
    assert rc == 1
    parsed = json.loads(diff_out.read_text(encoding="utf-8"))
    assert parsed["verdict"] == "FAIL"
    assert parsed["counts"]["new_regressions"] == 1
    assert parsed["counts"]["pre_existing"] == 1
    assert parsed["new_regressions"][0]["selector"] == "#new-cta"
