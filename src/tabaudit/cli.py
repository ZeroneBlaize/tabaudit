from __future__ import annotations

import argparse
from pathlib import Path

from tabaudit import __version__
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


def _cmd_check(args: argparse.Namespace) -> int:
    w, h = _parse_viewport(args.viewport)
    overlay_path = Path(args.overlay_out) if args.overlay_out else None
    report = audit_url(
        args.target,
        width=w,
        height=h,
        max_tabs=args.max_tabs,
        overlay_out=overlay_path,
        check_pixel_focus=not args.no_pixel_focus,
    )

    if args.format == "json":
        rendered = format_json(report)
    elif args.format == "markdown":
        rendered = format_markdown(report)
    elif args.format == "sarif":
        rendered = format_sarif(report, version=__version__)
    else:
        rendered = format_text(report)

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

    threshold = _parse_fail_on(args.fail_on)
    return 1 if report.exceeds(threshold) else 0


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
    p_check.add_argument("--max-tabs", type=int, default=80, help="Maximum Tab presses (default 80).")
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
