from dataclasses import dataclass
from .audit import Audit, _audit_pair


@dataclass
class SplitAudit:
    pairs: dict[tuple[str, str], Audit]
    train_count: int
    drop: set[str]

    @property
    def pair_count(self):
        return sum(result.pair_count for result in self.pairs.values())

    @property
    def holdout_conflict(self):
        result = self.pairs.get(("val", "test"))
        return result is not None and result.pair_count > 0

    @property
    def cleanup_error(self):
        if self.holdout_conflict:
            return "validation and test tiles overlap. Rebuild the held-out splits before cleanup"
        if len(self.drop) == self.train_count:
            return "cleanup would remove all training tiles. Split the scene before tiling"
        return None


def audit_splits(tiles, *, max_hits=None):
    """Audit every present pair. max_hits limits stored examples per pair."""
    if max_hits is not None and (type(max_hits) is not int or max_hits < 0):
        raise ValueError("max_hits must be a nonnegative integer")
    rows = list(tiles)
    if len({t.id for t in rows}) != len(rows):
        raise ValueError("duplicate tile id")
    roles = {t.split for t in rows}
    if "train" not in roles or not roles.intersection({"val", "test"}):
        raise ValueError("need at least one train tile and one val or test tile")
    pairs = {}
    drop = set()
    for source, target in (("train", "val"), ("train", "test"), ("val", "test")):
        if {source, target} <= roles:
            result = _audit_pair(rows, source, target, max_hits)
            pairs[source, target] = result
            if source == "train":
                drop.update(result.drop)
    return SplitAudit(pairs, sum(t.split == "train" for t in rows), drop)
