import filecmp
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import ezdxf
import pytest

from bracketlab.build import BuildOptions, build_job

ROOT = Path(__file__).resolve().parents[1]


def _build(tmp_path: Path, chipset: str, **kwargs):
    return build_job(BuildOptions(chipset=chipset, out=tmp_path, root=ROOT, **kwargs))


def _stl_x_span(path: Path) -> float:
    data = path.read_bytes()
    triangles = struct.unpack_from("<I", data, 80)[0]
    xs = []
    offset = 84
    for _ in range(triangles):
        values = struct.unpack_from("<12fH", data, offset)
        xs.extend(values[3 + vertex * 3] for vertex in range(3))
        offset += 50
    return max(xs) - min(xs)


def test_shop_files_for_the_stock_and_gen8_bars(tmp_path: Path):
    for chipset, span in (("lga115x", 75), ("hp-microserver-gen8", 65)):
        result = _build(tmp_path, chipset)
        assert result.layout.span_mm == pytest.approx(span)
        assert result.layout.center_spacing_mm == pytest.approx(23.40)
        assert result.order_ready is False
        directory = tmp_path / chipset
        for name in (
            "bracket.step",
            "bracket.stl",
            "bracket-flat.dxf",
            "bracket-drawing.pdf",
            "quote-sendcutsend.txt",
            "quote-pcbway.txt",
            "manifest.json",
        ):
            assert (directory / name).stat().st_size > 0

        manifest = json.loads((directory / "manifest.json").read_text())
        assert manifest["order_ready"] is False
        assert manifest["span_mm"] == pytest.approx(span)
        assert "center_spacing_mm" not in manifest["unverified"]
        assert "web_width_mm" not in manifest["unverified"]
        assert "ear_diameter_mm" not in manifest["unverified"]
        assert "bend_angle_deg" in manifest["unverified"]
        assert "ear_height_mm" not in manifest["unverified"]
        assert manifest["ear_height_mm"] == pytest.approx(6.22)
        assert manifest["end_fold_deg"] == pytest.approx(90)
        assert manifest["included_bend_deg"] == pytest.approx(140)
        assert manifest["ear_diameter_mm"] == pytest.approx(14.39)
        assert manifest["web_width_mm"] == pytest.approx(manifest["ear_diameter_mm"])
        assert manifest["web_width_mm"] == pytest.approx(14.39)

        dxf = ezdxf.readfile(directory / "bracket-flat.dxf")
        model = dxf.modelspace()
        bends = [entity for entity in model if entity.dxftype() == "LINE"]
        circles = [entity for entity in model if entity.dxftype() == "CIRCLE"]
        assert len(bends) == 4
        assert all(entity.dxf.linetype == "BEND" for entity in bends)
        assert len(circles) == 4
        drawn = sorted((round(circle.dxf.center.x, 3), round(circle.dxf.center.y, 3)) for circle in circles)
        expected = sorted((round(hole.flat_x_mm, 3), round(hole.flat_y_mm, 3)) for hole in result.layout.holes)
        assert drawn == expected
        assert (directory / "bracket-drawing.pdf").read_bytes().startswith(b"%PDF")
        stl = (directory / "bracket.stl").read_bytes()
        assert len(stl) > 84
        triangles = int.from_bytes(stl[80:84], "little")
        assert triangles > 0
        assert _stl_x_span(directory / "bracket.stl") == pytest.approx(
            result.layout.span_mm + result.layout.web_width_mm,
            abs=0.05,
        )

        sendcutsend = (directory / "quote-sendcutsend.txt").read_text()
        pcbway = (directory / "quote-pcbway.txt").read_text()
        for quote in (sendcutsend, pcbway):
            assert "Quantity: 2" in quote
            assert "M3" in quote
            assert "90" in quote
            assert f"{span:.3f}" in quote
        assert "5052-H32" in sendcutsend
        assert "0.125 in" in sendcutsend
        assert "bracket-flat.dxf" in sendcutsend
        assert "mild steel" in pcbway
        assert "bracket.step" in pcbway
        assert "Do your parts need threads? Yes." in pcbway


