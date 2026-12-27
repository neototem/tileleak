"""Additional boundary checks for manifest and geometry handling."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from tileleak import Tile, audit, audit_splits, load_tiles
from tileleak.audit import union_area
from tileleak.cli import coverage
from tileleak.report import svg_report


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.train = Tile("a", "a", "train", 0, 0, 4, 4)

    def compare(self, *args):
        return audit([self.train, Tile("b", "a", "test", *args)]).shared_pixels

    def test_touch_bottom(self):
        self.assertEqual(self.compare(0, 4, 4, 4), 0)

    def test_touch_corner(self):
        self.assertEqual(self.compare(4, 4, 1, 1), 0)

    def test_single_pixel(self):
        self.assertEqual(self.compare(3, 3, 4, 4), 1)

    def test_contained(self):
        self.assertEqual(self.compare(1, 1, 2, 2), 4)

    def test_enclosing(self):
        self.assertEqual(self.compare(-1, -1, 6, 6), 16)

    def test_different_scene(self):
        other = Tile("b", "b", "test", 0, 0, 4, 4)
        self.assertEqual(audit([other, self.train]).fraction, 0)

    def test_empty_union(self):
        self.assertEqual(union_area([]), 0)

    def test_nested_union(self):
        self.assertEqual(union_area([(0, 5, 0, 5), (1, 3, 1, 3)]), 25)

    def test_gaps(self):
        self.assertEqual(union_area([(0, 3, 0, 1), (0, 3, 2, 3)]), 6)

    def test_bad_split(self):
        with self.assertRaises(ValueError):
            Tile("b", "a", "dev", 0, 0, 1, 1)

    def test_empty_id(self):
        with self.assertRaises(ValueError):
            Tile(" ", "a", "val", 0, 0, 1, 1)

    def test_empty_scene(self):
        with self.assertRaises(ValueError):
            Tile("b", "", "val", 0, 0, 1, 1)

    def test_validation_only_holdout(self):
        val = Tile("v", "a", "valid", 5, 5, 2, 2)
        self.assertEqual(list(audit_splits([self.train, val]).pairs), [("train", "val")])

    def test_drop_union(self):
        val = Tile("v", "a", "val", 0, 0, 1, 1)
        test = Tile("t", "a", "test", 3, 3, 1, 1)
        result = audit_splits([self.train, val, test])
        self.assertEqual(result.drop, {"a"})
        self.assertFalse(result.holdout_conflict)

    def test_unknown_scene(self):
        with self.assertRaises(ValueError):
            svg_report([self.train], "train-test", "other")

    def test_blank_label(self):
        with self.assertRaises(ValueError):
            coverage([{"label": " "}], "label", set())

    def read(self, raw):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.csv"
            path.write_text(raw, encoding="utf8")
            return load_tiles(path)

    def test_duplicate_headers(self):
        with self.assertRaises(ValueError):
            self.read("id,id,scene,split,x,y,w,h\n")

    def test_bad_integer(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            self.read("id,scene,split,x,y,w,h\na,a,train,0,0,4.1,4\n")

    def test_bom(self):
        self.assertEqual(self.read("\ufeffid,scene,split,x,y,w,h\na,a,train,0,0,4,4\n"),
                         [self.train])

    def test_missing_value(self):
        with self.assertRaises(ValueError):
            self.read("id,scene,split,x,y,w,h\na,a,train,0,0,4\n")
