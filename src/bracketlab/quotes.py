"""Paste-ready quote notes for SendCutSend and PCBWay."""

from __future__ import annotations

from bracketlab.dfm import DfmReport
from bracketlab.layout import Layout


def _mm(value: float) -> str:
    return f"{value:.3f}"


def _header(layout: Layout, *, chipset: str, order_ready: bool, unverified: list[str]) -> list[str]:
    ready = "yes" if order_ready else "NO"
    lines = [
        f"Part: NH-L9i fastening bar, one of a pair. Chipset {chipset}.",
        "Quantity: 2 (the two bars are identical).",
        f"Order ready: {ready}.",
    ]
    if unverified:
        lines.append("Unverified dimensions: " + ", ".join(unverified) + ".")
        lines.append("Measure those on the stock bar, update the cooler YAML, and rebuild before ordering.")
    lines.extend(
        [
            f"Formed end-hole span: {_mm(layout.span_mm)} mm. This is the motherboard pitch the bar spans.",
            f"Center-hole spacing: {_mm(layout.center_spacing_mm)} mm. This bolts to the heatsink and does not change.",
            f"Flat blank: {_mm(layout.flat_length_mm)} x {_mm(layout.flat_width_mm)} mm.",
            "The flat hole distance is longer than the formed span because of the bend allowance.",
            "Bend: 4 (two each side). The flat blank is a dogleg. Each arm is cut at an angle in the plane of the web, then the end folds square and the ear rises.",
            f"Plan angle: {_mm(layout.included_bend_deg)} deg included, "
            f"{_mm(layout.bend_angle_deg)} deg turn. Ear holes sit {_mm(layout.ear_offset_mm)} mm off the web.",
            f"End fold: {_mm(layout.end_fold_deg)} deg. Ear pad parallel to the web, "
            f"raised {_mm(layout.ear_height_mm)} mm.",
            f"Inside bend radius modeled: {_mm(layout.inside_bend_radius_mm)} mm. K-factor {_mm(layout.k_factor)}.",
            "Ear-hole axis is perpendicular to the ear pad and vertical.",
            f"Sheet thickness {_mm(layout.thickness_mm)} mm is thicker than the stock stamping. "
            "Check NH-L9i NM-IBT4 screw engagement before ordering.",
        ]
    )
    return lines


def sendcutsend_quote(
    layout: Layout,
    *,
    chipset: str,
    dfm: DfmReport,
    order_ready: bool,
    unverified: list[str],
    countersink_side: str,
    warnings: list[str],
) -> str:
    lines = ["SendCutSend quote", ""]
    lines.extend(_header(layout, chipset=chipset, order_ready=order_ready, unverified=unverified))
    lines.extend(
        [
            "",
            "Material: 5052-H32 aluminum",
            f"Thickness: {_mm(layout.thickness_mm)} mm"
            + (" (0.125 in catalog thickness)" if abs(layout.thickness_mm - 3.175) < 1e-3 else ""),
            "Preferred upload: bracket-flat.dxf",
            "Alternate upload: bracket.step",
            "Units: millimeters",
            "Dashed lines in the DXF are bend centers. Confirm 4 bends, the plan dogleg, and flat ear pads in the 3D preview.",
            "The modeled inside radius is smaller than the published 0.125 in shop radius, "
            "so the square fold can land on the 6.22 mm ear rise. A shop-formed bar will open that rise.",
            "",
            "Holes in the file are plain through-holes. Select the services below; do not expect threads or countersinks in the CAD.",
            f"Inner pair, {_mm(layout.center_spacing_mm)} mm apart: 90 degree countersink for M3.",
            f"  Drawn minor: {_mm(layout.center_hole_diameter_mm)} mm.",
            f"  Major: {_mm(layout.countersink_major_diameter_mm)} mm (do not draw it).",
            f"  Depth: {_mm(dfm.countersink_depth_mm)} mm.",
            f"  Side: {countersink_side.strip()}",
            f"Outer pair, {_mm(layout.span_mm)} mm apart in the formed part: tap M3 x 0.5, through.",
            f"  Drawn diameter: {_mm(layout.ear_hole_diameter_mm)} mm. The tap service may resize this to the M3 tap drill.",
            "",
            "Services: bending, countersinking (inner pair), tapping (outer pair).",
        ]
    )
    if warnings:
        lines.extend(["", "Warnings:"])
        lines.extend(f"- {warning}" for warning in warnings)
    return "\n".join(lines) + "\n"


def pcbway_quote(
    layout: Layout,
    *,
    chipset: str,
    dfm: DfmReport,
    order_ready: bool,
    unverified: list[str],
    countersink_side: str,
    warnings: list[str],
) -> str:
    lines = ["PCBWay sheet-metal quote", ""]
    lines.extend(_header(layout, chipset=chipset, order_ready=order_ready, unverified=unverified))
    lines.extend(
        [
            "",
            "Process: sheet metal",
            "Material: mild steel (change this on the form if you want stainless or aluminum)",
            f"Thickness: {_mm(layout.thickness_mm)} mm",
            "Files: bracket.step (one formed solid, plain holes), bracket-flat.dxf, bracket-drawing.pdf",
            "The STEP uses a formed radius small enough for the 6.22 mm square fold. "
            "The published SendCutSend 5052 0.125 in radius is larger and will open that rise.",
            "",
            "Do your parts need threads? Yes.",
            f"  2 x M3 x 0.5 through tap on the outer holes (formed span {_mm(layout.span_mm)} mm).",
            f"  Pilot drawn in the CAD: {_mm(layout.ear_hole_diameter_mm)} mm.",
            "",
            "Countersink:",
            f"  2 holes, the inner pair at {_mm(layout.center_spacing_mm)} mm.",
            f"  Pilot diameter: {_mm(layout.center_hole_diameter_mm)} mm.",
            f"  Countersink diameter: {_mm(layout.countersink_major_diameter_mm)} mm.",
            "  Angle: 90 deg.",
            f"  Depth: {_mm(dfm.countersink_depth_mm)} mm.",
            f"  Side: {countersink_side.strip()}",
            "",
            f"Bends: 4, end folds {_mm(layout.end_fold_deg)} deg, inside radius {_mm(layout.inside_bend_radius_mm)} mm, ear pads parallel to the web.",
            f"Plan turn: {_mm(layout.included_bend_deg)} deg included. The arms angle away from the web.",
        ]
    )
    if warnings:
        lines.extend(["", "Warnings:"])
        lines.extend(f"- {warning}" for warning in warnings)
    return "\n".join(lines) + "\n"
