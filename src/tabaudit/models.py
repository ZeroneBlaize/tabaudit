from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        return {
            Severity.LOW: 1,
            Severity.MEDIUM: 2,
            Severity.HIGH: 3,
            Severity.CRITICAL: 4,
        }[self]

    @property
    def weight(self) -> int:
        return {
            Severity.LOW: 5,
            Severity.MEDIUM: 12,
            Severity.HIGH: 25,
            Severity.CRITICAL: 40,
        }[self]


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def cx(self) -> float:
        return self.x + self.width / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.height / 2.0

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height


@dataclass(frozen=True)
class TabStop:
    step: int
    selector: str
    tag: str
    label: str
    rect: Rect
    page_rect: Rect
    tabindex: int | None = None
    css_order: str = "0"
    parent_flex_dir: str = ""
    is_inline: bool = False
    occluded_ratio: float = 0.0
    occluded_by: str = ""
    focus_pixel_delta: float | None = None
    has_css_focus_change: bool = True
    href: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "step": self.step,
            "selector": self.selector,
            "tag": self.tag,
            "label": self.label,
            "rect": {
                "x": round(self.rect.x, 1),
                "y": round(self.rect.y, 1),
                "width": round(self.rect.width, 1),
                "height": round(self.rect.height, 1),
            },
            "tabindex": self.tabindex,
            "occluded_ratio": round(self.occluded_ratio, 3),
            "occluded_by": self.occluded_by,
            "focus_pixel_delta": (
                round(self.focus_pixel_delta, 4) if self.focus_pixel_delta is not None else None
            ),
        }


@dataclass(frozen=True)
class Finding:
    rule_id: str
    wcag: str
    severity: Severity
    step: int
    selector: str
    message: str
    evidence: str = ""
    remediation: str = ""
    from_step: int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "wcag": self.wcag,
            "severity": self.severity.value,
            "step": self.step,
            "from_step": self.from_step,
            "selector": self.selector,
            "message": self.message,
            "evidence": self.evidence,
            "remediation": self.remediation,
        }


@dataclass
class AuditReport:
    target: str
    viewport: str
    stops: list[TabStop] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    trap_detected: bool = False

    @property
    def score(self) -> int:
        penalty = sum(f.severity.weight for f in self.findings)
        return max(0, 100 - penalty)

    @property
    def counts(self) -> dict[str, int]:
        out = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for f in self.findings:
            out[f.severity.value] += 1
        return out

    @property
    def verdict(self) -> str:
        c = self.counts
        if c["critical"] > 0 or c["high"] > 0:
            return "FAIL"
        if c["medium"] > 0 or c["low"] > 0:
            return "WARN"
        return "PASS"

    def exceeds(self, threshold: Severity | None) -> bool:
        if threshold is None:
            return False
        return any(f.severity.rank >= threshold.rank for f in self.findings)

    def to_dict(self) -> dict[str, object]:
        return {
            "tool": "tabaudit",
            "target": self.target,
            "viewport": self.viewport,
            "verdict": self.verdict,
            "score": self.score,
            "tab_stops": len(self.stops),
            "trap_detected": self.trap_detected,
            "counts": self.counts,
            "findings": [f.to_dict() for f in self.findings],
            "stops": [s.to_dict() for s in self.stops],
        }
