from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from PIL import Image
from playwright.sync_api import Page, sync_playwright

from tabaudit.geometry import analyze_tab_stops
from tabaudit.models import AuditReport, Rect, TabStop
from tabaudit.overlay import render_tab_path_overlay

_PROBE_ACTIVE_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return null;
  const r = el.getBoundingClientRect();
  if (r.width === 0 && r.height === 0) return null;

  const cs = window.getComputedStyle(el);
  const parentCs = el.parentElement ? window.getComputedStyle(el.parentElement) : null;

  // Build concise unique CSS selector
  const makeSel = (node) => {
    if (node.id) return '#' + CSS.escape(node.id);
    const tag = node.tagName.toLowerCase();
    const cls = typeof node.className === 'string'
      ? node.className.trim().split(/\\s+/).filter(Boolean).slice(0, 2).map(c => '.' + CSS.escape(c)).join('')
      : '';
    if (cls) return tag + cls;
    const parent = node.parentElement;
    if (!parent) return tag;
    const sibs = Array.from(parent.children).filter(c => c.tagName === node.tagName);
    const idx = sibs.indexOf(node);
    return sibs.length > 1 ? `${tag}:nth-of-type(${idx + 1})` : tag;
  };

  // Sample 3x3 interior grid via elementsFromPoint() to quantify sticky/overlay occlusion
  const insetX = Math.min(4, r.width * 0.2);
  const insetY = Math.min(4, r.height * 0.2);
  let samples = 0;
  let occluded = 0;
  let blockerSel = '';
  for (const fx of [0.15, 0.5, 0.85]) {
    for (const fy of [0.15, 0.5, 0.85]) {
      const px = r.left + insetX + (r.width - insetX * 2) * fx;
      const py = r.top + insetY + (r.height - insetY * 2) * fy;
      if (px < 0 || py < 0 || px >= window.innerWidth || py >= window.innerHeight) continue;
      samples++;
      const stack = document.elementsFromPoint(px, py);
      if (stack.length > 0) {
        const top = stack[0];
        const isSelfOrChild = top === el || el.contains(top) || top.contains(el);
        if (!isSelfOrChild) {
          occluded++;
          if (!blockerSel) blockerSel = makeSel(top);
        }
      }
    }
  }

  const label = (
    el.getAttribute('aria-label') ||
    el.textContent ||
    el.getAttribute('placeholder') ||
    el.getAttribute('title') ||
    ''
  ).replace(/\\s+/g, ' ').trim().slice(0, 48);

  const tabAttr = el.getAttribute('tabindex');
  const styleSig = [
    cs.outlineStyle, cs.outlineWidth, cs.outlineColor,
    cs.boxShadow, cs.borderColor, cs.backgroundColor,
  ].join('|');

  return {
    selector: makeSel(el),
    tag: el.tagName.toLowerCase(),
    label,
    rect: { x: r.left, y: r.top, width: r.width, height: r.height },
    page_rect: { x: r.left + window.scrollX, y: r.top + window.scrollY, width: r.width, height: r.height },
    tabindex: tabAttr !== null ? parseInt(tabAttr, 10) : null,
    css_order: cs.order || '0',
    parent_flex_dir: parentCs ? (parentCs.flexDirection || '') : '',
    is_inline: cs.display === 'inline',
    occluded_ratio: samples > 0 ? occluded / samples : 0,
    occluded_by: blockerSel,
    style_sig: styleSig,
    href: el.getAttribute('href') || '',
  };
}"""

_BLUR_STYLE_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return '';
  el.blur();
  const cs = window.getComputedStyle(el);
  const sig = [
    cs.outlineStyle, cs.outlineWidth, cs.outlineColor,
    cs.boxShadow, cs.borderColor, cs.backgroundColor,
  ].join('|');
  el.focus({ preventScroll: true });
  return sig;
}"""


def _normalize_target_url(target: str) -> str:
    parsed = urlparse(target)
    if parsed.scheme in {"http", "https", "file"}:
        return target
    path = Path(target).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Target file or URL not found: {target}")
    return path.as_uri()


def _pixel_delta_ratio(a_png: bytes, b_png: bytes) -> float:
    with Image.open(io.BytesIO(a_png)) as ia, Image.open(io.BytesIO(b_png)) as ib:
        ra = ia.convert("RGB")
        rb = ib.convert("RGB")
        if ra.size != rb.size:
            return 1.0
        ba = ra.tobytes()
        bb = rb.tobytes()
        total = len(ba) // 3
        if total == 0:
            return 0.0
        changed = 0
        for i in range(0, len(ba), 3):
            if abs(ba[i] - bb[i]) + abs(ba[i + 1] - bb[i + 1]) + abs(ba[i + 2] - bb[i + 2]) > 24:
                changed += 1
        return changed / total


