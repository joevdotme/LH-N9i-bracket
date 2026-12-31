"""Command line for `make bracket CHIPSET=...`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from bracketlab.build import BuildOptions, build_job, preset_layout
from bracketlab.export_compare import write_compare
from bracketlab.export_step import write_stl
from bracketlab.dfm import DfmError
from bracketlab.layout import FitError


def _mm(value: float) -> str:
    return f"{value:.3f}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bracketlab", description="Generate an NH-L9i fastening bar.")
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Write shop files for one chipset")
    build.add_argument("--chipset", required=True)
    build.add_argument("--cooler", default="nh-l9i")
    build.add_argument("--center", type=float)
    build.add_argument("--span", type=float)
    build.add_argument("--span-x", type=float)
    build.add_argument("--span-y", type=float)
    build.add_argument("--orthogonal", type=float)
    build.add_argument("--thickness", type=float)
    build.add_argument("--out", type=Path, default=Path("build"))
    stl = sub.add_parser("stl", help="Write a printable STL of the formed bar")
    stl.add_argument("--chipset", required=True)
    stl.add_argument("--cooler", default="nh-l9i")
    stl.add_argument("--out", type=Path, default=Path("build"))
    compare = sub.add_parser("compare", help="Draw the stock bar beside the Gen8 bar")
    compare.add_argument("--out", type=Path, default=Path("build"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "stl":
        return _write_stl(args)
    if args.command == "compare":
        return _write_compare(args)
    if args.command != "build":
        return 2
    options = BuildOptions(
        chipset=args.chipset,
        cooler=args.cooler,
        center=args.center,
        span=args.span,
        span_x=args.span_x,
        span_y=args.span_y,
        orthogonal=args.orthogonal,
        thickness=args.thickness,
        out=args.out,
    )
    try:
        result = build_job(options)
    except FitError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (DfmError, ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    layout = result.layout
    print(f"chipset: {options.chipset}")
    print(f"span: {_mm(layout.span_mm)} mm")
    print(f"center spacing: {_mm(layout.center_spacing_mm)} mm")
    print(f"arm: {_mm(layout.arm_mm)} mm")
    print(f"orthogonal pitch: {_mm(layout.orthogonal_pitch_mm)} mm")
    print(f"ear height: {_mm(layout.ear_height_mm)} mm")
    print(f"order_ready: {'yes' if result.order_ready else 'no'}")
    if result.unverified:
        print("unverified: " + ", ".join(result.unverified))
    for warning in result.warnings:
        print(f"warning: {warning}")
    print(f"wrote {result.directory}/")
    return 0


def _write_stl(args: argparse.Namespace) -> int:
    try:
        layout = preset_layout(args.chipset, cooler=args.cooler)
    except (FitError, ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    path = args.out / args.chipset / "bracket.stl"
    write_stl(layout, path)
    print(f"wrote {path}")
    return 0


def _write_compare(args: argparse.Namespace) -> int:
    try:
        stock = preset_layout("lga115x")
        gen8 = preset_layout("hp-microserver-gen8")
    except (FitError, ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    path = args.out / "compare-stock-gen8.pdf"
    write_compare(stock, gen8, path)
    print(f"stock span: {_mm(stock.span_mm)} mm")
    print(f"gen8 span: {_mm(gen8.span_mm)} mm")
    print(f"shortening: {_mm(stock.span_mm - gen8.span_mm)} mm")
    print(f"heatsink holes: {_mm(stock.center_spacing_mm)} mm")
    print(f"wrote {path}")
    return 0
