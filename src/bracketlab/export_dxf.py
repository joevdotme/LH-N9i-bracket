"""Flat DXF with a closed outline, plain holes, and dashed bend-center lines."""

from __future__ import annotations

import math
from pathlib import Path

import ezdxf

from bracketlab.layout import Layout

# Bulge for a 180 degree arc. Positive bulge is counter-clockwise.
_SEMICIRCLE_BULGE = 1.0


def write_dxf(layout: Layout, path: Path) -> None:
    # Freeze header dates, GUIDs, and the ezdxf version stamp so a rebuild matches.
    # The flag has to be set before the document is created. The created-by stamp
    # is written at that moment, and save only refreshes the written-by stamp.
    ezdxf.options.write_fixed_meta_data_for_testing = True
    try:
        _write_dxf(layout, path)
    finally:
        ezdxf.options.write_fixed_meta_data_for_testing = False


def outline_points(layout: Layout, formed: bool = False) -> list[tuple[float, float, float]]:
    """Closed dogleg blank. The bar keeps the web width through every turn and lift.

    Points are (x, y, bulge). The bulge belongs to the segment that starts here.
    Both arms turn toward +Y, matching the stock bar. Each end is a semicircle
    of the same width, centered on the ear hole.
    """
    half = layout.web_width_mm / 2
    if formed:
        right = layout.holes_for("ear")[1]
        left = layout.holes_for("ear")[0]
        right_xy = (right.plan_x_mm, right.plan_y_mm)
        left_xy = (left.plan_x_mm, left.plan_y_mm)
    else:
        right = layout.holes_for("ear")[1]
        left = layout.holes_for("ear")[0]
        right_xy = (right.flat_x_mm, right.flat_y_mm)
        left_xy = (left.flat_x_mm, left.flat_y_mm)
    turn = math.radians(layout.plan_turn_deg)

    def side_point(hole: tuple[float, float], heading: float, across: float) -> tuple[float, float]:
        return (
            hole[0] - across * math.sin(heading),
            hole[1] + across * math.cos(heading),
        )

    def miter(web_y: float, heading: float, kink_x: float) -> tuple[float, float]:
        """Where a horizontal web edge meets the parallel arm edge."""
        # Arm edge: the kink, offset square to the arm, then along the arm.
        origin_x = kink_x - web_y * math.sin(heading)
        origin_y = web_y * math.cos(heading)
        travel = (web_y - origin_y) / math.sin(heading)
        return (origin_x + travel * math.cos(heading), web_y)

    right_upper = miter(half, turn, layout.x_kink_mm)
    right_lower = miter(-half, turn, layout.x_kink_mm)
    left_upper = (-right_upper[0], right_upper[1])
    left_lower = (-right_lower[0], right_lower[1])
    right_head = turn
    left_head = math.pi - turn
    # Across is left of the heading. On the right arm that is the +Y edge.
    # On the left arm the heading points up and left, so left of the heading
    # is the -Y edge.
    r_upper_side = side_point(right_xy, right_head, half)
    r_lower_side = side_point(right_xy, right_head, -half)
    l_lower_side = side_point(left_xy, left_head, half)
    l_upper_side = side_point(left_xy, left_head, -half)

    # Clockwise outline. A negative bulge is the clockwise semicircle around each tip.
    return [
        (*left_upper, 0),
        (*right_upper, 0),
        (*r_upper_side, -_SEMICIRCLE_BULGE),
        (*r_lower_side, 0),
        (*right_lower, 0),
        (*left_lower, 0),
        (*l_lower_side, -_SEMICIRCLE_BULGE),
        (*l_upper_side, 0),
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
            (hole.flat_x_mm, hole.flat_y_mm),
            hole.diameter_mm / 2,
            dxfattribs={"layer": "0"},
        )
    for start, end in layout.bend_lines():
        model.add_line(start, end, dxfattribs={"layer": "0", "linetype": "BEND"})
    path.parent.mkdir(parents=True, exist_ok=True)
    document.saveas(path)
