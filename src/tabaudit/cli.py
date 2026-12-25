from __future__ import annotations

import argparse
from pathlib import Path

from tabaudit import __version__
from tabaudit.diff_engine import diff_report_files, format_diff_markdown, format_diff_text
from tabaudit.formatters import format_json, format_markdown, format_sarif, format_text
from tabaudit.models import Severity
from tabaudit.runner import audit_url


def _parse_viewport(raw: str) -> tuple[int, int]:
    parts = raw.lower().split("x")
    if len(parts) != 2:
        raise ValueError(f"Viewport must be WxH (e.g. 1440x900), got {raw!r}")
    return int(parts[0]), int(parts[1])


def _parse_fail_on(raw: str) -> Severity | None:
    v = raw.strip().lower()
    if v == "none":
        return None
    return Severity(v)


def _parse_headers(raw_list: list[str] | None) -> dict[str, str]:
    headers: dict[str, str] = {}
    for item in raw_list or []:
        if ":" in item:
            k, v = item.split(":", 1)
            if k.strip():
                headers[k.strip()] = v.strip()
    return headers


def _cmd_check(args: argparse.Namespace) -> int:
    raw_vps = (
        [v.strip() for v in args.viewports.split(",") if v.strip()]
        if args.viewports
        else [args.viewport]
    )
    headers = _parse_headers(args.header)
    reports = []
    for raw_vp in raw_vps:
        w, h = _parse_viewport(raw_vp)
        overlay_path: Path | None = None
        if args.overlay_out:
            base_ov = Path(args.overlay_out)
            overlay_path = (
                base_ov
                if len(raw_vps) == 1
                else base_ov.with_name(f"{base_ov.stem}-{w}x{h}{base_ov.suffix}")
            )
        reports.append(
            audit_url(
                args.target,
                width=w,
                height=h,
                max_tabs=args.max_tabs,
                overlay_out=overlay_path,
                check_pixel_focus=not args.no_pixel_focus,
                extra_headers=headers or None,
                click_selector=args.click,
                wait_for_selector=args.wait_for,
            )
        )

    if len(reports) == 1:
        report = reports[0]
        if args.format == "json":
            rendered = format_json(report)
        elif args.format == "markdown":
            rendered = format_markdown(report)
        elif args.format == "sarif":
            rendered = format_sarif(report, version=__version__)
        else:
            rendered = format_text(report)
    else:
        if args.format == "json":
            import json

            rendered = json.dumps([r.to_dict() for r in reports], indent=2)
        elif args.format == "markdown":
            rendered = "\n\n---\n\n".join(format_markdown(r) for r in reports)
        elif args.format == "sarif":
            # Emit combined findings on primary report wrapper for SARIF consumers
            primary = reports[0]
            for extra in reports[1:]:
                primary.findings.extend(extra.findings)
            primary.viewport = ",".join(raw_vps)
            rendered = format_sarif(primary, version=__version__)
        else:
            rendered = "\n\n".join(format_text(r) for r in reports)

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

    threshold = _parse_fail_on(args.fail_on)
    return 1 if any(r.exceeds(threshold) for r in reports) else 0


def _cmd_diff(args: argparse.Namespace) -> int:
    import json

    rep = diff_report_files(Path(args.baseline), Path(args.current))
    if args.format == "json":
        rendered = json.dumps(rep.to_dict(), indent=2)
    elif args.format == "markdown":
        rendered = format_diff_markdown(rep)
    else:
        rendered = format_diff_text(rep)

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

    threshold = _parse_fail_on(args.fail_on)
    return 1 if rep.exceeds(threshold) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tabaudit",
        description="WCAG 2.2 keyboard focus geometry, occlusion, and visual-order auditor.",
    )
    parser.add_argument("--version", action="version", version=f"tabaudit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Walk keyboard Tab order on a URL or local HTML file.")
    p_check.add_argument("target", help="http(s):// URL or local .html file path.")
    p_check.add_argument("--viewport", default="1440x900", help="Viewport WxH (default 1440x900).")
    p_check.add_argument(
        "--viewports",
        default=None,
        help="Comma-separated responsive viewports (e.g. '1440x900,390x844').",
    )
    p_check.add_argument("--max-tabs", type=int, default=80, help="Maximum Tab presses (default 80).")
    p_check.add_argument("--click", default=None, help="Optional CSS selector to click before walking Tab.")
    p_check.add_argument("--wait-for", default=None, help="Optional CSS selector to wait for before auditing.")
    p_check.add_argument(
        "--header",
        action="append",
        default=None,
        help="Optional extra HTTP header 'Name: Value' (repeatable, e.g. staging auth).",
    )
    p_check.add_argument(
        "--format",
        choices=["text", "json", "markdown", "sarif"],
        default="text",
        help="Report format (default text).",
    )
    p_check.add_argument("--out", default=None, help="Optional file path for report output.")
    p_check.add_argument("--overlay-out", default=None, help="Optional PNG path for annotated tab-path overlay.")
    p_check.add_argument("--no-pixel-focus", action="store_true", help="Skip focus crop pixel-diff check.")
    p_check.add_argument(
        "--fail-on",
        choices=["critical", "high", "medium", "low", "none"],
        default="high",
        help="Minimum severity triggering exit code 1 (default high).",
    )
    p_check.set_defaults(func=_cmd_check)

    p_diff = sub.add_parser(
        "diff",
        help="Compare baseline vs current JSON audit reports and fail only on NEW regressions.",
    )
    p_diff.add_argument("baseline", help="Path to baseline JSON report.")
    p_diff.add_argument("current", help="Path to current PR JSON report.")
    p_diff.add_argument("--format", choices=["text", "json", "markdown"], default="text")
    p_diff.add_argument("--out", default=None, help="Optional file path for diff report output.")
    p_diff.add_argument(
        "--fail-on",
        choices=["critical", "high", "medium", "low", "none"],
        default="high",
        help="Minimum severity of NEW regressions triggering exit code 1 (default high).",
    )
    p_diff.set_defaults(func=_cmd_diff)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
