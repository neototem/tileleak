"""Command line entry point. Audit first, validate each export before writing."""
import argparse
import csv
import io
import json
import sqlite3
import sys
from pathlib import Path

from . import __version__, audit_splits
from .manifest import read_manifest
from .report import html_report, svg_report


def csv_text(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def metrics(r, binary=False):
    src, dst = ("train", "test") if binary else ("source", "target")
    return {
        src + "_count": r.train_count,
        dst + "_count": r.test_count,
        dst + "_pixels": r.test_pixels,
        "shared_pixels": r.shared_pixels,
        "fraction": r.fraction,
        "pair_count": r.pair_count,
        "shared_by_" + dst: r.shared_by_test,
        "affected": sorted(r.affected),
        "hits": [{src: h["train"], dst: h["test"], "box": h["box"]} for h in r.hits],
    }


def coverage(rows, column, drop):
    if any(column not in row or not row[column].strip() for row in rows):
        raise ValueError("missing or empty label column")
    train = {row["id"]: row[column] for row in rows if row["split"].strip().lower() == "train"}
    held = {row[column] for row in rows if row["id"] not in train}
    before = held - set(train.values())
    after = held - {label for key, label in train.items() if key not in drop}
    return {"missing_before": sorted(before), "missing_after": sorted(after),
            "lost": sorted(after - before)}


def run(args):
    path = Path(__file__).with_name("demo.csv") if args.demo else args.manifest
    fields, rows, tiles = read_manifest(path)
    audit = audit_splits(tiles, max_hits=None if args.json else 0)
    reason = audit.cleanup_error
    data = {"pair_count": audit.pair_count, "train_count": audit.train_count,
            "drop": sorted(audit.drop)}
    if args.label:
        labels = coverage(rows, args.label, audit.drop)
        data["labels"] = labels
        if labels["lost"] and not reason:
            reason = "cleanup would remove the last training example of a held-out class"
    data["cleanup_error"] = reason
    pairs = {"-".join(pair): r for pair, r in audit.pairs.items()}
    if list(pairs) == ["train-test"]:
        data.update(metrics(pairs["train-test"], True))
    elif args.json:
        data["pairs"] = {key: metrics(r) for key, r in pairs.items()}

    outputs = {}
    def export(dest, content):
        dest = dest.resolve(strict=False)
        if dest in outputs or dest.exists():
            raise ValueError(f"output already exists or repeated: {dest}")
        outputs[dest] = content

    if args.clean:
        if reason:
            raise ValueError(reason)
        export(args.clean, csv_text(fields, (r for r in rows if r["id"] not in audit.drop)))
    if args.per_tile:
        records = []
        for key, r in pairs.items():
            for t in tiles:
                if t.id in r.shared_by_test:
                    n = r.shared_by_test[t.id]
                    records.append(dict(pair=key, scene=t.scene, id=t.id, pixels=t.w*t.h,
                                        shared_pixels=n, fraction=n/(t.w*t.h)))
        export(args.per_tile, csv_text(list(records[0]), records))
    if args.html:
        export(args.html, html_report(tiles, audit, reason))
    if args.svg:
        if not args.pair and len(pairs) > 1:
            raise ValueError("select --pair for SVG")
        key = args.pair or next(iter(pairs))
        if key not in pairs:
            raise ValueError("pair absent from manifest")
        export(args.svg, svg_report(tiles, key, args.scene))
    for dest, content in outputs.items():
        with dest.open("x", newline="", encoding="utf-8") as stream:
            stream.write(content)

    if args.json:
        print(json.dumps(data, sort_keys=True))
    else:
        for key, r in pairs.items():
            print(f"{key:12} {r.shared_pixels:,} / {r.test_pixels:,} shared pixels "
                  f"({r.fraction:.2%})  {len(r.affected)} / {r.test_count} affected  "
                  f"{r.pair_count} pairs")
        print(f"Train to drop  {len(audit.drop)} / {audit.train_count}")
        if args.label:
            print("Missing labels before / after:", labels["missing_before"], labels["missing_after"])
        if reason:
            print("Cleanup blocked:", reason)
    if args.demo:
        if audit.pair_count != 12 or len(audit.drop) != 8:
            raise ValueError("demo mismatch")
        return 0
    return int(bool(audit.pair_count))


def main(argv=None):
    p = argparse.ArgumentParser(prog="tileleak", description="Find shared pixels across image splits")
    p.add_argument("--version", action="version", version="tileleak " + __version__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("manifest", type=Path, nargs="?")
    source.add_argument("--demo", action="store_true", help="run the built-in example")
    for flag in ("clean", "per-tile", "svg", "html"):
        p.add_argument("--" + flag, type=Path, metavar="FILE")
    p.add_argument("--label", metavar="COLUMN")
    p.add_argument("--json", action="store_true")
    p.add_argument("--scene")
    p.add_argument("--pair", choices=["train-test", "train-val", "val-test"])
    args = p.parse_args(argv)
    if (args.scene or args.pair) and not args.svg:
        p.error("--scene and --pair require --svg")
    try:
        return run(args)
    except (ValueError, OSError, sqlite3.Error, csv.Error) as exc:
        print(f"tileleak: {exc}", file=sys.stderr)
        return 2
