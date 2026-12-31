# NH-L9i bracket generator

Shop files for the fastening bar on a Noctua NH-L9i (this repo is named LH-N9i). The cooler uses two identical bars. The countersunk holes in the middle bolt to the heatsink. The threaded holes in the ears take the screws that come up through the motherboard.

On a normal LGA115x board those ear holes are 75 mm apart, and the heatsink holds the two bars 75 mm apart as well. The HP ProLiant MicroServer Gen8 uses an LGA1155 CPU with cooler holes at 75 × 65 mm. Each bar is generated at a 65 mm ear span so the pair can stay 75 mm apart.

The [Thermalright write-up](https://www.reddit.com/r/homelab/comments/1b1emib/hp_microserver_gen8_with_thermalright_cpu_cooler/) calls the stock pattern 65 × 65 mm and the Gen8 pattern 65 × 55 mm. Those sizes are wrong. The procedure is the one this generator builds directly: take 10 mm out of the 75 mm span, and keep the heatsink holes 23.40 mm apart. That is the same as shortening each arm by 5 mm. There are no leftover holes.

```
make bracket CHIPSET=lga115x
make bracket CHIPSET=hp-microserver-gen8
```

Each command writes `build/<chipset>/`:

| File | What it is |
| --- | --- |
| `bracket.step` | Formed solid, uniform thickness, plain holes |
| `bracket.stl` | Printable mesh of the formed bar, in millimetres |
| `bracket-flat.dxf` | Flat blank. Dashed lines are bend centers |
| `bracket-drawing.pdf` | Hole table and flat view |
| `quote-sendcutsend.txt` | Paste into a SendCutSend quote |
| `quote-pcbway.txt` | Paste into a PCBWay sheet-metal quote |
| `manifest.json` | Every dimension used, plus `order_ready` |

SendCutSend accepts the DXF (or the STEP). PCBWay accepts the STEP, the DXF, and the PDF. Both shops want plain holes in the file. Countersinks and M3 threads are selected on the quote form, and the text files spell those out. Order quantity is 2.

## Install

Python 3.11 or newer.

```
python3 -m pip install -e ".[dev]"
make test
make brackets
```

`make brackets` builds the stock 75 mm bar and the Gen8 65 mm bar. It runs the two commands that wrote the shop files checked in under `build/`:

```
make bracket CHIPSET=lga115x
make bracket CHIPSET=hp-microserver-gen8
```

Each one runs `python3 -m bracketlab build --chipset <name> --cooler nh-l9i --out build` and fills `build/<chipset>/` with `bracket.step`, `bracket.stl`, `bracket-flat.dxf`, `bracket-drawing.pdf`, `quote-sendcutsend.txt`, `quote-pcbway.txt`, and `manifest.json`. The STEP files are about 1.2 MB, so they are stored in git directly.

`make stl` writes the two printable meshes without rebuilding the other shop files:

```
make stl
```

`make compare` writes `build/compare-stock-gen8.pdf`. The Gen8 bar is 10 mm shorter than the stock bar: each arm loses 5 mm, and the heatsink holes stay 23.40 mm apart. `make brackets` writes that drawing after the two bars.

## Other hole patterns

A bar only sets one pitch. The heatsink sets the other, which is 75 mm on the NH-L9i. A square 75 mm pattern (LGA1150, LGA1151, LGA1155, LGA1156, LGA1200) reuses the stock bar. A rectangle that includes 75 mm spans the other side. A pattern with no 75 mm side stops, and the message names the override:

```
make bracket CHIPSET=lga1700 SPAN=78
make bracket CHIPSET=lga1700 ORTHOGONAL=78
```

`SPAN` forces the ear-hole pitch. `ORTHOGONAL` is the distance between the two bars when the cooler is not the stock NH-L9i. `CENTER` replaces the 23.40 mm heatsink spacing. `SPAN_X` and `SPAN_Y` replace the chipset pitches and must be passed together. `THICKNESS` is the sheet thickness in millimetres. `COOLER` selects a file in `coolers/`.

Presets live in `chipsets/`:

| Chipset | Holes |
| --- | --- |
| `lga115x` | 75 × 75 mm |
| `hp-microserver-gen8` | 75 × 65 mm |
| `lga1700`, `lga1851` | 78 × 78 mm |
| `lga2011-square` | 80 × 80 mm |
| `lga2011-narrow` | 56 × 94 mm |
| `am4` | 54 × 90 mm (AM5 uses the same holes) |

Patterns without a 75 mm side need `SPAN` or `ORTHOGONAL` because the stock heatsink cannot reach both pitches by changing arm length alone.

## Before you order

`order_ready` stays false until the remaining unverified dimensions in `coolers/nh-l9i.yaml` and `materials/sendcutsend-5052-0125.yaml` are marked `measured` or `known`. The hole math still exports, so you can review the span and the 23.40 mm spacing before that.

The two bars mount on opposite sides of the heatsink. Each bar's ends angle away from the heatsink, so the four ends open toward the corners of the cooler hole pattern. The second bar is the same part turned 180°.

The stock bar was measured with calipers:

- `center_spacing_mm` — 23.40 mm between the countersunk holes.
- `web_width_mm` — 14.39 mm. The whole bar keeps this width, including the angled arms and the rounded ends.
- `included_bend_deg` — about 140°. Each arm turns in the plane of the web, away from the heatsink. The angle is still marked assumed. Two bars on one heatsink put the four ends in an X, matching the cooler hole pattern.
- `ear_offset_mm` — 11.8 mm from the web centerline to each ear hole, on the same side of the bar. The plan photo reads about 10 mm. The larger offset keeps the square folds on the angled arm. It is still marked assumed.
- `end_fold_deg` — 90°. Each end folds square, so the ear pad stays parallel to the web.
- `ear_height_mm` — 6.22 mm from the web to the raised ear pad.
- `inside_bend_radius_in` — 0.125 in, the published SendCutSend radius for 5052 H32 at 0.125 in. The formed model uses a smaller radius so the square fold lands on the 6.22 mm rise.

The 95.58 mm tip-to-tip length and the 20.26 mm ear length are recorded on the cooler preset. Three other caliper readings, 11.67 mm, 17.24 mm, and 23.74 mm, are not yet assigned to a model field. The flat blank is a dogleg: each arm turns about 40° off the web, then the end folds square. The arm edges stay parallel, and the bar keeps the 14.39 mm web width through the turn, the lift, and the rounded ends. The ear pad stays parallel to the web and sits 6.22 mm above it. The second bar is the same part turned 180°.

Two things the stock screws care about:

- The generated bar is 3.175 mm (0.125 in) 5052-H32, which SendCutSend can countersink and tap for M3. That is thicker than the stamped bar in the box. Check that the NH-L9i NM-IBT4 screws still have thread left.
- Each ear pad is parallel to the web, so the M3 thread stays vertical. The shop radius is larger than the radius that fits a 6.22 mm square fold, so a shop-formed bar will open that rise.

The default shop rules are the SendCutSend 0.125 in 5052 limits: M3 countersink depth within 60% of thickness, holes kept at least 0.315 in (half of the 0.630 in die) off each bend line, and joggle bend lines at least 0.506 in apart. A countersink that is too deep stops the build. A bend that misses the die or joggle spacing still writes review files, and `order_ready` stays false. The stock and Gen8 bars both clear the die. Both still fail the joggle spacing, because the two square folds of the 6.22 mm lift sit closer than that minimum.

## Contributing a chipset

Add `chipsets/<name>.yaml` with `name`, `holes_mm` as two numbers, and a `source`. Open an issue with the chipset form if you only have the measurements, or a pull request that includes the YAML. See [CONTRIBUTING.md](CONTRIBUTING.md).

This project is not affiliated with Noctua or HP. The license is [MIT](LICENSE).
