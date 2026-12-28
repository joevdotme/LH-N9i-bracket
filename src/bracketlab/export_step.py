"""Formed sheet solid with plain holes. Threads and countersinks stay in the quote."""

from __future__ import annotations

import math
from pathlib import Path

from build123d import Box, Cylinder, Plane, Polygon, Pos, Rot, extrude, export_step, mirror

from bracketlab.layout import Layout, arc_travel_mm
from bracketlab.stamp import EXPORT_TIMESTAMP

# A hair of overlap lets neighboring segments fuse into one solid.
_OVERLAP_MM = 0.05
_BEND_STEPS = 24


def write_step(layout: Layout, path: Path) -> None:
    solid = formed_solid(layout)
    if len(solid.solids()) != 1:
        raise RuntimeError(f"Expected one solid, got {len(solid.solids())}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    export_step(solid, path, timestamp=EXPORT_TIMESTAMP)


def formed_solid(layout: Layout):
    thickness = layout.thickness_mm
    width = layout.web_width_mm
    tangent = layout.x_tangent_mm

    web = Pos(0, 0, thickness / 2) * Box(2 * (tangent + _OVERLAP_MM), width, thickness)
    right = _arm_solid(layout)
    part = web + right + mirror(right, about=Plane.YZ)
    for hole in layout.holes_for("center"):
        part = part - (
            Pos(hole.plan_x_mm, 0, thickness / 2) * Cylinder(hole.diameter_mm / 2, thickness + 4)
        )
    return part


def _arm_solid(layout: Layout):
    """Right-hand arm: 140 degree prebend, slope, square rise, level ear."""
    thickness = layout.thickness_mm
    radius = layout.inside_bend_radius_mm
    neutral = layout.neutral_radius_mm
    width = layout.ear_diameter_mm
    deflection = layout.bend_angle_deg
    fold = layout.end_fold_deg

    # Mid-plane stations. Heading 0 is +X, positive heading rises toward +Z.
    x = layout.x_tangent_mm
    z = thickness / 2
    heading = 0.0
    pieces = []

    pieces.append(_bend_solid(x, z, heading, deflection, radius, thickness, width))
    dx, rise = arc_travel_mm(heading, heading + deflection, neutral)
    x, z, heading = x + dx, z + rise, heading + deflection

    pieces.append(_straight_solid(x, z, heading, layout.slope_mm, thickness, width))
    x += layout.slope_mm * math.cos(math.radians(heading))
    z += layout.slope_mm * math.sin(math.radians(heading))

    pieces.append(_bend_solid(x, z, heading, fold - deflection, radius, thickness, width))
    dx, rise = arc_travel_mm(heading, fold, neutral)
    x, z, heading = x + dx, z + rise, fold

    pieces.append(_straight_solid(x, z, heading, layout.riser_mm, thickness, width))
    x += layout.riser_mm * math.cos(math.radians(heading))
    z += layout.riser_mm * math.sin(math.radians(heading))

    pieces.append(_bend_solid(x, z, heading, -fold, radius, thickness, width))
    dx, rise = arc_travel_mm(heading, 0.0, neutral)
    x, z, heading = x + dx, z + rise, 0.0

    ear = _ear_solid(layout, x, z)
    solid = ear
    for piece in pieces:
        if piece is not None:
            solid = solid + piece
    return solid


def _straight_solid(x: float, z: float, heading_deg: float, length: float, thickness: float, width: float):
    if length <= 1e-6:
        return None
    heading = math.radians(heading_deg)
    cx = x + (length / 2) * math.cos(heading)
    cz = z + (length / 2) * math.sin(heading)
    body = Box(length + 2 * _OVERLAP_MM, width, thickness)
    # Negative Y rotation lifts the +X end.
    return Pos(cx, 0, cz) * Rot(0, -heading_deg, 0) * body


def _ear_solid(layout: Layout, start_x: float, mid_z: float):
    """Flat ear pad, parallel to the web, with the tap hole already cut."""
    thickness = layout.thickness_mm
    width = layout.ear_diameter_mm
    radius = layout.ear_radius_mm
    hole_x = layout.span_mm / 2
    start = start_x - _OVERLAP_MM
    body = Pos((start + hole_x) / 2, 0, mid_z) * Box(hole_x - start, width, thickness)
    tip = Pos(hole_x + radius / 2, 0, mid_z) * Box(radius, max(width - 2 * radius, 0.01), thickness)
    corner_y = width / 2 - radius
    corners = (
        Pos(hole_x, corner_y, mid_z) * Cylinder(radius, thickness)
        + Pos(hole_x, -corner_y, mid_z) * Cylinder(radius, thickness)
    )
    ear = body + tip + corners
    hole = Pos(hole_x, 0, mid_z) * Cylinder(layout.ear_hole_diameter_mm / 2, thickness + 4)
    return ear - hole


def _bend_solid(
    x: float,
    z: float,
    heading_deg: float,
    delta_deg: float,
    inside_radius: float,
    thickness: float,
    width: float,
):
    """Annular sector whose mid-plane starts at (x, z) on the given heading."""
    if abs(delta_deg) < 1e-9:
        raise ValueError("Bend deflection must be non-zero.")
    heading = math.radians(heading_deg)
    neutral = inside_radius + thickness / 2
    outer = inside_radius + thickness
    if delta_deg > 0:
        # Upward turn: bend center sits above the sheet.
        cx = x - neutral * math.sin(heading)
        cz = z + neutral * math.cos(heading)
        inner_r = inside_radius
        outer_r = outer
        sign = 1.0
    else:
        # Level fold: bend center sits on the outside of the turn back to flat.
        cx = x + neutral * math.sin(heading)
        cz = z - neutral * math.cos(heading)
        inner_r = outer
        outer_r = inside_radius
        sign = -1.0
    start = heading_deg
    end = heading_deg + delta_deg
    inner_pts = _arc_points(cx, cz, inner_r, start, end, sign)
    outer_pts = _arc_points(cx, cz, outer_r, end, start, sign)
    face = Polygon(*[(px, pz) for px, pz in inner_pts + outer_pts])
    bend = extrude(face, amount=width / 2, both=True)
    return Rot(90, 0, 0) * bend


def _arc_points(cx: float, cz: float, radius: float, start_deg: float, end_deg: float, sign: float):
    steps = _BEND_STEPS
    points = []
    for step in range(steps + 1):
        heading = math.radians(start_deg + (end_deg - start_deg) * step / steps)
        points.append((
            cx + sign * radius * math.sin(heading),
            cz - sign * radius * math.cos(heading),
        ))
    return points
