"""Index candidate pairs in SQLite. Count each covered pixel once per target."""
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass


@dataclass(frozen=True)
class Tile:
    id: str
    scene: str
    split: str
    x: int
    y: int
    w: int
    h: int

    def __post_init__(self):
        if not self.id.strip() or not self.scene.strip():
            raise ValueError("empty id or scene")
        role = self.split.strip().lower()
        if role in ("validation", "valid"):
            role = "val"
        if role not in ("train", "val", "test"):
            raise ValueError(f"invalid split for {self.id}")
        object.__setattr__(self, "split", role)
        if any(type(n) is not int for n in (self.x, self.y, self.w, self.h)):
            raise ValueError("integer coordinates required")
        if min(self.w, self.h) <= 0:
            raise ValueError("positive width and height required")
        if min(self.x, self.y) < -(2**31) or max(self.x+self.w, self.y+self.h) >= 2**31:
            raise ValueError("bounds must fit signed 32-bit integers")

    @property
    def box(self):
        return self.x, self.x+self.w, self.y, self.y+self.h


@dataclass
class Audit:
    train_count: int
    test_count: int
    test_pixels: int
    shared_by_test: dict[str, int]
    pair_count: int
    drop: set[str]
    hits: list[dict]

    @property
    def shared_pixels(self):
        return sum(self.shared_by_test.values())

    @property
    def fraction(self):
        return self.shared_pixels / self.test_pixels

    @property
    def affected(self):
        return {k for k, v in self.shared_by_test.items() if v}


def union_area(boxes):
    """Sweep x edges, merging active y intervals inside each vertical strip."""
    events = []
    for i, (x, right, y, bottom) in enumerate(boxes):
        events.extend([(x, i, (y, bottom)), (right, i, None)])
    active = {}
    area = previous = 0
    for x, i, interval in sorted(events):
        if x != previous and active:
            end = None
            for a, b in sorted(active.values()):
                start = a if end is None else max(a, end)
                area += (x - previous) * max(0, b - start)
                end = max(start, b)
        if interval is None:
            del active[i]
        else:
            active[i] = interval
        previous = x
    return area


def _audit_pair(rows, source, target, max_hits):
    groups = defaultdict(list)
    targets = []
    for tile in rows:
        if tile.split == source:
            groups[tile.scene].append(tile)
        elif tile.split == target:
            targets.append(tile)
    result = Audit(sum(map(len, groups.values())), len(targets),
                   sum(t.w*t.h for t in targets), {}, 0, set(), [])
    by_scene = defaultdict(list)
    for t in targets:
        by_scene[t.scene].append(t)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE crops USING rtree_i32(i,l,r,t,b)")
        for scene, tiles in by_scene.items():
            sources = groups[scene]
            db.execute("DELETE FROM crops")
            db.executemany("INSERT INTO crops VALUES(?,?,?,?,?)",
                           ((i, *s.box) for i, s in enumerate(sources)))
            for tile in tiles:
                x, right, y, bottom = tile.box
                boxes = []
                query = "SELECT i FROM crops WHERE r>? AND l<? AND b>? AND t<? ORDER BY i"
                for (index,) in db.execute(query, tile.box):
                    s = sources[index]
                    l, r, top, b = s.box
                    box = (max(l,x), min(r,right), max(top,y), min(b,bottom))
                    boxes.append(box)
                    result.drop.add(s.id)
                    result.pair_count += 1
                    if max_hits is None or len(result.hits) < max_hits:
                        result.hits.append({"train": s.id, "test": tile.id, "box": box})
                result.shared_by_test[tile.id] = union_area(boxes)
    return result


def audit(tiles, *, max_hits=None):
    """Compare training against test. Use audit_splits for validation rows."""
    from .splits import audit_splits
    rows = list(tiles)
    if any(t.split == "val" for t in rows):
        raise ValueError("validation present, use audit_splits")
    return audit_splits(rows, max_hits=max_hits).pairs["train", "test"]
