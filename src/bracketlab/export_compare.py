"""Side-by-side of the stock bar and the 10 mm shorter Gen8 bar."""

from __future__ import annotations

import math
from pathlib import Path

from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas

from bracketlab.export_dxf import outline_points
from bracketlab.layout import Layout

_STOCK = (0.15, 0.15, 0.15)
_GEN8 = (0.10, 0.35, 0.70)


def _mm(value: float) -> str:
    return f"{value:.3f}"


def write_compare(stock: Layout, gen8: Layout, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    drawing = canvas.Canvas(str(path), pagesize=landscape(letter), invariant=1)
    width, height = landscape(letter)
    drawing.setFont("Helvetica-Bold", 14)
    drawing.drawString(36, height - 30, "NH-L9i bars: stock LGA115x and Gen8")
    drawing.setFont("Helvetica", 10)
    drawing.drawString(
        36,
        height - 46,
        "The Gen8 bar is 10 mm shorter. The heatsink holes stay 23.40 mm apart, so they still line up with the OEM bar.",
    )

    stock_pts = outline_points(stock, formed=True)
    gen8_pts = outline_points(gen8, formed=True)
    half = (width - 84) / 2
    scale = _shared_scale(stock_pts, gen8_pts, box_width=half, box_height=158)

    _draw_bar(
        drawing,
        stock,
        stock_pts,
        title="Stock LGA115x",
        color=_STOCK,
        left=36,
        top=height - 62,
        box_width=half,
        box_height=176,
        scale=scale,
    )
    _draw_bar(
        drawing,
        gen8,
        gen8_pts,
        title="Gen8",
        color=_GEN8,
        left=48 + half,
        top=height - 62,
        box_width=half,
        box_height=176,
        scale=scale,
    )
    _draw_overlay(
        drawing,
        stock,
        gen8,
        stock_pts,
        gen8_pts,
        left=36,
        top=height - 242,
        box_width=width - 72,
        box_height=150,
    )
    _draw_table(drawing, stock, gen8, left=36, top=168)
    drawing.showPage()
    drawing.save()


def _shared_scale(stock_pts, gen8_pts, box_width: float, box_height: float) -> float:
    xs = [p[0] for p in stock_pts + gen8_pts]
    ys = [p[1] for p in stock_pts + gen8_pts]
    span_x = max(xs) - min(xs) + 18
    span_y = max(ys) - min(ys) + 32
    return min((box_width - 24) / span_x, (box_height - 28) / span_y)


def _mapper(points, left: float, bottom: float, box_width: float, scale: float, pad_y: float):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x = min(xs) - 8, max(xs) + 8
    min_y = min(ys) - pad_y
    origin_x = left + (box_width - (max_x - min_x) * scale) / 2
    origin_y = bottom

    def px(x_mm: float, y_mm: float) -> tuple[float, float]:
        return (origin_x + (x_mm - min_x) * scale, origin_y + (y_mm - min_y) * scale)

    return px, min_y


def _draw_bar(
    drawing: canvas.Canvas,
    layout: Layout,
    points,
    title: str,
    color,
    left: float,
    top: float,
    box_width: float,
    box_height: float,
    scale: float,
) -> None:
    drawing.setFillColorRGB(*color)
    drawing.setFont("Helvetica-Bold", 11)
    drawing.drawString(left, top, title)

    px, min_y = _mapper(points, left, top - box_height + 36, box_width, scale, pad_y=28)
    _stroke_outline(drawing, points, px, color, 1.3)
    _draw_holes(drawing, layout, px, scale, color)

    centers = layout.holes_for("center")
    _dimension(
        drawing,
        px(centers[0].plan_x_mm, -layout.web_width_mm / 2 - 4),
        px(centers[1].plan_x_mm, -layout.web_width_mm / 2 - 4),
        f"Heatsink {_mm(layout.center_spacing_mm)} mm",
        color,
    )
    ears = layout.holes_for("ear")
    _dimension(
        drawing,
        px(ears[0].plan_x_mm, min_y + 10),
        px(ears[1].plan_x_mm, min_y + 10),
        f"Ear span {_mm(layout.span_mm)} mm",
        color,
    )
    drawing.setFillColorRGB(0, 0, 0)


def _draw_overlay(
    drawing: canvas.Canvas,
    stock: Layout,
    gen8: Layout,
    stock_pts,
    gen8_pts,
    left: float,
    top: float,
    box_width: float,
    box_height: float,
) -> None:
    drawing.setFillColorRGB(0, 0, 0)
    drawing.setFont("Helvetica-Bold", 11)
    drawing.drawString(left, top, "Overlaid on the same heatsink holes")

    both = stock_pts + gen8_pts
    xs = [p[0] for p in both]
    ys = [p[1] for p in both]
    scale = min(
        (box_width - 24) / (max(xs) - min(xs) + 20),
        (box_height - 36) / (max(ys) - min(ys) + 34),
    )
    px, min_y = _mapper(both, left, top - box_height + 34, box_width, scale, pad_y=30)

    _stroke_outline(drawing, stock_pts, px, _STOCK, 1.2)
    _stroke_outline(drawing, gen8_pts, px, _GEN8, 1.2)
    _draw_holes(drawing, stock, px, scale, _STOCK)
    _draw_holes(drawing, gen8, px, scale, _GEN8)

    stock_ears = stock.holes_for("ear")
    gen8_ears = gen8.holes_for("ear")
    centers = stock.holes_for("center")
    _dimension(
        drawing,
        px(centers[0].plan_x_mm, -stock.web_width_mm / 2 - 4),
        px(centers[1].plan_x_mm, -stock.web_width_mm / 2 - 4),
        f"Heatsink holes {_mm(stock.center_spacing_mm)} mm, both bars",
        (0.2, 0.2, 0.2),
    )
    _dimension(
        drawing,
        px(stock_ears[0].plan_x_mm, min_y + 10),
        px(stock_ears[1].plan_x_mm, min_y + 10),
        f"Stock ear span {_mm(stock.span_mm)} mm",
        _STOCK,
    )
    shorten = (stock.span_mm - gen8.span_mm) / 2
    _dimension(
        drawing,
        px(stock_ears[0].plan_x_mm, stock_ears[0].plan_y_mm + 9),
        px(gen8_ears[0].plan_x_mm, stock_ears[0].plan_y_mm + 9),
        f"{_mm(shorten)} mm",
        _GEN8,
        label_above=True,
    )
    _dimension(
        drawing,
        px(gen8_ears[1].plan_x_mm, stock_ears[1].plan_y_mm + 9),
        px(stock_ears[1].plan_x_mm, stock_ears[1].plan_y_mm + 9),
        f"{_mm(shorten)} mm",
        _GEN8,
        label_above=True,
    )

    drawing.setFont("Helvetica", 9)
    drawing.setFillColorRGB(*_STOCK)
    drawing.drawString(left, top - box_height + 6, "Black: stock 75 mm bar.")
    drawing.setFillColorRGB(*_GEN8)
    drawing.drawString(
        left + 150,
        top - box_height + 6,
        "Blue: Gen8 65 mm bar. Each end is 5 mm inboard, and the center holes coincide.",
    )
    drawing.setFillColorRGB(0, 0, 0)


def _stroke_outline(drawing, points, px, color, line_width: float) -> None:
    path = drawing.beginPath()
    path.moveTo(*px(points[0][0], points[0][1]))
    for index, (x_mm, y_mm, bulge) in enumerate(points):
        nxt = points[(index + 1) % len(points)]
        if abs(bulge) < 1e-9:
            path.lineTo(*px(nxt[0], nxt[1]))
        else:
            _bulge_arc(path, px, (x_mm, y_mm), (nxt[0], nxt[1]), bulge)
    path.close()
    drawing.setStrokeColorRGB(*color)
    drawing.setLineWidth(line_width)
    drawing.drawPath(path, stroke=1, fill=0)


def _draw_holes(drawing, layout: Layout, px, scale: float, color) -> None:
    drawing.setStrokeColorRGB(*color)
    drawing.setLineWidth(0.8)
    for hole in layout.holes:
        cx, cy = px(hole.plan_x_mm, hole.plan_y_mm)
        drawing.circle(cx, cy, hole.diameter_mm / 2 * scale, stroke=1, fill=0)


def _dimension(drawing, start, end, label: str, color, label_above: bool = False) -> None:
    drawing.setStrokeColorRGB(*color)
    drawing.setFillColorRGB(*color)
    drawing.setLineWidth(0.6)
    drawing.line(start[0], start[1], end[0], end[1])
    drawing.line(start[0], start[1] - 3, start[0], start[1] + 3)
    drawing.line(end[0], end[1] - 3, end[0], end[1] + 3)
    drawing.setFont("Helvetica", 8)
    label_y = start[1] + 5 if label_above else start[1] - 11
    drawing.drawCentredString((start[0] + end[0]) / 2, label_y, label)


def _draw_table(drawing: canvas.Canvas, stock: Layout, gen8: Layout, left: float, top: float) -> None:
    rows = [
        ("", "Stock LGA115x", "Gen8"),
        ("Ear-hole span", f"{_mm(stock.span_mm)} mm", f"{_mm(gen8.span_mm)} mm"),
        ("Shortening", "—", f"{_mm(stock.span_mm - gen8.span_mm)} mm"),
        ("Arm, center hole to ear hole", f"{_mm(stock.arm_mm)} mm", f"{_mm(gen8.arm_mm)} mm"),
        ("Heatsink hole spacing", f"{_mm(stock.center_spacing_mm)} mm", f"{_mm(gen8.center_spacing_mm)} mm"),
        ("Ear offset from the web", f"{_mm(stock.ear_offset_mm)} mm", f"{_mm(gen8.ear_offset_mm)} mm"),
        ("Bar width", f"{_mm(stock.web_width_mm)} mm", f"{_mm(gen8.web_width_mm)} mm"),
        ("Ear rise", f"{_mm(stock.ear_height_mm)} mm", f"{_mm(gen8.ear_height_mm)} mm"),
        ("Flat blank length", f"{_mm(stock.flat_length_mm)} mm", f"{_mm(gen8.flat_length_mm)} mm"),
    ]
    drawing.setFillColorRGB(0, 0, 0)
    drawing.setFont("Helvetica-Bold", 11)
    drawing.drawString(left, top, "Dimensions")
    y = top - 15
    for index, row in enumerate(rows):
        drawing.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 9)
        drawing.drawString(left, y, row[0])
        drawing.drawString(left + 220, y, row[1])
        drawing.drawString(left + 360, y, row[2])
        y -= 12
    drawing.setFont("Helvetica", 9)
    drawing.drawString(
        left,
        y - 2,
        "Each Gen8 arm is 5 mm shorter than the stock arm. The center holes stay in the same place.",
    )


def _bulge_arc(path, px, start: tuple[float, float], end: tuple[float, float], bulge: float) -> None:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    chord = math.hypot(dx, dy) or 1.0
    angle = 4 * math.atan(bulge)
    radius = chord / (2 * math.sin(angle / 2))
    mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
    offset = math.sqrt(max(radius * radius - (chord / 2) ** 2, 0.0))
    side = 1.0 if bulge > 0 else -1.0
    if abs(angle) > math.pi:
        side = -side
    cx = mx - side * offset * dy / chord
    cy = my + side * offset * dx / chord
    start_deg = math.degrees(math.atan2(start[1] - cy, start[0] - cx))
    steps = 10
    for step in range(1, steps + 1):
        heading = math.radians(start_deg + math.degrees(angle) * step / steps)
        path.lineTo(*px(cx + abs(radius) * math.cos(heading), cy + abs(radius) * math.sin(heading)))
