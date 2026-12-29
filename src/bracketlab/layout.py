"""Hole layout for one NH-L9i fastening bar.

The center holes stay on the heatsink. The end holes move with the motherboard
pitch the bar spans. Each arm turns in the plane of the web, then the end folds
square so the ear pad stays parallel to the web and above it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

INCH_MM = 25.4
FIT_TOLERANCE_MM = 0.05
# Extra flat distance past the shop's bend-to-hole minimum so a preset is not
# sitting on the die line.
FLANGE_MARGIN_MM = 0.5
# Included angle of the plan turn. The arm leaves the web by 180 minus this angle.
STOCK_INCLUDED_BEND_DEG = 140.0
# The raised end folds square, so the ear pad stays parallel to the web.
END_FOLD_DEG = 90.0
# Both ears sit this far off the web centerline, on the same side.
STOCK_EAR_OFFSET_MM = 11.8


class FitError(Exception):
    """The heatsink spacing does not match either side of the hole pattern."""


@dataclass(frozen=True)
class Hole:
    role: str
    side: str
    plan_x_mm: float
    plan_y_mm: float
    plan_z_mm: float
    flat_x_mm: float
    flat_y_mm: float
    diameter_mm: float
    operation: str


@dataclass(frozen=True)
class Bend:
    """One lift fold on the right-hand arm. The left arm mirrors it."""

    name: str
    deflection_deg: float
    flat_x_mm: float
    flat_y_mm: float
    heading_deg: float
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
    x_kink_mm: float
    ear_offset_mm: float
    flange_mm: float
    straight_mm: float
    riser_mm: float
    ear_height_mm: float
    formed_arm_mm: float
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
    def flat_hole_y_mm(self) -> float:
        return self.holes_for("ear")[1].flat_y_mm

    @property
    def flat_length_mm(self) -> float:
        tip = self.ear_radius_mm * math.cos(math.radians(self.plan_turn_deg))
        return 2 * (abs(self.flat_hole_x_mm) + tip)

    @property
    def flat_width_mm(self) -> float:
        tip = self.ear_radius_mm * math.sin(math.radians(self.plan_turn_deg))
        return self.web_width_mm / 2 + self.flat_hole_y_mm + tip + self.ear_diameter_mm / 2

    @property
    def ear_radius_mm(self) -> float:
        """End radius of the ear. Capped by the flange so the arc clears the bend."""
        return min(self.ear_diameter_mm / 2, self.flange_mm)

    @property
    def bend_flat_x_mm(self) -> float:
        """Distance from the blank center to the first lift-fold center, along X."""
        return self.bends[0].flat_x_mm

    @property
    def x_tangent_mm(self) -> float:
        """Where the straight web ends and the plan turn begins."""
        return self.x_kink_mm

    @property
    def plan_turn_deg(self) -> float:
        return self.bend_angle_deg

    def holes_for(self, role: str) -> tuple[Hole, ...]:
        return tuple(hole for hole in self.holes if hole.role == role)

    def arm_point(self, distance_mm: float, side: str = "right") -> tuple[float, float]:
        """Point on an arm centerline, measured from the plan kink along the flat arm."""
        heading = math.radians(self.plan_turn_deg if side == "right" else 180.0 - self.plan_turn_deg)
        sign = 1.0 if side == "right" else -1.0
        return (
            sign * self.x_kink_mm + distance_mm * math.cos(heading),
            distance_mm * math.sin(heading),
        )

    def bend_lines(self) -> tuple[tuple[tuple[float, float], tuple[float, float]], ...]:
        """Bend-center segments across each arm, left arm first."""
        half = self.web_width_mm / 2
        lines = []
        for side, sign in (("left", -1.0), ("right", 1.0)):
            heading = math.radians(self.plan_turn_deg if side == "right" else 180.0 - self.plan_turn_deg)
            nx, ny = -math.sin(heading), math.cos(heading)
            for bend in self.bends:
                cx = sign * bend.flat_x_mm if side == "left" else bend.flat_x_mm
                cy = bend.flat_y_mm
                lines.append(((cx - nx * half, cy - ny * half), (cx + nx * half, cy + ny * half)))
        return tuple(lines)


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
    """Mid-plane travel while the Z heading changes. Heading 0 is flat, positive turns up.

    Returns (along, rise), where rise is positive when the end is higher than the start.
    """
    start = math.radians(start_deg)
    end = math.radians(end_deg)
    if end_deg >= start_deg:
        along = radius_mm * (math.sin(end) - math.sin(start))
        rise = radius_mm * (math.cos(start) - math.cos(end))
    else:
        along = radius_mm * (math.sin(start) - math.sin(end))
        rise = radius_mm * (math.cos(end) - math.cos(start))
    return along, rise


def formed_radius_for_rise(ear_height_mm: float, thickness_mm: float, riser_mm: float) -> float:
    """Inside radius that lands the measured rise with two square folds and a short riser."""
    radius = (ear_height_mm - riser_mm) / 2 - thickness_mm / 2
    if radius <= 0:
        raise ValueError(
            f"Ear rise {ear_height_mm:g} mm is too small for a square fold in "
            f"{thickness_mm:g} mm sheet with a {riser_mm:g} mm riser."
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
    ear_offset_mm: float = STOCK_EAR_OFFSET_MM,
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
    if ear_offset_mm <= 0:
        raise ValueError("Ear offset must be a positive distance off the web centerline.")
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

    # The plan turn is 180 minus the included angle. It is not a lift.
    plan_turn = 180.0 - included_bend_deg
    if abs(bend_angle_deg - plan_turn) > 0.05:
        raise ValueError(
            f"Bend deflection {bend_angle_deg:g} deg does not match the "
            f"{included_bend_deg:g} deg included angle."
        )

    radius = inside_bend_radius_mm
    neutral = radius + thickness_mm / 2
    allowance = bend_allowance_mm(end_fold_deg, radius, k_factor, thickness_mm)
    bend_along = 0.0
    bend_rise = 0.0
    for start, end in ((0.0, end_fold_deg), (end_fold_deg, 0.0)):
        along, rise = arc_travel_mm(start, end, neutral)
        bend_along += along
        bend_rise += rise
    if riser_mm is None:
        riser = ear_height_mm - bend_rise
    else:
        riser = riser_mm
        landed = bend_rise + riser
        if abs(landed - ear_height_mm) > 0.02:
            raise ValueError(
                f"The formed path rises {landed:.3f} mm, not the measured {ear_height_mm:.3f} mm."
            )
    if riser < -1e-9:
        raise ValueError("The square folds consumed the measured ear rise.")
    riser = max(riser, 0.0)

    turn = math.radians(plan_turn)
    formed_arm = ear_offset_mm / math.sin(turn)
    x_kink = span_mm / 2 - ear_offset_mm / math.tan(turn)
    if x_kink <= center_spacing_mm / 2:
        raise ValueError(
            "The plan turn does not fit between the center hole and the ear hole. "
            f"The arm would leave the web at {x_kink:.3f} mm."
        )

    hole_radius = ear_hole_diameter_mm / 2
    flange = bend_clearance_mm + FLANGE_MARGIN_MM + hole_radius - allowance / 2
    flange = max(flange, hole_radius + FLANGE_MARGIN_MM)
    straight = formed_arm - bend_along - flange
    if straight <= 0:
        raise ValueError(
            "The angled arm is too short for the square lift and the ear hole. "
            f"The formed arm is {formed_arm:.3f} mm."
        )

    # Flat stations along the arm, measured from the plan kink.
    rise_flat = straight + allowance / 2
    level_flat = straight + allowance + riser + allowance / 2
    flat_arm = straight + allowance + riser + allowance + flange

    half_center = center_spacing_mm / 2
    half_span = span_mm / 2
    web_z = thickness_mm / 2
    ear_z = web_z + ear_height_mm
    right_hole = _arm_point(x_kink, plan_turn, flat_arm, "right")
    left_hole = _arm_point(x_kink, plan_turn, flat_arm, "left")
    right_rise = _arm_point(x_kink, plan_turn, rise_flat, "right")
    right_level = _arm_point(x_kink, plan_turn, level_flat, "right")

    holes = (
        Hole("center", "left", -half_center, 0.0, web_z, -half_center, 0.0, center_hole_diameter_mm, "countersink"),
        Hole("center", "right", half_center, 0.0, web_z, half_center, 0.0, center_hole_diameter_mm, "countersink"),
        Hole("ear", "left", -half_span, ear_offset_mm, ear_z, left_hole[0], left_hole[1], ear_hole_diameter_mm, "tap"),
        Hole("ear", "right", half_span, ear_offset_mm, ear_z, right_hole[0], right_hole[1], ear_hole_diameter_mm, "tap"),
    )
    bends = (
        Bend("rise", end_fold_deg, right_rise[0], right_rise[1], plan_turn, allowance),
        Bend("level", end_fold_deg, right_level[0], right_level[1], plan_turn, allowance),
    )
    return Layout(
        span_mm=span_mm,
        center_spacing_mm=center_spacing_mm,
        orthogonal_pitch_mm=orthogonal_pitch_mm,
        arm_mm=(span_mm - center_spacing_mm) / 2,
        thickness_mm=thickness_mm,
        web_width_mm=web_width_mm,
        ear_diameter_mm=ear_diameter_mm,
        bend_angle_deg=plan_turn,
        included_bend_deg=included_bend_deg,
        end_fold_deg=end_fold_deg,
        inside_bend_radius_mm=radius,
        k_factor=k_factor,
        bend_allowance_mm=2 * allowance,
        x_kink_mm=x_kink,
        ear_offset_mm=ear_offset_mm,
        flange_mm=flange,
        straight_mm=straight,
        riser_mm=riser,
        ear_height_mm=ear_height_mm,
        formed_arm_mm=formed_arm,
        center_hole_diameter_mm=center_hole_diameter_mm,
        countersink_major_diameter_mm=countersink_major_diameter_mm,
        countersink_angle_deg=countersink_angle_deg,
        ear_hole_diameter_mm=ear_hole_diameter_mm,
        bends=bends,
        holes=holes,
    )


def _arm_point(x_kink_mm: float, plan_turn_deg: float, distance_mm: float, side: str) -> tuple[float, float]:
    heading = math.radians(plan_turn_deg if side == "right" else 180.0 - plan_turn_deg)
    sign = 1.0 if side == "right" else -1.0
    return (
        sign * x_kink_mm + distance_mm * math.cos(heading),
        distance_mm * math.sin(heading),
    )
