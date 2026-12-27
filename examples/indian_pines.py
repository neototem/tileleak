"""Audit a local SpectralFormer MAT file. Requires scipy for this example only."""
import argparse
from scipy.io import loadmat
from tileleak import Tile, audit


def crops(masks, size):
    radius = size // 2
    for key, role in (("TR", "train"), ("TE", "test")):
        mask = masks[key]
        height, width = mask.shape
        for i, j in zip(*mask.nonzero()):
            x, y = int(j), int(i)
            left, top = max(0, x-radius), max(0, y-radius)
            right, bottom = min(width, x+radius+1), min(height, y+radius+1)
            yield Tile(f"{key}-{x}-{y}", "IndianPines", role, left, top,
                       right-left, bottom-top)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    masks = loadmat(parser.parse_args().file, variable_names=["TR", "TE"])
    if masks["TR"].shape != masks["TE"].shape:
        parser.error("mask shapes differ")
    for size in (1, 3, 5, 7):
        result = audit(crops(masks, size), max_hits=0)
        print(size, len(result.affected), result.shared_pixels, result.test_pixels,
              len(result.drop))