def _capture_focus_delta(page: Page, rect: dict[str, float]) -> float | None:
    vw = page.viewport_size["width"] if page.viewport_size else 1440
    vh = page.viewport_size["height"] if page.viewport_size else 900
    pad = 6.0
    x = max(0.0, rect["x"] - pad)
    y = max(0.0, rect["y"] - pad)
    w = min(vw - x, rect["width"] + pad * 2)
    h = min(vh - y, rect["height"] + pad * 2)
    if w < 4 or h < 4:
        return None
    try:
        focused_png = page.screenshot(clip={"x": x, "y": y, "width": w, "height": h})
        page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
        unfocused_png = page.screenshot(clip={"x": x, "y": y, "width": w, "height": h})
        return _pixel_delta_ratio(focused_png, unfocused_png)
    except Exception:
        return None


def audit_url(
    target: str,
    *,
    width: int = 1440,
    height: int = 900,
    max_tabs: int = 80,
    overlay_out: Path | None = None,
    check_pixel_focus: bool = True,
    extra_headers: dict[str, str] | None = None,
    click_selector: str | None = None,
    wait_for_selector: str | None = None,
) -> AuditReport:
    url = _normalize_target_url(target)
    stops: list[TabStop] = []
    seen_order: list[str] = []
    trap_selector: str | None = None
    trap_step: int | None = None
    base_screenshot: bytes | None = None
    has_nav_landmark = False

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": width, "height": height},
            extra_http_headers=extra_headers or None,
        )
        page.goto(url, wait_until="networkidle", timeout=30_000)
        if wait_for_selector:
            page.wait_for_selector(wait_for_selector, timeout=10_000)
        if click_selector:
            page.locator(click_selector).first.click(timeout=5_000)
            page.wait_for_timeout(150)
        page.wait_for_timeout(200)
        has_nav_landmark = bool(
            page.evaluate("() => Boolean(document.querySelector('nav, header, [role=\"navigation\"]'))")
        )

        if overlay_out is not None:
            base_screenshot = page.screenshot(full_page=True)

        # Ensure focus begins at document top
        page.evaluate(
            "() => { if (document.activeElement && document.activeElement !== document.body)"
            " document.activeElement.blur(); }"
        )

        first_key: str | None = None
        for _ in range(max_tabs):
            page.keyboard.press("Tab")
            raw: dict[str, Any] | None = page.evaluate(_PROBE_ACTIVE_JS)
            if raw is None:
                # Reached end of document cycle cleanly
                if stops:
                    break
                continue

            key = f"{raw['selector']}|{round(raw['page_rect']['x'])}|{round(raw['page_rect']['y'])}"

            # Normal full-page wrap-around back to stop #1
            if first_key is not None and key == first_key and len(stops) >= 2:
                break

            # Detect localized keyboard trap (stuck on same element or tiny loop not including stop #1)
            if key in seen_order:
                recent = seen_order[-3:]
                if key in recent:
                    trap_selector = str(raw["selector"])
                    trap_step = len(stops) + 1
                    break

            if first_key is None:
                first_key = key
            seen_order.append(key)

            # Check CSS focus style diff + optional before/after focus pixel diff
            unfocused_sig: str = page.evaluate(_BLUR_STYLE_JS)
            has_css_change = bool(unfocused_sig) and unfocused_sig != str(raw["style_sig"])

            pixel_delta: float | None = None
            if check_pixel_focus and not has_css_change:
                pixel_delta = _capture_focus_delta(page, raw["rect"])
                # Restore focus back onto the exact element after blur crop
                page.evaluate(
                    """(sel) => {
                      const el = document.querySelector(sel);
                      if (el && el.focus) el.focus({ preventScroll: true });
                    }""",
                    raw["selector"],
                )

            step_num = len(stops) + 1
            r = raw["rect"]
            pr = raw["page_rect"]
            stops.append(
                TabStop(
                    step=step_num,
                    selector=str(raw["selector"]),
                    tag=str(raw["tag"]),
                    label=str(raw["label"]),
                    rect=Rect(r["x"], r["y"], r["width"], r["height"]),
                    page_rect=Rect(pr["x"], pr["y"], pr["width"], pr["height"]),
                    tabindex=raw["tabindex"],
                    css_order=str(raw["css_order"]),
                    parent_flex_dir=str(raw["parent_flex_dir"]),
                    is_inline=bool(raw["is_inline"]),
                    occluded_ratio=float(raw["occluded_ratio"]),
                    occluded_by=str(raw["occluded_by"]),
                    focus_pixel_delta=pixel_delta,
                    has_css_focus_change=has_css_change,
                    href=str(raw.get("href", "")),
                )
            )

        browser.close()

    report = analyze_tab_stops(
        stops,
        target=target,
        viewport=f"{width}x{height}",
        trap_selector=trap_selector,
        trap_step=trap_step,
        has_nav_landmark=has_nav_landmark,
    )

    if overlay_out is not None and base_screenshot is not None:
        render_tab_path_overlay(base_screenshot, report, overlay_out)

    return report
