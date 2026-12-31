"""One-page hole table for the shop drawing."""

from __future__ import annotations

import math
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from bracketlab.dfm import DfmReport
from bracketlab.export_dxf import outline_points
from bracketlab.layout import Layout, arc_travel_mm


def _mm(value: float) -> str:
    return f"{value:.3f}"


def write_pdf(
    layout: Layout,
    path: Path,
    *,
    title: str,
    dfm: DfmReport,
    order_ready: bool,
    unverified: list[str],
    countersink_side: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # invariant=1 freezes the PDF timestamp and file id so a rebuild matches.
    drawing = canvas.Canvas(str(path), pagesize=letter, invariant=1)
    width, height = letter
    y = height - 48

    drawing.setFont("Helvetica-Bold", 14)
    drawing.drawString(48, y, title)
    y -= 18
    drawing.setFont("Helvetica", 10)
    ready = "yes" if order_ready else "no — confirm the unverified dimensions before ordering"
    drawing.drawString(48, y, f"Order ready: {ready}")
    y -= 28

    drawing.setFont("Helvetica-Bold", 11)
    drawing.drawString(48, y, "Formed bar")
    y -= 14
    drawing.setFont("Helvetica", 9)
    formed = [
        f"End-hole span (motherboard): {_mm(layout.span_mm)} mm",
        f"Center-hole spacing (heatsink): {_mm(layout.center_spacing_mm)} mm",
        f"Arm, center hole to end hole: {_mm(layout.arm_mm)} mm",
        f"Distance between the two bars, set by the heatsink: {_mm(layout.orthogonal_pitch_mm)} mm",
        f"Thickness: {_mm(layout.thickness_mm)} mm",
        f"Web width: {_mm(layout.web_width_mm)} mm",
        f"Bar width: {_mm(layout.web_width_mm)} mm, including the rounded ends",
        f"Plan turn before each end: {_mm(layout.included_bend_deg)} deg included, "
        f"{_mm(layout.bend_angle_deg)} deg away from the web",
        f"Ear offset from the web centerline: {_mm(layout.ear_offset_mm)} mm",
        f"End fold: {_mm(layout.end_fold_deg)} deg, inside radius {_mm(layout.inside_bend_radius_mm)} mm, "
        f"ear pad parallel to the web",
        f"Ear rise, web midplane to ear-hole midplane: {_mm(layout.ear_height_mm)} mm",
        f"Square riser between the end folds: {_mm(layout.riser_mm)} mm",
        f"Flat blank: {_mm(layout.flat_length_mm)} x {_mm(layout.flat_width_mm)} mm",
        "Upload files use plain through-holes. Countersinks and threads are services.",
    ]
    for line in formed:
        drawing.drawString(48, y, line)
        y -= 12

    y -= 8
    drawing.setFont("Helvetica-Bold", 11)
    drawing.drawString(48, y, "Hole table")
    y -= 14
    drawing.setFont("Helvetica", 9)
    drawing.drawString(48, y, "Role")
    drawing.drawString(130, y, "Flat X (mm)")
    drawing.drawString(210, y, "Flat Y (mm)")
    drawing.drawString(290, y, "Drawn dia (mm)")
    drawing.drawString(370, y, "Shop operation")
    y -= 12
    for hole in layout.holes:
        if hole.operation == "countersink":
            operation = (
                f"90 deg M3 countersink, major {_mm(layout.countersink_major_diameter_mm)} mm, "
                f"depth {_mm(dfm.countersink_depth_mm)} mm"
            )
        else:
            operation = "M3x0.5 through tap"
        drawing.drawString(48, y, f"{hole.role} {hole.side}")
        drawing.drawString(130, y, _mm(hole.flat_x_mm))
        drawing.drawString(210, y, _mm(hole.flat_y_mm))
        drawing.drawString(290, y, _mm(hole.diameter_mm))
        drawing.setFont("Helvetica", 8)
        drawing.drawString(370, y, operation)
        drawing.setFont("Helvetica", 9)
        y -= 12

    y -= 8
    note = f"Countersink side: {countersink_side.strip()}"
    for line in simpleSplit(note, "Helvetica", 9, width - 96):
        drawing.drawString(48, y, line)
        y -= 12
    drawing.drawString(
        48,
        y,
        "The tapped hole is perpendicular to the ear pad, so its axis stays vertical.",
    )
    y -= 20

    _draw_plan(drawing, layout, left=48, top=y, box_width=width - 96, box_height=92)
    y -= 100
    _draw_formed(drawing, layout, left=48, top=y, box_width=width - 96, box_height=62)
    y -= 70
    _draw_flat(drawing, layout, left=48, top=y, box_width=width - 96, box_height=92)
    y -= 108
    drawing.setFont("Helvetica", 8)
    if unverified:
        drawing.drawString(48, y, "Unverified: " + ", ".join(unverified))
    drawing.showPage()
    drawing.save()


def _formed_midplane(layout: Layout) -> list[tuple[float, float]]:
    """Side elevation of the square lift. The plan turn does not appear in this view."""
    radius = layout.neutral_radius_mm
    fold = layout.end_fold_deg
    x = layout.x_kink_mm + layout.straight_mm
    z = layout.thickness_mm / 2
    heading = 0.0
    points = [(0.0, z), (x, z)]

    def add_bend(delta: float) -> None:
        nonlocal x, z, heading
        steps = 8
        start = heading
        for step in range(1, steps + 1):
            end = start + delta * step / steps
            along, rise = arc_travel_mm(start, end, radius)
            points.append((x + along, z + rise))
        along, rise = arc_travel_mm(heading, heading + delta, radius)
        x, z, heading = x + along, z + rise, heading + delta

    def add_straight(length: float) -> None:
        nonlocal x, z
        x += length * math.cos(math.radians(heading))
        z += length * math.sin(math.radians(heading))
        points.append((x, z))

    add_bend(fold)
    add_straight(layout.riser_mm)
    add_bend(-fold)
    points.append((layout.span_mm / 2 + layout.ear_radius_mm, z))
    return points


def _offset_profile(points: list[tuple[float, float]], distance: float) -> list[tuple[float, float]]:
    offset = []
    for index, (x, z) in enumerate(points):
        if index == 0:
            dx, dz = points[1][0] - x, points[1][1] - z
        elif index == len(points) - 1:
            dx, dz = x - points[index - 1][0], z - points[index - 1][1]
        else:
            dx = points[index + 1][0] - points[index - 1][0]
            dz = points[index + 1][1] - points[index - 1][1]
        length = math.hypot(dx, dz) or 1.0
        offset.append((x - distance * dz / length, z + distance * dx / length))
    return offset


def _draw_formed(drawing: canvas.Canvas, layout: Layout, left: float, top: float, box_width: float, box_height: float) -> None:
    right = _formed_midplane(layout)
    mid = [(-x, z) for x, z in reversed(right[1:])] + right
    half = layout.thickness_mm / 2
    upper = _offset_profile(mid, half)
    lower = _offset_profile(mid, -half)
    outline = upper + list(reversed(lower))
    xs = [p[0] for p in outline]
    zs = [p[1] for p in outline]
    span_x = max(xs) - min(xs)
    span_z = max(zs) - min(zs)
    scale = min((box_width - 16) / span_x, (box_height - 16) / span_z)
    origin_x = left + (box_width - span_x * scale) / 2
    origin_y = top - box_height + 12

    def px(x_mm: float, z_mm: float) -> tuple[float, float]:
        return (origin_x + (x_mm - min(xs)) * scale, origin_y + (z_mm - min(zs)) * scale)

    path = drawing.beginPath()
    path.moveTo(*px(*outline[0]))
    for point in outline[1:]:
        path.lineTo(*px(*point))
    path.close()
    drawing.setStrokeColorRGB(0, 0, 0)
    drawing.setLineWidth(0.8)
    drawing.drawPath(path, stroke=1, fill=0)
    drawing.setFont("Helvetica", 8)
    drawing.drawString(
        left,
        top - box_height + 2,
        f"Formed side. Ends rise {_mm(layout.ear_height_mm)} mm and stay parallel to the web.",
    )


def _draw_plan(drawing: canvas.Canvas, layout: Layout, left: float, top: float, box_width: float, box_height: float) -> None:
    _draw_blank(
        drawing,
        layout,
        left,
        top,
        box_width,
        box_height,
        caption=(
            f"Formed plan. Each arm turns {_mm(layout.bend_angle_deg)} deg, "
            f"{_mm(layout.included_bend_deg)} deg included, and the ear holes sit "
            f"{_mm(layout.ear_offset_mm)} mm off the web."
        ),
        formed=True,
    )


def _draw_flat(drawing: canvas.Canvas, layout: Layout, left: float, top: float, box_width: float, box_height: float) -> None:
    _draw_blank(
        drawing,
        layout,
        left,
        top,
        box_width,
        box_height,
        caption="Flat pattern. Dashed lines are bend centers. Holes are plain diameters.",
        formed=False,
    )


def _draw_blank(
    drawing: canvas.Canvas,
    layout: Layout,
    left: float,
    top: float,
    box_width: float,
    box_height: float,
    caption: str,
    formed: bool,
) -> None:
    points = outline_points(layout, formed=formed)
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 1.0)
    span_y = max(max_y - min_y, 1.0)
    scale = min((box_width - 20) / span_x, (box_height - 28) / span_y)
    origin_x = left + (box_width - span_x * scale) / 2
    origin_y = top - box_height + 16

    def px(x_mm: float, y_mm: float) -> tuple[float, float]:
        return (origin_x + (x_mm - min_x) * scale, origin_y + (y_mm - min_y) * scale)

    path = drawing.beginPath()
    path.moveTo(*px(points[0][0], points[0][1]))
    for index, (x_mm, y_mm, bulge) in enumerate(points):
        nxt = points[(index + 1) % len(points)]
        if abs(bulge) < 1e-9:
            path.lineTo(*px(nxt[0], nxt[1]))
        else:
            _bulge_arc(path, px, (x_mm, y_mm), (nxt[0], nxt[1]), bulge)
    path.close()
    drawing.setStrokeColorRGB(0, 0, 0)
    drawing.setLineWidth(0.8)
    drawing.drawPath(path, stroke=1, fill=0)

    drawing.setLineWidth(0.4)
    for hole in layout.holes:
        if formed:
            cx, cy = px(hole.plan_x_mm, hole.plan_y_mm)
        else:
            cx, cy = px(hole.flat_x_mm, hole.flat_y_mm)
        drawing.circle(cx, cy, hole.diameter_mm / 2 * scale, stroke=1, fill=0)

    if not formed:
        drawing.setDash(3, 2)
        for start, end in layout.bend_lines():
            drawing.line(*px(*start), *px(*end))
        drawing.setDash()
    drawing.setFont("Helvetica", 8)
    drawing.drawString(left, top - box_height + 4, caption)


