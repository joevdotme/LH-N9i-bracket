"""One-page hole table for the shop drawing."""

from __future__ import annotations

import math
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from bracketlab.dfm import DfmReport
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
        f"Ear diameter: {_mm(layout.ear_diameter_mm)} mm",
        f"Bend before each end: {_mm(layout.included_bend_deg)} deg included, "
        f"{_mm(layout.bend_angle_deg)} deg turn, inside radius {_mm(layout.inside_bend_radius_mm)} mm",
        f"End fold: {_mm(layout.end_fold_deg)} deg, ear pad parallel to the web",
        f"Ear rise, web midplane to ear-hole midplane: {_mm(layout.ear_height_mm)} mm",
        f"Slope after the first bend: {_mm(layout.slope_mm)} mm, then a {_mm(layout.riser_mm)} mm square riser",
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
    drawing.drawString(140, y, "Flat X (mm)")
    drawing.drawString(230, y, "Drawn dia (mm)")
    drawing.drawString(330, y, "Shop operation")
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
        drawing.drawString(140, y, _mm(hole.flat_x_mm))
        drawing.drawString(230, y, _mm(hole.diameter_mm))
        drawing.setFont("Helvetica", 8)
        drawing.drawString(330, y, operation)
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

    _draw_formed(drawing, layout, left=48, top=y, box_width=width - 96, box_height=78)
    y -= 86
    _draw_flat(drawing, layout, left=48, top=y, box_width=width - 96, box_height=100)
    y -= 118
    drawing.setFont("Helvetica", 8)
    if unverified:
        drawing.drawString(48, y, "Unverified: " + ", ".join(unverified))
    drawing.showPage()
    drawing.save()


def _formed_midplane(layout: Layout) -> list[tuple[float, float]]:
    """Right-hand mid-plane, from the web tangent to the ear hole. Mirrored for the left arm."""
    radius = layout.neutral_radius_mm
    deflection = layout.bend_angle_deg
    fold = layout.end_fold_deg
    x = layout.x_tangent_mm
    z = layout.thickness_mm / 2
    heading = 0.0
    points = [(0.0, z), (x, z)]

    def add_bend(delta: float) -> None:
        nonlocal x, z, heading
        steps = 8
        start = heading
        for step in range(1, steps + 1):
            end = start + delta * step / steps
            dx, rise = arc_travel_mm(start, end, radius)
            points.append((x + dx, z + rise))
        dx, rise = arc_travel_mm(heading, heading + delta, radius)
        x, z, heading = x + dx, z + rise, heading + delta

    def add_straight(length: float) -> None:
        nonlocal x, z
        x += length * math.cos(math.radians(heading))
        z += length * math.sin(math.radians(heading))
        points.append((x, z))

    add_bend(deflection)
    add_straight(layout.slope_mm)
    add_bend(fold - deflection)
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


def _draw_flat(drawing: canvas.Canvas, layout: Layout, left: float, top: float, box_width: float, box_height: float) -> None:
    length = layout.flat_length_mm
    width = layout.flat_width_mm
    scale = min((box_width - 20) / length, (box_height - 28) / width)
    drawn_length = length * scale
    drawn_width = width * scale
    origin_x = left + (box_width - drawn_length) / 2
    origin_y = top - box_height + (box_height - drawn_width) / 2

    def px(x_mm: float, y_mm: float) -> tuple[float, float]:
        return (origin_x + (x_mm + length / 2) * scale, origin_y + (y_mm + width / 2) * scale)

    half_hole = layout.flat_hole_x_mm
    half_web = layout.web_width_mm / 2
    half_ear = layout.ear_diameter_mm / 2
    radius = layout.ear_radius_mm
    tangent = layout.x_tangent_mm
    corner = half_ear - radius
    tip = half_hole + radius

    path = drawing.beginPath()
    path.moveTo(*px(-tangent, half_web))
    path.lineTo(*px(tangent, half_web))
    path.lineTo(*px(tangent, half_ear))
    path.lineTo(*px(half_hole, half_ear))
    _arc(path, px, half_hole, corner, radius, start_deg=90, sweep_deg=-90)
    path.lineTo(*px(tip, -corner))
    _arc(path, px, half_hole, -corner, radius, start_deg=0, sweep_deg=-90)
    path.lineTo(*px(tangent, -half_ear))
    path.lineTo(*px(tangent, -half_web))
    path.lineTo(*px(-tangent, -half_web))
    path.lineTo(*px(-tangent, -half_ear))
    path.lineTo(*px(-half_hole, -half_ear))
    _arc(path, px, -half_hole, -corner, radius, start_deg=270, sweep_deg=-90)
    path.lineTo(*px(-tip, corner))
    _arc(path, px, -half_hole, corner, radius, start_deg=180, sweep_deg=-90)
    path.lineTo(*px(-tangent, half_ear))
    path.close()
    drawing.setStrokeColorRGB(0, 0, 0)
    drawing.setLineWidth(0.8)
    drawing.drawPath(path, stroke=1, fill=0)

    drawing.setLineWidth(0.4)
    for hole in layout.holes:
        cx, cy = px(hole.flat_x_mm, 0)
        drawing.circle(cx, cy, hole.diameter_mm / 2 * scale, stroke=1, fill=0)

    drawing.setDash(3, 2)
    half_ear = layout.ear_diameter_mm / 2
    for bend_x in layout.bend_flat_positions_mm:
        x1, y1 = px(bend_x, -half_ear)
        x2, y2 = px(bend_x, half_ear)
        drawing.line(x1, y1, x2, y2)
    drawing.setDash()
    drawing.setFont("Helvetica", 8)
    drawing.drawString(left, top - box_height + 4, "Flat pattern. Dashed lines are bend centers. Holes are plain diameters.")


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
