"""Formed sheet solid with plain holes. Threads and countersinks stay in the quote."""

from __future__ import annotations

import math
from pathlib import Path

from build123d import Box, Cylinder, Plane, Polygon, Pos, Rot, extrude, export_step, mirror

from bracketlab.layout import Layout
from bracketlab.stamp import EXPORT_TIMESTAMP

# A hair of overlap lets the web, bend, and ear fuse into one solid.
_OVERLAP_MM = 0.05
_BEND_STEPS = 32


def write_step(layout: Layout, path: Path) -> None:
    solid = formed_solid(layout)
    if len(solid.solids()) != 1:
        raise RuntimeError(f"Expected one solid, got {len(solid.solids())}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    export_step(solid, path, timestamp=EXPORT_TIMESTAMP)


def formed_solid(layout: Layout):
    thickness = layout.thickness_mm
    width = layout.web_width_mm
    radius = layout.inside_bend_radius_mm
    tangent = layout.x_tangent_mm
    angle = layout.bend_angle_deg

    web = Pos(0, 0, thickness / 2) * Box(2 * (tangent + _OVERLAP_MM), width, thickness)
    bend = _bend_solid(layout)
    ear = _ear_solid(layout)
    # Ears bend down. The inside radius sits under the bottom face.
    pivot = (tangent, 0.0, -radius)
    ear = _about(pivot, angle, ear)
    part = web + bend + mirror(bend, about=Plane.YZ) + ear + mirror(ear, about=Plane.YZ)
    for hole in layout.holes_for("center"):
        part = part - (
            Pos(hole.plan_x_mm, 0, thickness / 2) * Cylinder(hole.diameter_mm / 2, thickness + 4)
        )
    return part


def _ear_solid(layout: Layout):
    """Straight flange, still in the flat, with the tap hole already cut."""
    thickness = layout.thickness_mm
    width = layout.ear_diameter_mm
    radius = layout.ear_radius_mm
    tangent = layout.x_tangent_mm
    flange = layout.flange_mm
    hole_x = tangent + flange
    start = tangent - _OVERLAP_MM
    # Square inner end so the ear meets the bend, rounded outer corners.
    body = Pos((start + hole_x) / 2, 0, thickness / 2) * Box(hole_x - start, width, thickness)
    tip = Pos(hole_x + radius / 2, 0, thickness / 2) * Box(radius, max(width - 2 * radius, 0.01), thickness)
    corner_y = width / 2 - radius
    corners = (
        Pos(hole_x, corner_y, thickness / 2) * Cylinder(radius, thickness)
        + Pos(hole_x, -corner_y, thickness / 2) * Cylinder(radius, thickness)
    )
    ear = body + tip + corners
    hole = Pos(hole_x, 0, thickness / 2) * Cylinder(layout.ear_hole_diameter_mm / 2, thickness + 4)
    return ear - hole


def _bend_solid(layout: Layout):
    """Annular sector for a downward bend, extruded across the ear."""
    radius = layout.inside_bend_radius_mm
    thickness = layout.thickness_mm
    tangent = layout.x_tangent_mm
    angle = layout.bend_angle_deg
    center_z = -radius
    # Inside face starts on the bottom of the web and turns down.
    inner = _arc_points(tangent, center_z, radius, 90, 90 - angle, _BEND_STEPS)
    outer = _arc_points(tangent, center_z, radius + thickness, 90 - angle, 90, _BEND_STEPS)
    face = Polygon(*[(x, z) for x, z in inner + outer])
    bend = extrude(face, amount=layout.ear_diameter_mm / 2, both=True)
    return Rot(90, 0, 0) * bend


def _arc_points(cx: float, cz: float, radius: float, start_deg: float, end_deg: float, steps: int):
    points = []
    for step in range(steps + 1):
        angle = math.radians(start_deg + (end_deg - start_deg) * step / steps)
        points.append((cx + radius * math.cos(angle), cz + radius * math.sin(angle)))
    return points


def _about(pivot: tuple[float, float, float], angle_deg: float, shape):
    # Positive Y rotation drops the +X end of the flange.
    return Pos(*pivot) * Rot(0, angle_deg, 0) * Pos(-pivot[0], -pivot[1], -pivot[2]) * shape
