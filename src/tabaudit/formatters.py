from __future__ import annotations

import json

from tabaudit.models import AuditReport, Severity

_SARIF_LEVELS = {
    Severity.CRITICAL: "error",
    Severity.HIGH: "error",
    Severity.MEDIUM: "warning",
    Severity.LOW: "note",
}


def format_text(report: AuditReport) -> str:
    c = report.counts
    lines = [
        f"tabaudit | target: {report.target} | viewport: {report.viewport} | stops: {len(report.stops)}",
        (
            f"Verdict: {report.verdict}  |  Score: {report.score}/100  |  "
            f"critical={c['critical']} high={c['high']} medium={c['medium']} low={c['low']}"
        ),
    ]
    if not report.findings:
        lines.append("No WCAG 2.2 keyboard focus geometry, occlusion, or visibility defects detected.")
        return "\n".join(lines)

    lines.append("-" * 78)
    for f in report.findings:
        sev = f.severity.value.upper().ljust(8)
        lines.append(f"[{sev}] {f.rule_id} ({f.wcag})  step #{f.step}  {f.selector}")
        lines.append(f"           {f.message}")
        if f.evidence:
            lines.append(f"           evidence: {f.evidence}")
        if f.remediation:
            lines.append(f"           fix:      {f.remediation}")
    return "\n".join(lines)


def format_markdown(report: AuditReport) -> str:
    c = report.counts
    lines = [
        f"## tabaudit WCAG 2.2 Report — **{report.verdict}** (`{report.score}/100`)",
        "",
        (
            f"- **Target:** `{report.target}` (`{report.viewport}`, `{len(report.stops)}` Tab stops)\n"
            f"- **Counts:** Critical `{c['critical']}` · High `{c['high']}` · "
            f"Medium `{c['medium']}` · Low `{c['low']}`"
        ),
        "",
    ]
    if not report.findings:
        lines.append("All checked WCAG 2.2 keyboard focus geometry rules passed.")
        return "\n".join(lines)

    lines.extend(
        [
            "| Severity | Rule | WCAG | Step | Selector | Message |",
            "| :--- | :--- | :--- | :---: | :--- | :--- |",
        ]
    )
    for f in report.findings:
        msg = f.message.replace("|", "\\|")
        lines.append(
            f"| `{f.severity.value.upper()}` | `{f.rule_id}` | {f.wcag} | #{f.step} | `{f.selector}` | {msg} |"
        )
    return "\n".join(lines)


def format_json(report: AuditReport) -> str:
    return json.dumps(report.to_dict(), indent=2)


def format_sarif(report: AuditReport, version: str = "0.1.0") -> str:
    seen = sorted({(f.rule_id, f.wcag) for f in report.findings})
    rules = [
        {
            "id": rid,
            "name": rid,
            "shortDescription": {"text": f"{rid} ({wcag})"},
        }
        for rid, wcag in seen
    ]
    results = [
        {
            "ruleId": f.rule_id,
            "level": _SARIF_LEVELS[f.severity],
            "message": {"text": f"{f.message} {f.evidence}".strip()},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": report.target},
                        "region": {"startLine": max(1, f.step)},
                    }
                }
            ],
            "properties": {
                "wcag": f.wcag,
                "selector": f.selector,
                "severity": f.severity.value,
                "remediation": f.remediation,
            },
        }
        for f in report.findings
    ]
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "tabaudit",
                        "version": version,
                        "informationUri": "https://github.com/ZeroneBlaize/tabaudit",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2)
