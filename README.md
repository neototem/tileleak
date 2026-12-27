# tileleak

**Find shared pixels across training, validation and test crops from a CSV of coordinates.**
No image files, GPU or third-party runtime packages required.

[Quick start](#quick-start) · [Three-way audit](#a-clean-test-set-can-hide-validation-overlap) · [Python](#python) · [Indian Pines](docs/indian-pines.md) · [CI](https://github.com/neototem/tileleak/actions)

![Demo coverage diagram](docs/coverage.svg)

Two crops can have different IDs, different centers and thousands of identical input pixels.
This matters when you cut a large image into overlapping windows and want to evaluate on unseen regions.
Run tileleak **before training** or add it to CI.

## Quick start

Use Python 3.10+ with SQLite R*Tree support. From a checkout of this repository:

```bash
python -m pip install .
tileleak --demo --html audit.html --clean clean.csv
tileleak clean.csv
```

Open `audit.html` locally. Search a crop ID, zoom to it and switch to **After cleanup**.
The built-in example removes eight training crops, leaving 26 train and four test crops with zero shared pixels.
Use fresh output paths on every run. Existing files are protected.

## CSV format

```csv
id,scene,split,x,y,w,h,label
a,slide-1,train,0,0,64,64,oak
b,slide-1,train,128,0,64,64,oak
c,slide-1,test,32,32,64,64,oak
```

| Column | Meaning |
| --- | --- |
| `id` | Unique crop identifier across the file |
| `scene` | Original image or common pixel coordinate system |
| `split` | Include train and at least one of val or test. valid and validation are aliases for val |
| `x,y` | Integer top-left pixel coordinates |
| `w,h` | Positive integer width and height |

UTF-8, one header row. All bounds must fit signed 32-bit integers. Touching edges share zero pixels.
Extra columns survive cleanup. For the CSV above, the shared square is 32 × 32, or 25% of crop c.

## A clean test set can hide validation overlap

```bash
tileleak examples/splits.csv --html splits.html --clean cleaned.csv
# The previous command exits 1 because the input has overlap.
tileleak cleaned.csv
```

| Pair | Overlapping pairs | Shared / target pixels |
| --- | ---: | ---: |
| train → val | 12 | 12,288 / 36,864 |
| train → test | 0 | 0 / 40,960 |
| val → test | 0 | 0 / 40,960 |

Switch scenes in the report. Validation coverage reaches 75% in the south and 0% in the north.
Cleanup removes only training rows. It stops if validation and test overlap or every training row would be lost.

### Export options

```bash
tileleak examples/tiles.csv --json > audit.json
tileleak examples/tiles.csv --label label --clean filtered.csv --per-tile counts.csv
tileleak examples/splits.csv --svg map.svg --scene south --pair train-val
```

- **Exit codes** — 0 for disjoint splits or a successful built-in demo, 1 for overlap in the original manifest, 2 for an input or export error.
- **Labels** — pass `--label COLUMN` to block removal of the last training example of any represented holdout class. Existing gaps are reported. Assumes one class per tile.
- **JSON** — two-way train/test metrics are at the root. With validation present, read `pairs["train-val"]` etc. Hit boxes use `[left, right, top, bottom]` with exclusive right and bottom edges.
- **Privacy** — HTML embeds IDs and coordinates. Inspect exports before sharing. Large dense overlaps can make JSON and browser rendering expensive.

## Python

```python
from tileleak import audit, audit_splits, load_tiles

report = audit(load_tiles("examples/tiles.csv"))
assert report.fraction == 0.75
assert report.shared_by_test["T1"] == 3072
assert len(report.drop) == 8

result = audit_splits(load_tiles("examples/splits.csv"), max_hits=0)
assert result.pairs["train", "val"].pair_count == 12
assert result.cleanup_error is None
```

You can also pass an iterable of `Tile(id, scene, split, x, y, w, h)`.
In each pair, the train and test fields describe the left and right splits respectively.
`max_hits=0` skips storing individual intersections while keeping exact counts.
The Python cleanup guard checks geometry only. The CLI adds optional label protection.

## GitHub Actions

After checkout and Python setup, add this step. Pin a reviewed commit SHA for production.

```yaml
- uses: neototem/tileleak@main
  with:
    manifest: data/tiles.csv
```

## What the number means

An integer SQLite R-tree finds candidate intersections within each scene.
For each target crop, a sweep over rectangle edges measures the union of its intersections.
Two training crops covering the same target pixel count once. A pixel in two different
target crops contributes once to each. Divide by the sum of target areas.

Overlap can be intentional for same-scene interpolation. A positive result alone cannot
establish label leakage or predict accuracy inflation. Zero overlap cannot rule out nearby
correlated regions, renamed scenes, patient leakage or resampled copies.
For unseen-site evaluation, split by region or patient before tiling and recheck class coverage.

### Why can random labels look predictable?

Run `python examples/noise.py` for a small 1-nearest-neighbor experiment.
Each site has a random intensity and a random binary label. When 75% of evaluation
sites repeat exactly, the expected accuracy is 75% × 1 + 25% × 0.5 = **87.5%**.
On independent sites the expectation is 50%. This illustrates memorization under
exact repetition. Partial patch overlap need not have the same effect.

## Development

Run `python -m unittest discover -v` from the project root. Tests include a randomized
pixel-set reference implementation. See [the workflow](.github/workflows/test.yml).

This is a reconstruction of the 0.4.0 project, versioned **0.4.0.post1**.
The original archive was unavailable. Fixtures reproduce the documented aggregate results.
[MIT license](LICENSE).
