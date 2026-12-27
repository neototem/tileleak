import csv
from pathlib import Path
from .audit import Tile


def read_manifest(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not set("id scene split x y w h".split()) <= set(fields):
            raise ValueError("expected unique headers including id,scene,split,x,y,w,h")
        rows, tiles = [], []
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("wrong number of fields")
                tiles.append(Tile(row["id"], row["scene"], row["split"],
                                  *(int(row[k]) for k in "xywh")))
            except ValueError as exc:
                raise ValueError(f"line {reader.line_num}: {exc}") from exc
            rows.append(row)
    return fields, rows, tiles


def load_tiles(path):
    return read_manifest(path)[2]
