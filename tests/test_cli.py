import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree

from tileleak.cli import main
from .test_audit import EXAMPLES


class CLI(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "input.csv"
        self.out = self.path.with_name("out.csv")
        self.raw = ("id,scene,split,x,y,w,h,label\n"
                    "a,s&,train,0,0,4,4,tree\n"
                    'b,s&,train,6,0,4,4,"snow, ice"\n'
                    "c,s&,test,2,2,4,4,roof\n")
        self.path.write_text(self.raw)

    def cli(self, *args, code=1):
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            status = main(list(map(str, args)))
        self.assertEqual(status, code, stream.getvalue())
        return stream.getvalue()

    def test_json_cleanup(self):
        data = json.loads(self.cli(self.path, "--json", "--clean", self.out))
        self.assertEqual(data["drop"], ["a"])
        self.assertEqual(data["hits"], [{"train":"a", "test":"c", "box":[2,4,2,4]}])
        self.assertIn('"snow, ice"', self.out.read_text())
        self.cli(self.out, code=0)

    def test_demo(self):
        self.cli("--demo", "--per-tile", self.out, code=0)
        self.assertEqual(len(self.out.read_text().splitlines()), 5)

    def test_holdout_conflict(self):
        self.path.write_text(self.raw + "v,s&,valid,3,3,2,2,roof\n")
        error = self.cli(self.path, "--clean", self.out, code=2)
        self.assertIn("validation and test", error)
        self.assertFalse(self.out.exists())

    def test_label_loss(self):
        self.path.write_text(self.raw.replace("roof", "tree"))
        self.cli(self.path, "--label", "label", "--clean", self.out, code=2)
        self.assertFalse(self.out.exists())

    def test_missing_before(self):
        data = json.loads(self.cli(self.path, "--json", "--label", "label"))
        self.assertEqual(data["labels"]["missing_before"], ["roof"])
        self.assertFalse(data["labels"]["lost"])

    def test_protect_original(self):
        self.cli(self.path, "--clean", self.path, code=2)
        self.assertEqual(self.raw, self.path.read_text())

    def test_three_way(self):
        data = json.loads(self.cli(EXAMPLES/"splits.csv", "--json", "--clean", self.out))
        self.assertEqual(data["pairs"]["train-val"]["pair_count"], 12)
        self.assertEqual(data["pairs"]["train-test"]["pair_count"], 0)
        self.cli(self.out, code=0)

    def test_svg(self):
        self.cli(self.path, "--svg", self.out)
        ElementTree.parse(self.out)

    def test_svg_selection(self):
        self.cli(EXAMPLES/"splits.csv", "--svg", self.out, code=2)
        self.cli(EXAMPLES/"splits.csv", "--svg", self.out, "--pair", "train-val",
                 "--scene", "south")
        ElementTree.parse(self.out)

    def test_html_escape(self):
        self.path.write_text(self.raw.replace("c,s&", "</script><img>,s&"))
        self.cli(self.path, "--html", self.out)
        html = self.out.read_text(encoding="utf8")
        self.assertNotIn("</script><img>", html)
        self.assertNotIn("__PAYLOAD__", html)
