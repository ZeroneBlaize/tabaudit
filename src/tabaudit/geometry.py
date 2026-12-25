from __future__ import annotations

from tabaudit.models import AuditReport, Finding, Severity, TabStop


def _vertical_overlap(a_top: float, a_bot: float, b_top: float, b_bot: float) -> float:
    return max(0.0, min(a_bot, b_bot) - max(a_top, b_top))


def analyze_tab_stops(
    stops: list[TabStop],
    *,
    target: str,
    viewport: str,
    trap_selector: str | None = None,
    trap_step: int | None = None,
    has_nav_landmark: bool = False,
) -> AuditReport:
    """Deterministically evaluate WCAG 2.2 keyboard geometry & focus rules on recorded tab stops."""
    findings: list[Finding] = []

    # 1. WCAG 2.1.2 Keyboard Trap
    if trap_selector is not None and trap_step is not None:
        findings.append(
            Finding(
                rule_id="WCAG_212_KEYBOARD_TRAP",
                wcag="2.1.2 (Level A)",
                severity=Severity.CRITICAL,
                step=trap_step,
                selector=trap_selector,
                message=f"Keyboard focus trap detected around `{trap_selector}`.",
                evidence="Sequential Tab presses repeated a closed loop without advancing through the page.",
                remediation="Ensure Tab/Shift+Tab exits the widget or Escape cleanly restores focus outside.",
            )
        )

    for idx, stop in enumerate(stops):
        # 2. Positive tabindex anti-pattern (WCAG 2.4.3 root cause)
        if stop.tabindex is not None and stop.tabindex > 0:
            findings.append(
                Finding(
                    rule_id="WCAG_243_POSITIVE_TABINDEX",
                    wcag="2.4.3 (Level A)",
                    severity=Severity.HIGH,
                    step=stop.step,
                    selector=stop.selector,
                    message=f"Positive `tabindex={stop.tabindex}` hijacks natural DOM focus sequence.",
                    evidence=f"Element `{stop.label or stop.selector}` sets tabindex={stop.tabindex}.",
                    remediation="Replace positive tabindex with `tabindex=\"0\"` and fix DOM source order instead.",
                )
            )

        # 3. WCAG 2.4.11 / 2.4.12 Focus Not Obscured (sticky headers, cookie banners, floating bars)
        if stop.occluded_ratio >= 0.90:
            findings.append(
                Finding(
                    rule_id="WCAG_2411_FOCUS_OBSCURED",
                    wcag="2.4.11 (Level AA)",
                    severity=Severity.CRITICAL,
                    step=stop.step,
                    selector=stop.selector,
                    message=(
                        f"Focused element `{stop.label or stop.selector}` is completely obscured "
                        f"({round(stop.occluded_ratio * 100)}% covered)."
                    ),
                    evidence=f"Covered by `{stop.occluded_by or 'overlay element'}`.",
                    remediation="Add `scroll-margin-top`/`scroll-padding-top` to account for sticky headers/banners.",
                )
            )
        elif stop.occluded_ratio >= 0.25:
            findings.append(
                Finding(
                    rule_id="WCAG_2411_FOCUS_OBSCURED",
                    wcag="2.4.12 (Level AAA)",
                    severity=Severity.MEDIUM,
                    step=stop.step,
                    selector=stop.selector,
                    message=(
                        f"Focused element `{stop.label or stop.selector}` is partially obscured "
                        f"({round(stop.occluded_ratio * 100)}% covered)."
                    ),
                    evidence=f"Partially covered by `{stop.occluded_by or 'overlay element'}`.",
                    remediation="Increase scroll-padding or reduce sticky bar height so focused controls stay clear.",
                )
            )

        # 4. WCAG 2.4.7 Focus Visible (quantitative pixel-diff check)
        if (
            stop.focus_pixel_delta is not None
            and stop.focus_pixel_delta < 0.0025
            and not stop.has_css_focus_change
        ):
            findings.append(
                Finding(
                    rule_id="WCAG_247_FOCUS_INVISIBLE",
                    wcag="2.4.7 (Level AA)",
                    severity=Severity.HIGH,
                    step=stop.step,
                    selector=stop.selector,
                    message=f"Focused control `{stop.label or stop.selector}` has no visible focus indicator.",
                    evidence=f"Pixel diff={stop.focus_pixel_delta * 100:.2f}% (< 0.25%) and no focus style delta.",
                    remediation=(
                        "Add a high-contrast `:focus-visible` outline "
                        "(`outline: 2px solid currentColor; outline-offset: 2px`)."
                    ),
                )
            )

        # 5. WCAG 2.5.8 Target Size (Minimum 24x24 CSS px for non-inline controls)
        if not stop.is_inline and (stop.rect.width < 23.5 or stop.rect.height < 23.5):
            findings.append(
                Finding(
                    rule_id="WCAG_258_TARGET_SIZE",
                    wcag="2.5.8 (Level AA)",
                    severity=Severity.MEDIUM,
                    step=stop.step,
                    selector=stop.selector,
                    message=(
                        f"Interactive target `{stop.label or stop.selector}` is "
                        f"{stop.rect.width:.0f}x{stop.rect.height:.0f}px (below 24x24px minimum)."
                    ),
                    evidence=f"Bounding box: {stop.rect.width:.1f}x{stop.rect.height:.1f} CSS px.",
                    remediation="Increase button/control hit target to at least 24x24 CSS px (44x44px ideal on touch).",
                )
            )

        # 6. WCAG 2.4.3 Visual-Order vs. Tab-Order Inversions
        if idx > 0:
            prev = stops[idx - 1]
            p_rect = prev.page_rect
            c_rect = stop.page_rect

            # Same visual horizontal band (rows overlap vertically or centers within 18px)
            min_h = max(1.0, min(p_rect.height, c_rect.height))
            same_row = (
                _vertical_overlap(p_rect.y, p_rect.bottom, c_rect.y, c_rect.bottom) >= 0.4 * min_h
                or abs(p_rect.cy - c_rect.cy) <= 18.0
            )
            dx = c_rect.cx - p_rect.cx
            dy = c_rect.cy - p_rect.cy

            # Horizontal right-to-left backward jump in the same visual row (e.g. row-reverse / order)
            if same_row and dx < -32.0:
                cause = []
                if "reverse" in stop.parent_flex_dir or "reverse" in prev.parent_flex_dir:
                    cause.append(f"flex-direction:{stop.parent_flex_dir or prev.parent_flex_dir}")
                if stop.css_order not in {"", "0"} or prev.css_order not in {"", "0"}:
                    cause.append(f"CSS order ({prev.css_order}->{stop.css_order})")
                cause_str = f" Likely cause: {', '.join(cause)}." if cause else ""
                findings.append(
                    Finding(
                        rule_id="WCAG_243_FOCUS_ORDER",
                        wcag="2.4.3 (Level A)",
                        severity=Severity.HIGH,
                        step=stop.step,
                        from_step=prev.step,
                        selector=stop.selector,
                        message=(
                            f"Backward horizontal focus jump in same row: step #{prev.step} -> #{stop.step} "
                            f"(moved {abs(dx):.0f}px left)."
                        ),
                        evidence=f"({p_rect.cx:.0f},{p_rect.cy:.0f}) -> ({c_rect.cx:.0f},{c_rect.cy:.0f}).{cause_str}",
                        remediation=(
                            "Align DOM element order with visual LTR order "
                            "(avoid row-reverse or CSS `order` on controls)."
                        ),
                    )
                )
            # Large upward vertical jump back up the page (not moving cleanly into a right-hand column)
            elif not same_row and dy < -60.0 and dx < 80.0:
                findings.append(
                    Finding(
                        rule_id="WCAG_243_FOCUS_ORDER",
                        wcag="2.4.3 (Level A)",
                        severity=Severity.HIGH,
                        step=stop.step,
                        from_step=prev.step,
                        selector=stop.selector,
                        message=(
                            f"Backward vertical focus jump up the page: step #{prev.step} -> #{stop.step} "
                            f"(jumped {abs(dy):.0f}px upward)."
                        ),
                        evidence=f"({p_rect.cx:.0f},{p_rect.cy:.0f}) -> ({c_rect.cx:.0f},{c_rect.cy:.0f}).",
                        remediation="Reorder DOM markup so top-to-bottom reading flow matches Tab progression.",
                    )
                )

    # 1b. WCAG 2.4.1 Bypass Blocks (Skip-to-Main Link check on pages with navigation landmarks)
    if has_nav_landmark and len(stops) >= 6:
        early = stops[:2]
        has_skip = any(
            (s.tag == "a" and s.href.startswith("#") and len(s.href) > 1)
            or "skip" in s.label.lower()
            for s in early
        )
        if not has_skip:
            findings.append(
                Finding(
                    rule_id="WCAG_241_MISSING_SKIP_LINK",
                    wcag="2.4.1 (Level A)",
                    severity=Severity.MEDIUM,
                    step=1,
                    selector=stops[0].selector,
                    message="No Skip-to-Main-Content link found in the first two Tab stops.",
                    evidence=f"First stops are `{stops[0].label or stops[0].selector}` and "
                    f"`{stops[1].label or stops[1].selector}` on a page with navigation landmarks.",
                    remediation=(
                        "Add a visually hidden `<a class=\"skip-link\" href=\"#main\">Skip to main content</a>` "
                        "as the very first focusable element."
                    ),
                )
            )

    findings.sort(key=lambda f: (-f.severity.rank, f.step, f.rule_id))
    return AuditReport(
        target=target,
        viewport=viewport,
        stops=stops,
        findings=findings,
        trap_detected=trap_selector is not None,
    )
