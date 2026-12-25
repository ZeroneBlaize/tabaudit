from __future__ import annotations

import io
import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tabaudit.models import AuditReport


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_dashed_arrow(
    draw: ImageDraw.ImageDraw,
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: tuple[int, int, int, int],
    width: int = 3,
    dash: int = 10,
) -> None:
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    dist = math.hypot(dx, dy)
    if dist < 2:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist - 10:
        end = min(dist - 10, pos + dash)
        draw.line(
            [(p1[0] + ux * pos, p1[1] + uy * pos), (p1[0] + ux * end, p1[1] + uy * end)],
            fill=color,
            width=width,
        )
        pos += dash * 1.7

    # Arrowhead at p2
    head_len = 12
    angle = math.atan2(dy, dx)
    left = (p2[0] - head_len * math.cos(angle - 0.45), p2[1] - head_len * math.sin(angle - 0.45))
    right = (p2[0] - head_len * math.cos(angle + 0.45), p2[1] - head_len * math.sin(angle + 0.45))
    draw.polygon([p2, left, right], fill=color)


def render_tab_path_overlay(screenshot_png: bytes, report: AuditReport, out_path: Path) -> None:
    """Annotate a full-page screenshot with numbered Tab stops, backward-jump arrows, and occlusion boxes."""
    with Image.open(io.BytesIO(screenshot_png)) as base_im:
        base = base_im.convert("RGBA")

    w, h = base.size
    footer_h = 46
    canvas = Image.new("RGBA", (w, h + footer_h), (24, 24, 27, 255))
    canvas.paste(base, (0, 0))

    overlay = Image.new("RGBA", (w, h + footer_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(12)
    footer_font = _load_font(14)

    bad_steps = {
        f.step
        for f in report.findings
        if f.rule_id in {"WCAG_2411_FOCUS_OBSCURED", "WCAG_247_FOCUS_INVISIBLE", "WCAG_212_KEYBOARD_TRAP"}
    }
    bad_jumps = {
        (f.from_step, f.step)
        for f in report.findings
        if f.rule_id == "WCAG_243_FOCUS_ORDER" and f.from_step is not None
    }

    # 1. Highlight bounding boxes
    for stop in report.stops:
        r = stop.page_rect
        if stop.occluded_ratio >= 0.25:
            draw.rectangle([r.x, r.y, r.right, r.bottom], fill=(217, 119, 6, 70), outline=(217, 119, 6, 230), width=2)
        elif stop.step in bad_steps:
            draw.rectangle([r.x, r.y, r.right, r.bottom], fill=(220, 38, 38, 45), outline=(220, 38, 38, 230), width=2)
        else:
            draw.rectangle([r.x, r.y, r.right, r.bottom], outline=(24, 24, 27, 140), width=1)

    # 2. Connector lines between sequential stops
    for i in range(1, len(report.stops)):
        prev = report.stops[i - 1]
        cur = report.stops[i]
        p1 = (prev.page_rect.cx, prev.page_rect.cy)
        p2 = (cur.page_rect.cx, cur.page_rect.cy)
        if (prev.step, cur.step) in bad_jumps:
            _draw_dashed_arrow(draw, p1, p2, (220, 38, 38, 240), width=3)
        else:
            draw.line([p1, p2], fill=(24, 24, 27, 125), width=2)

    # 3. Numbered focus stop badges
    for stop in report.stops:
        badge_r = 11
        cx = max(float(badge_r + 2), stop.page_rect.x)
        cy = max(float(badge_r + 2), stop.page_rect.y)
        fill = (220, 38, 38, 245) if stop.step in bad_steps else (24, 24, 27, 235)
        draw.ellipse(
            [cx - badge_r, cy - badge_r, cx + badge_r, cy + badge_r],
            fill=fill,
            outline=(255, 255, 255, 255),
            width=2,
        )
        txt = str(stop.step)
        bbox = draw.textbbox((0, 0), txt, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((cx - tw / 2, cy - th / 2 - bbox[1]), txt, font=font, fill=(255, 255, 255, 255))

    # 4. Crisp Swiss footer legend
    summary = (
        f"tabaudit  |  Verdict: {report.verdict} ({report.score}/100)  |  "
        f"{len(report.stops)} Tab stops  |  "
        f"Red dashed = WCAG 2.4.3 backward jump  |  Amber = WCAG 2.4.11 obscured"
    )
    draw.text((16, h + 14), summary, font=footer_font, fill=(250, 250, 250, 255))

    merged = Image.alpha_composite(canvas, overlay).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out_path, format="PNG", optimize=True)
