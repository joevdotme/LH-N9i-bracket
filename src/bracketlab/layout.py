"""Hole layout for one NH-L9i fastening bar.

The center holes stay on the heatsink. The end holes move with the motherboard
pitch the bar spans. Each arm bends before the end, then the end folds square
so the ear pad stays parallel to the web. The flat blank is longer than the
formed span by the bend allowances.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

INCH_MM = 25.4
FIT_TOLERANCE_MM = 0.05
# Extra flat distance past the shop's bend-to-hole minimum so a preset is not
# sitting on the die line.
FLANGE_MARGIN_MM = 0.5
# Included angle of the bend before each end is raised. The sheet turns by
# 180 minus this angle.
STOCK_INCLUDED_BEND_DEG = 140.0
# The raised end folds square, so the ear pad stays parallel to the web.
END_FOLD_DEG = 90.0


class FitError(Exception):
    """The heatsink spacing does not match either side of the hole pattern."""


@dataclass(frozen=True)
class Hole:
    role: str
    side: str
    plan_x_mm: float
    plan_z_mm: float
    flat_x_mm: float
    diameter_mm: float
    operation: str


@dataclass(frozen=True)
class Bend:
    """One bend on the right-hand arm. The left arm mirrors it."""

    name: str
    deflection_deg: float
    flat_x_mm: float
    allowance_mm: float


@dataclass(frozen=True)
class Layout:
    span_mm: float
    center_spacing_mm: float
    orthogonal_pitch_mm: float
    arm_mm: float
    thickness_mm: float
    web_width_mm: float
    ear_diameter_mm: float
    bend_angle_deg: float
    included_bend_deg: float
    end_fold_deg: float
    inside_bend_radius_mm: float
    k_factor: float
    bend_allowance_mm: float
    x_tangent_mm: float
    flange_mm: float
    slope_mm: float
    riser_mm: float
    ear_height_mm: float
    center_hole_diameter_mm: float
    countersink_major_diameter_mm: float
    countersink_angle_deg: float
    ear_hole_diameter_mm: float
    bends: tuple[Bend, ...]
    holes: tuple[Hole, ...]

    @property
    def neutral_radius_mm(self) -> float:
        return self.inside_bend_radius_mm + self.thickness_mm / 2

    @property
    def flat_hole_x_mm(self) -> float:
        return self.holes_for("ear")[1].flat_x_mm

    @property
    def flat_length_mm(self) -> float:
        return 2 * (self.flat_hole_x_mm + self.ear_radius_mm)

    @property
    def flat_width_mm(self) -> float:
        return self.ear_diameter_mm

    @property
    def ear_radius_mm(self) -> float:
        """End radius of the ear. Capped by the flange so the arc clears the bend."""
        return min(self.ear_diameter_mm / 2, self.flange_mm)

    @property
    def bend_flat_x_mm(self) -> float:
        """Distance from the blank center to the first bend-center line."""
        return self.bends[0].flat_x_mm

    @property
    def bend_flat_positions_mm(self) -> tuple[float, ...]:
        right = tuple(bend.flat_x_mm for bend in self.bends)
        left = tuple(-bend.flat_x_mm for bend in reversed(self.bends))
        return left + right

    def holes_for(self, role: str) -> tuple[Hole, ...]:
        return tuple(hole for hole in self.holes if hole.role == role)


def choose_span(holes_mm: tuple[float, float], orthogonal_mm: float) -> float:
    """Pick the pitch the bar spans.

    One side of the pattern has to equal the distance the heatsink already
    holds the two bars apart. The bar is cut to the other side.
    """
    left, right = holes_mm
    left_matches = abs(left - orthogonal_mm) <= FIT_TOLERANCE_MM
    right_matches = abs(right - orthogonal_mm) <= FIT_TOLERANCE_MM
    if left_matches and right_matches:
        return left
    if left_matches:
        return right
    if right_matches:
        return left
    raise FitError(
        f"Neither {left:g} mm nor {right:g} mm matches the heatsink spacing of "
        f"{orthogonal_mm:g} mm. The bar spans one pitch and the heatsink sets "
        f"the distance between the two bars. Re-run with SPAN=<mm> to force "
        f"the spanned pitch, or ORTHOGONAL=<mm> if the cooler holds the bars "
        f"a different distance apart."
    )


def pattern_warnings(
    holes_mm: tuple[float, float],
    span_mm: float,
    orthogonal_mm: float,
) -> list[str]:
    left, right = holes_mm

    def near(value: float, target: float) -> bool:
        return abs(value - target) <= FIT_TOLERANCE_MM

    warnings: list[str] = []
    if not any(near(hole, span_mm) for hole in holes_mm):
        warnings.append(
            f"The bar span {span_mm:g} mm is not a pitch of this hole pattern "
            f"({left:g} x {right:g} mm)."
        )
    if not any(near(hole, orthogonal_mm) for hole in holes_mm):
        warnings.append(
            f"The heatsink holds the two bars {orthogonal_mm:g} mm apart, and "
            f"neither pitch of {left:g} x {right:g} mm matches that distance."
        )
    uncovered = [hole for hole in holes_mm if not near(hole, span_mm) and not near(hole, orthogonal_mm)]
    if uncovered:
        listed = " and ".join(f"{hole:g} mm" for hole in uncovered)
        warnings.append(
            f"Pitch {listed} is not covered by the bar span or the heatsink spacing."
        )
    if abs(left - right) > FIT_TOLERANCE_MM and near(span_mm, orthogonal_mm):
        warnings.append(
            "The bar span and the heatsink spacing are the same, so the other "
            "side of this rectangular pattern is uncovered."
        )
    return warnings


def bend_allowance_mm(deflection_deg: float, inside_radius_mm: float, k_factor: float, thickness_mm: float) -> float:
    return math.radians(deflection_deg) * (inside_radius_mm + k_factor * thickness_mm)


def arc_travel_mm(start_deg: float, end_deg: float, radius_mm: float) -> tuple[float, float]:
    """Mid-plane travel while the heading changes. Heading 0 is along +X, positive turns up.

    Returns (dx, rise), where rise is positive when the end is higher than the start.
    """
    start = math.radians(start_deg)
    end = math.radians(end_deg)
    if end_deg >= start_deg:
        dx = radius_mm * (math.sin(end) - math.sin(start))
        rise = radius_mm * (math.cos(start) - math.cos(end))
    else:
        # The level fold turns back toward +X and keeps climbing until the pad is flat.
        dx = radius_mm * (math.sin(start) - math.sin(end))
        rise = radius_mm * (math.cos(end) - math.cos(start))
    return dx, rise


def formed_radius_for_rise(
    ear_height_mm: float,
    thickness_mm: float,
    riser_mm: float,
    slope_mm: float,
    deflection_deg: float,
) -> float:
    """Inside radius that lands the measured rise with the stock slope and riser.

    The three bends on one arm raise the mid-plane by twice the mid-plane radius.
    The slope and the straight riser make up the rest of the 6.22 mm rise.
    """
    slope_rise = slope_mm * math.sin(math.radians(deflection_deg))
    radius = (ear_height_mm - slope_rise - riser_mm) / 2 - thickness_mm / 2
    if radius <= 0:
        raise ValueError(
            f"Ear rise {ear_height_mm:g} mm is too small for a square fold in "
            f"{thickness_mm:g} mm sheet with a {slope_mm:g} mm slope and a {riser_mm:g} mm riser."
        )
    return radius


def solve(
    *,
    span_mm: float,
    center_spacing_mm: float,
    orthogonal_pitch_mm: float,
    bend_angle_deg: float,
    web_width_mm: float,
    ear_diameter_mm: float,
    thickness_mm: float,
    inside_bend_radius_mm: float,
    k_factor: float,
    bend_clearance_mm: float,
    center_hole_diameter_mm: float,
    countersink_major_diameter_mm: float,
    countersink_angle_deg: float,
    ear_hole_diameter_mm: float,
    ear_height_mm: float | None = None,
    included_bend_deg: float = STOCK_INCLUDED_BEND_DEG,
    end_fold_deg: float = END_FOLD_DEG,
    slope_mm: float | None = None,
    riser_mm: float | None = None,
) -> Layout:
    if span_mm <= 0 or center_spacing_mm <= 0:
        raise ValueError("Span and center spacing must be positive.")
    if center_spacing_mm >= span_mm:
        raise ValueError(
            "Center spacing must stay smaller than the spanned pitch so each arm has length."
        )
    if ear_height_mm is None or ear_height_mm <= 0:
        raise ValueError("Ear rise must be a positive height off the web.")
    if not 90 < included_bend_deg < 180:
        raise ValueError("Included bend angle must be between 90 and 180 degrees.")
    if not 0 < end_fold_deg <= 90:
        raise ValueError("End fold must be between 0 and 90 degrees.")
    if min(thickness_mm, web_width_mm, ear_diameter_mm, inside_bend_radius_mm) <= 0:
        raise ValueError("Thickness, width, ear diameter, and bend radius must be positive.")
    if ear_diameter_mm + 1e-9 < web_width_mm:
        raise ValueError("Ear diameter must be at least the web width.")
    if k_factor <= 0 or k_factor >= 1:
        raise ValueError("K-factor must be between 0 and 1.")

    # The bend before the end turns the sheet by 180 minus the included angle.
    deflection = 180.0 - included_bend_deg
    if abs(bend_angle_deg - deflection) > 0.05:
        raise ValueError(
            f"Bend deflection {bend_angle_deg:g} deg does not match the "
            f"{included_bend_deg:g} deg included angle."
        )
    if not 0 < deflection < end_fold_deg:
        raise ValueError("The bend before the end must turn less than the end fold.")

    radius = inside_bend_radius_mm
    neutral = radius + thickness_mm / 2
    allowances = (
        bend_allowance_mm(deflection, radius, k_factor, thickness_mm),
        bend_allowance_mm(end_fold_deg - deflection, radius, k_factor, thickness_mm),
        bend_allowance_mm(end_fold_deg, radius, k_factor, thickness_mm),
    )
    bend_dx = 0.0
    bend_rise = 0.0
    for start, end in ((0.0, deflection), (deflection, end_fold_deg), (end_fold_deg, 0.0)):
        dx, rise = arc_travel_mm(start, end, neutral)
        bend_dx += dx
        bend_rise += rise
    if bend_rise >= ear_height_mm - 1e-9:
        raise ValueError(
            f"The bends alone rise {bend_rise:.3f} mm, which is not less than the "
            f"{ear_height_mm:.3f} mm ear rise. Use a smaller formed radius."
        )

    hole_radius = ear_hole_diameter_mm / 2
    flange = bend_clearance_mm + FLANGE_MARGIN_MM + hole_radius - allowances[2] / 2
    flange = max(flange, hole_radius + FLANGE_MARGIN_MM)

    # The slope keeps the 140 degree bend visible before the end folds square.
    remaining = ear_height_mm - bend_rise
    if slope_mm is None:
        slope = min(2.8, remaining / math.sin(math.radians(deflection)) * 0.45)
    else:
        slope = slope_mm
    if slope < 0:
        raise ValueError("Slope length must be positive.")
    slope_rise = slope * math.sin(math.radians(deflection))
    if riser_mm is None:
        riser = remaining - slope_rise
    else:
        riser = riser_mm
        landed = bend_rise + slope_rise + riser
        if abs(landed - ear_height_mm) > 0.02:
            raise ValueError(
                f"The formed path rises {landed:.3f} mm, not the measured {ear_height_mm:.3f} mm."
            )
    if riser < -1e-9:
        raise ValueError("The slope consumed the rise left after the bends.")
    riser = max(riser, 0.0)

    formed_run = (
        bend_dx
        + slope * math.cos(math.radians(deflection))
        + flange
    )
    x_tangent = span_mm / 2 - formed_run
    if x_tangent <= center_spacing_mm / 2:
        raise ValueError(
            "The stepped end does not fit between the center hole and the ear hole. "
            f"The first bend would start at {x_tangent:.3f} mm."
        )

    # Flat stations, measured from the blank center along the developed strip.
    cursor = x_tangent
    bend_flats = []
    for allowance, straight_after in zip(allowances, (slope, riser, 0.0)):
        bend_flats.append(cursor + allowance / 2)
        cursor += allowance + straight_after
    flat_hole = cursor + flange

    half_center = center_spacing_mm / 2
    half_span = span_mm / 2
    web_z = thickness_mm / 2
    # Stock ears sit parallel to the web, raised off the floor.
    ear_z = web_z + ear_height_mm

    holes = (
        Hole("center", "left", -half_center, web_z, -half_center, center_hole_diameter_mm, "countersink"),
        Hole("center", "right", half_center, web_z, half_center, center_hole_diameter_mm, "countersink"),
        Hole("ear", "left", -half_span, ear_z, -flat_hole, ear_hole_diameter_mm, "tap"),
        Hole("ear", "right", half_span, ear_z, flat_hole, ear_hole_diameter_mm, "tap"),
    )
    bends = (
        Bend("prebend", deflection, bend_flats[0], allowances[0]),
        Bend("rise", end_fold_deg - deflection, bend_flats[1], allowances[1]),
        Bend("level", end_fold_deg, bend_flats[2], allowances[2]),
    )
    return Layout(
        span_mm=span_mm,
        center_spacing_mm=center_spacing_mm,
        orthogonal_pitch_mm=orthogonal_pitch_mm,
        arm_mm=(span_mm - center_spacing_mm) / 2,
        thickness_mm=thickness_mm,
        web_width_mm=web_width_mm,
        ear_diameter_mm=ear_diameter_mm,
        bend_angle_deg=deflection,
        included_bend_deg=included_bend_deg,
        end_fold_deg=end_fold_deg,
        inside_bend_radius_mm=radius,
        k_factor=k_factor,
        bend_allowance_mm=sum(allowances),
        x_tangent_mm=x_tangent,
        flange_mm=flange,
        slope_mm=slope,
        riser_mm=riser,
        ear_height_mm=ear_height_mm,
        center_hole_diameter_mm=center_hole_diameter_mm,
        countersink_major_diameter_mm=countersink_major_diameter_mm,
        countersink_angle_deg=countersink_angle_deg,
        ear_hole_diameter_mm=ear_hole_diameter_mm,
        bends=bends,
        holes=holes,
    )
