import random
import unittest
from pathlib import Path

from tileleak import Tile, audit, audit_splits, load_tiles

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def pixels(tile):
    return {(tile.scene, x, y) for x in range(tile.x, tile.x + tile.w)
            for y in range(tile.y, tile.y + tile.h)}


class Geometry(unittest.TestCase):
    def setUp(self):
        self.rows = load_tiles(EXAMPLES / "tiles.csv")

    def test_demo(self):
        result = audit(self.rows)
        self.assertEqual(result.fraction, .75)
        self.assertEqual(result.shared_pixels, 12288)
        self.assertEqual(result.pair_count, 12)
        self.assertEqual(result.shared_by_test["T1"], 3072)
        self.assertEqual(result.affected, {"T1", "T2", "T3", "T4"})
        self.assertEqual(len(result.drop), 8)

    def test_clean_fixture(self):
        clean = load_tiles(EXAMPLES / "clean.csv")
        drop = audit(self.rows).drop
        self.assertEqual(clean, [t for t in self.rows if t.id not in drop])
        self.assertFalse(audit(clean).shared_pixels)

    def test_split_fixture(self):
        result = audit_splits(load_tiles(EXAMPLES / "splits.csv"))
        self.assertEqual(result.train_count, 54)
        self.assertEqual(result.pairs["train", "val"].fraction, 1/3)
        self.assertEqual(result.pairs["train", "test"].fraction, 0)
        self.assertEqual(result.pair_count, 12)
        self.assertEqual(len(result.drop), 8)

    def test_hit_limit(self):
        for limit in (0, 1, 7, 100):
            result = audit(iter(self.rows), max_hits=limit)
            self.assertEqual(len(result.hits), min(limit, 12))
            self.assertEqual(result.pair_count, 12)
            self.assertEqual(result.fraction, .75)

    def test_reject_bad_inputs(self):
        for rows in ([], self.rows[:1], self.rows + self.rows):
            with self.assertRaises(ValueError):
                audit_splits(rows)
        for x, w in ((1, 0), (1, -3), (1.1, 2), (2**31, 3)):
            with self.assertRaises(ValueError):
                Tile("a", "s", "train", x, 1, w, 4)
        with self.assertRaises(ValueError):
            audit(self.rows, max_hits=-1)

    def test_aliases(self):
        for alias in ("val", "valid", "validation"):
            val = Tile("v", "south", alias, 0, 0, 1, 1)
            self.assertEqual(val.split, "val")
            with self.assertRaisesRegex(ValueError, "audit_splits"):
                audit(self.rows + [val])

    def test_exact_large_bounds(self):
        n = 2**30
        train = Tile("a", "s", "train", n, 0, 2, 1)
        for offset, shared in ((1, 1), (2, 0), (3, 0)):
            test = Tile("b", "s", "test", n + offset, 0, 2, 1)
            self.assertEqual(audit([train, test]).shared_pixels, shared)

    def test_union_per_target(self):
        rows = [Tile(str(i), "s", role, 0, 0, 5, 3)
                for i, role in enumerate(("train", "train", "test", "test"))]
        result = audit(rows)
        self.assertEqual(result.pair_count, 4)
        self.assertEqual(result.shared_pixels, 30)
        self.assertIn("all training", audit_splits(rows).cleanup_error)

    def test_random_against_brute_force(self):
        rng = random.Random(42)
        for _ in range(50):
            rows = [Tile(str(i), rng.choice("ab"), role,
                         rng.randint(-5, 5), rng.randint(-5, 5),
                         rng.randint(1, 6), rng.randint(1, 6))
                    for i, role in enumerate(["train", "val", "test"] * 6)]
            for (left, right), result in audit_splits(rows).pairs.items():
                sources = [t for t in rows if t.split == left]
                targets = [t for t in rows if t.split == right]
                covered = set().union(*(pixels(t) for t in sources))
                expected = {t.id: len(pixels(t) & covered) for t in targets}
                self.assertEqual(result.shared_by_test, expected)
                hits = [(s.id, t.id) for s in sources for t in targets if pixels(s) & pixels(t)]
                self.assertEqual(result.pair_count, len(hits))
                self.assertEqual(result.drop, {s for s, _ in hits})