def _bulge_arc(path, px, start: tuple[float, float], end: tuple[float, float], bulge: float) -> None:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    chord = math.hypot(dx, dy) or 1.0
    angle = 4 * math.atan(bulge)
    radius = chord / (2 * math.sin(angle / 2))
    mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
    offset = math.sqrt(max(radius * radius - (chord / 2) ** 2, 0.0))
    # Positive bulge is counter-clockwise, so the center sits to the left of the chord.
    side = 1.0 if bulge > 0 else -1.0
    if abs(angle) > math.pi:
        side = -side
    cx = mx - side * offset * dy / chord
    cy = my + side * offset * dx / chord
    start_deg = math.degrees(math.atan2(start[1] - cy, start[0] - cx))
    steps = 8
    for step in range(1, steps + 1):
        heading = math.radians(start_deg + math.degrees(angle) * step / steps)
        path.lineTo(*px(cx + abs(radius) * math.cos(heading), cy + abs(radius) * math.sin(heading)))


def _arc(
    path,
    px,
    center_x: float,
    center_y: float,
    radius: float,
    start_deg: float,
    sweep_deg: float,
) -> None:
    steps = 8
    for step in range(1, steps + 1):
        angle = math.radians(start_deg + sweep_deg * step / steps)
        path.lineTo(*px(center_x + radius * math.cos(angle), center_y + radius * math.sin(angle)))
