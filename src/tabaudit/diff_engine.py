from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tabaudit.models import Severity


@dataclass(frozen=True)
class DiffFinding:
    viewport: str
    rule_id: str
    wcag: str
    severity: Severity
    selector: str
    message: str

    def key(self) -> tuple[str, str, str]:
        return (self.viewport, self.rule_id, self.selector)

    def to_dict(self) -> dict[str, object]:
        return {
            "viewport": self.viewport,
            "rule_id": self.rule_id,
            "wcag": self.wcag,
            "severity": self.severity.value,
            "selector": self.selector,
            "message": self.message,
        }


@dataclass
class BaselineDiffReport:
    baseline_path: str
    current_path: str
    new_regressions: list[DiffFinding]
    fixed: list[DiffFinding]
    pre_existing: list[DiffFinding]

    @property
    def verdict(self) -> str:
        return "FAIL" if self.new_regressions else "PASS"

    def exceeds(self, threshold: Severity | None) -> bool:
        if threshold is None:
            return False
        return any(f.severity.rank >= threshold.rank for f in self.new_regressions)

    def to_dict(self) -> dict[str, object]:
        return {
            "tool": "tabaudit-diff",
            "baseline": self.baseline_path,
            "current": self.current_path,
            "verdict": self.verdict,
            "counts": {
                "new_regressions": len(self.new_regressions),
                "fixed": len(self.fixed),
                "pre_existing": len(self.pre_existing),
            },
            "new_regressions": [f.to_dict() for f in self.new_regressions],
            "fixed": [f.to_dict() for f in self.fixed],
        }


def _extract_findings(raw: Any) -> list[DiffFinding]:
    reports = raw if isinstance(raw, list) else [raw]
    out: list[DiffFinding] = []
    for rep in reports:
        if not isinstance(rep, dict):
            continue
        vp = str(rep.get("viewport", "default"))
        for f in rep.get("findings", []):
            if not isinstance(f, dict):
                continue
            out.append(
                DiffFinding(
                    viewport=vp,
                    rule_id=str(f.get("rule_id", "")),
                    wcag=str(f.get("wcag", "")),
                    severity=Severity(str(f.get("severity", "medium")).lower()),
                    selector=str(f.get("selector", "")),
                    message=str(f.get("message", "")),
                )
            )
    return out


def diff_report_files(baseline_path: Path, current_path: Path) -> BaselineDiffReport:
    base_items = _extract_findings(json.loads(baseline_path.read_text(encoding="utf-8")))
    curr_items = _extract_findings(json.loads(current_path.read_text(encoding="utf-8")))

    # Multiset diff by (viewport, rule_id, selector) so identical pre-existing counts cancel cleanly
    base_buckets: dict[tuple[str, str, str], list[DiffFinding]] = {}
    for item in base_items:
        base_buckets.setdefault(item.key(), []).append(item)

    new_regs: list[DiffFinding] = []
    pre_existing: list[DiffFinding] = []
    for item in curr_items:
        bucket = base_buckets.get(item.key())
        if bucket:
            bucket.pop(0)
            pre_existing.append(item)
        else:
            new_regs.append(item)

    fixed: list[DiffFinding] = []
    for rem in base_buckets.values():
        fixed.extend(rem)

    new_regs.sort(key=lambda f: (-f.severity.rank, f.viewport, f.rule_id, f.selector))
    fixed.sort(key=lambda f: (-f.severity.rank, f.viewport, f.rule_id, f.selector))

    return BaselineDiffReport(
        baseline_path=str(baseline_path),
        current_path=str(current_path),
        new_regressions=new_regs,
        fixed=fixed,
        pre_existing=pre_existing,
    )


def format_diff_text(rep: BaselineDiffReport) -> str:
    lines = [
        f"tabaudit diff  |  Verdict: {rep.verdict}",
        (
            f"New regressions: {len(rep.new_regressions)} | "
            f"Fixed: {len(rep.fixed)} | Pre-existing: {len(rep.pre_existing)}"
        ),
    ]
    for f in rep.new_regressions:
        lines.append(
            f"  [NEW {f.severity.value.upper():8s}] ({f.viewport}) {f.rule_id} {f.selector} — {f.message}"
        )
    for f in rep.fixed:
        lines.append(f"  [FIXED]        ({f.viewport}) {f.rule_id} {f.selector}")
    return "\n".join(lines)


def format_diff_markdown(rep: BaselineDiffReport) -> str:
    lines = [
        f"## tabaudit Baseline Diff — **{rep.verdict}**",
        "",
        (
            f"- **New regressions:** `{len(rep.new_regressions)}` · "
            f"**Fixed:** `{len(rep.fixed)}` · **Pre-existing:** `{len(rep.pre_existing)}`"
        ),
    ]
    if rep.new_regressions:
        lines += [
            "",
            "| Severity | Viewport | Rule | Selector | Message |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
        for f in rep.new_regressions:
            lines.append(
                f"| `{f.severity.value.upper()}` | `{f.viewport}` | `{f.rule_id}` | `{f.selector}` | {f.message} |"
            )
    return "\n".join(lines)
