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


def ear_start_mm(layout: Layout, formed: bool = False) -> float:
    """Distance from the plan kink to the start of the wider ear pad."""
    if formed:
        return layout.straight_mm + 2 * layout.neutral_radius_mm
    return (
        layout.straight_mm
        + layout.bends[0].allowance_mm
        + layout.riser_mm
        + layout.bends[1].allowance_mm
    )


def outline_points(layout: Layout, formed: bool = False) -> list[tuple[float, float, float]]:
    """Closed dogleg blank. The web stays narrow and each ear is a wider rounded tab.

    Points are (x, y, bulge). The bulge belongs to the segment that starts here.
    Both arms turn toward +Y, matching the stock bar.
    """
    half_web = layout.web_width_mm / 2
    half_ear = layout.ear_diameter_mm / 2
    radius = layout.ear_radius_mm
    corner = half_ear - radius
    start = ear_start_mm(layout, formed=formed)
    if formed:
        right_hole = layout.holes_for("ear")[1]
        left_hole = layout.holes_for("ear")[0]
        right = right_hole
        left = left_hole
        right_xy = (right.plan_x_mm, right.plan_y_mm)
        left_xy = (left.plan_x_mm, left.plan_y_mm)
    else:
        right = layout.holes_for("ear")[1]
        left = layout.holes_for("ear")[0]
        right_xy = (right.flat_x_mm, right.flat_y_mm)
        left_xy = (left.flat_x_mm, left.flat_y_mm)
    turn = math.radians(layout.plan_turn_deg)

    def heading_of(side: str) -> float:
        return turn if side == "right" else math.pi - turn

    def arm_edge(distance: float, across: float, side: str) -> tuple[float, float]:
        """Point on an arm edge. Positive across is the +Y side of the arm."""
        heading = heading_of(side)
        sign = 1.0 if side == "right" else -1.0
        # Left of the heading points toward +Y on the right arm and toward -Y
        # on the left arm, so the left arm flips the offset.
        offset = across if side == "right" else -across
        cx = sign * layout.x_kink_mm + distance * math.cos(heading)
        cy = distance * math.sin(heading)
        return (cx - offset * math.sin(heading), cy + offset * math.cos(heading))

    def ear_point(side: str, along: float, across: float) -> tuple[float, float]:
        hole = right_xy if side == "right" else left_xy
        heading = heading_of(side)
        offset = across if side == "right" else -across
        return (
            hole[0] + along * math.cos(heading) - offset * math.sin(heading),
            hole[1] + along * math.sin(heading) + offset * math.cos(heading),
        )

    # Each ear is a rounded tab. The hole sits at the start of the corner arcs,
    # and the tip extends one corner radius past the hole.
    r_upper_side = ear_point("right", 0, half_ear)
    r_upper_tip = ear_point("right", radius, corner)
    r_lower_tip = ear_point("right", radius, -corner)
    r_lower_side = ear_point("right", 0, -half_ear)
    l_lower_side = ear_point("left", 0, -half_ear)
    l_lower_tip = ear_point("left", radius, -corner)
    l_upper_tip = ear_point("left", radius, corner)
    l_upper_side = ear_point("left", 0, half_ear)

    # Clockwise outline, starting at the top of the web's left kink.
    # A negative bulge turns each corner clockwise, out around the ear.
    return [
        (-layout.x_kink_mm, half_web, 0),
        (layout.x_kink_mm, half_web, 0),
        (*arm_edge(start, half_web, "right"), 0),
        (*arm_edge(start, half_ear, "right"), 0),
        (*r_upper_side, -_QUARTER_BULGE),
        (*r_upper_tip, 0),
        (*r_lower_tip, -_QUARTER_BULGE),
        (*r_lower_side, 0),
        (*arm_edge(start, -half_ear, "right"), 0),
        (*arm_edge(start, -half_web, "right"), 0),
        (layout.x_kink_mm, -half_web, 0),
        (-layout.x_kink_mm, -half_web, 0),
        (*arm_edge(start, -half_web, "left"), 0),
        (*arm_edge(start, -half_ear, "left"), 0),
        (*l_lower_side, -_QUARTER_BULGE),
        (*l_lower_tip, 0),
        (*l_upper_tip, -_QUARTER_BULGE),
        (*l_upper_side, 0),
        (*arm_edge(start, half_ear, "left"), 0),
        (*arm_edge(start, half_web, "left"), 0),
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
