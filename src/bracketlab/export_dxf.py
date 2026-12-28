"""Flat DXF with a closed outline, plain holes, and dashed bend-center lines."""

from __future__ import annotations

import math
from pathlib import Path

import ezdxf

from bracketlab.layout import Layout

# Bulge for a 90 degree arc. Positive bulge is counter-clockwise.
_QUARTER_BULGE = math.tan(math.pi / 8)


def write_dxf(layout: Layout, path: Path) -> None:
    # Freeze header dates, GUIDs, and the ezdxf version stamp so a rebuild matches.
    # The flag has to be set before the document is created. The created-by stamp
    # is written at that moment, and save only refreshes the written-by stamp.
    ezdxf.options.write_fixed_meta_data_for_testing = True
    try:
        _write_dxf(layout, path)
    finally:
        ezdxf.options.write_fixed_meta_data_for_testing = False


def outline_points(layout: Layout) -> list[tuple[float, float, float]]:
    """Closed blank. The web stays narrow and each ear is a wider rounded tab.

    Points are (x, y, bulge). The bulge belongs to the segment that starts here.
    """
    half_hole = layout.flat_hole_x_mm
    half_web = layout.web_width_mm / 2
    half_ear = layout.ear_diameter_mm / 2
    radius = layout.ear_radius_mm
    tangent = layout.x_tangent_mm
    tip = half_hole + radius
    corner = half_ear - radius
    # Clockwise outline, starting on the top of the web.
    return [
        (-tangent, half_web, 0),
        (tangent, half_web, 0),
        (tangent, half_ear, 0),
        (half_hole, half_ear, -_QUARTER_BULGE),
        (tip, corner, 0),
        (tip, -corner, -_QUARTER_BULGE),
        (half_hole, -half_ear, 0),
        (tangent, -half_ear, 0),
        (tangent, -half_web, 0),
        (-tangent, -half_web, 0),
        (-tangent, -half_ear, 0),
        (-half_hole, -half_ear, -_QUARTER_BULGE),
        (-tip, -corner, 0),
        (-tip, corner, -_QUARTER_BULGE),
        (-half_hole, half_ear, 0),
        (-tangent, half_ear, 0),
    ]


def _write_dxf(layout: Layout, path: Path) -> None:
    document = ezdxf.new("R2010", setup=True)
    document.units = ezdxf.units.MM
    if "BEND" not in document.linetypes:
        document.linetypes.add(
            "BEND",
            pattern=[3.5, 2.5, -1.0],
            description="Bend center __ __ __",
        )
    model = document.modelspace()
    model.add_lwpolyline(
        outline_points(layout),
        format="xyb",
        close=True,
        dxfattribs={"layer": "0"},
    )
    for hole in layout.holes:
        model.add_circle(
            (hole.flat_x_mm, 0.0),
            hole.diameter_mm / 2,
            dxfattribs={"layer": "0"},
        )
    half_ear = layout.ear_diameter_mm / 2
    for bend_x in (-layout.bend_flat_x_mm, layout.bend_flat_x_mm):
        model.add_line(
            (bend_x, -half_ear),
            (bend_x, half_ear),
            dxfattribs={"layer": "0", "linetype": "BEND"},
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    document.saveas(path)