def test_step_is_one_solid_with_the_formed_holes(tmp_path: Path):
    pytest.importorskip("build123d")
    from build123d import import_step

    result = _build(tmp_path, "hp-microserver-gen8")
    solid = import_step(tmp_path / "hp-microserver-gen8" / "bracket.step")
    assert len(solid.solids()) == 1
    layout = result.layout
    assert solid.is_inside((0, 0, layout.thickness_mm / 2))
    center = layout.holes_for("center")[1]
    ear = layout.holes_for("ear")[1]
    assert solid.is_inside((center.plan_x_mm, center.plan_y_mm, center.plan_z_mm)) is False
    assert solid.is_inside((ear.plan_x_mm, ear.plan_y_mm, ear.plan_z_mm)) is False
    assert solid.is_inside((ear.plan_x_mm, ear.plan_y_mm + 3, ear.plan_z_mm))
    assert ear.plan_z_mm == pytest.approx(layout.holes_for("center")[1].plan_z_mm + 6.22)
    assert ear.plan_y_mm == pytest.approx(layout.ear_offset_mm)
    assert solid.bounding_box().max.Z > layout.thickness_mm + 5.0
    assert solid.is_inside((0, layout.web_width_mm / 2 + 1, layout.thickness_mm / 2)) is False
    assert solid.is_inside((ear.plan_x_mm, ear.plan_y_mm, layout.thickness_mm / 2)) is False
    # The arm has left the web centerline before the ear hole.
    assert ear.plan_y_mm > layout.web_width_mm / 2


def test_lga1700_refuses_until_span_or_orthogonal_is_set(tmp_path: Path):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    refused = subprocess.run(
        [sys.executable, "-m", "bracketlab", "build", "--chipset", "lga1700", "--out", str(tmp_path)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert refused.returncode == 2
    assert "SPAN=" in refused.stderr
    assert "ORTHOGONAL=" in refused.stderr


def test_checked_in_shop_files_match_a_rebuild(tmp_path: Path):
    names = (
        "bracket.step",
        "bracket.stl",
        "bracket-flat.dxf",
        "bracket-drawing.pdf",
        "quote-sendcutsend.txt",
        "quote-pcbway.txt",
        "manifest.json",
    )
    for chipset in ("lga115x", "hp-microserver-gen8"):
        _build(tmp_path, chipset)
        for name in names:
            fresh = tmp_path / chipset / name
            checked_in = ROOT / "build" / chipset / name
            assert checked_in.is_file(), checked_in
            assert filecmp.cmp(fresh, checked_in, shallow=False), f"{chipset}/{name}"


def test_gen8_bar_is_10_mm_shorter_and_keeps_the_heatsink_holes(tmp_path: Path):
    stock = _build(tmp_path, "lga115x")
    gen8 = _build(tmp_path, "hp-microserver-gen8")
    assert gen8.layout.span_mm == pytest.approx(stock.layout.span_mm - 10)
    assert gen8.layout.arm_mm == pytest.approx(stock.layout.arm_mm - 5)
    assert gen8.layout.center_spacing_mm == pytest.approx(stock.layout.center_spacing_mm)
    stock_centers = stock.layout.holes_for("center")
    gen8_centers = gen8.layout.holes_for("center")
    assert gen8_centers[0].plan_x_mm == pytest.approx(stock_centers[0].plan_x_mm)
    assert gen8_centers[1].plan_x_mm == pytest.approx(stock_centers[1].plan_x_mm)
    assert gen8.layout.flat_length_mm == pytest.approx(stock.layout.flat_length_mm - 10)
    stock_stl = _stl_x_span(tmp_path / "lga115x" / "bracket.stl")
    gen8_stl = _stl_x_span(tmp_path / "hp-microserver-gen8" / "bracket.stl")
    assert gen8_stl == pytest.approx(stock_stl - 10, abs=0.05)

    stl = subprocess.run(
        [sys.executable, "-m", "bracketlab", "stl", "--chipset", "hp-microserver-gen8", "--out", str(tmp_path / "stl-only")],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
    )
    assert stl.returncode == 0, stl.stderr
    assert (tmp_path / "stl-only" / "hp-microserver-gen8" / "bracket.stl").stat().st_size > 84

    compare = subprocess.run(
        [sys.executable, "-m", "bracketlab", "compare", "--out", str(tmp_path)],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
    )
    assert compare.returncode == 0, compare.stderr
    assert "shortening: 10.000 mm" in compare.stdout
    assert (tmp_path / "compare-stock-gen8.pdf").read_bytes().startswith(b"%PDF")
    checked_in = ROOT / "build" / "compare-stock-gen8.pdf"
    assert filecmp.cmp(tmp_path / "compare-stock-gen8.pdf", checked_in, shallow=False)


def test_lga1700_span_override_still_builds(tmp_path: Path):
    forced = _build(tmp_path, "lga1700", span=78)
    assert forced.layout.span_mm == pytest.approx(78)
    assert forced.layout.center_spacing_mm == pytest.approx(23.40)
    assert forced.warnings

    matched = _build(tmp_path, "lga1700", orthogonal=78)
    assert matched.layout.span_mm == pytest.approx(78)
    assert not any("hole pattern" in warning or "not covered" in warning for warning in matched.warnings)
    assert any("joggle spacing" in warning for warning in matched.warnings)
