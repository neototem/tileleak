import json
from dataclasses import asdict
from html import escape
from pathlib import Path


def html_report(tiles, audit, error):
    views = [{"key": "-".join(key), "counts": r.shared_by_test, "fraction": r.fraction}
             for key, r in audit.pairs.items()]
    views.sort(key=lambda v: -v["fraction"])
    payload = dict(tiles=[asdict(t) for t in tiles], views=views,
                   drop=sorted(audit.drop), error=error)
    safe = json.dumps(payload).replace("<", "\\u003c")
    return Path(__file__).with_name("report.html").read_text(encoding="utf8").replace(
        "__PAYLOAD__", safe)


def svg_report(tiles, pair, scene=None):
    left, right = pair.split("-")
    scenes = {t.scene for t in tiles if t.split in (left, right)}
    if scene is None and len(scenes) == 1:
        scene = next(iter(scenes))
    if scene not in scenes:
        raise ValueError("select a valid --scene for SVG")
    rows = [t for t in tiles if t.scene == scene and t.split in (left, right)]
    x, y = min(t.x for t in rows), min(t.y for t in rows)
    w = max(t.x+t.w for t in rows)-x
    h = max(t.y+t.h for t in rows)-y
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}">',
             f'<title>{escape(scene)} · {pair}</title>']
    for role, color in ((left, "#6375ea"), (right, "#00ae8e")):
        parts.append(f'<g fill="{color}" fill-opacity=".45" stroke="{color}">')
        for t in rows:
            if t.split == role:
                parts.append(f'<rect x="{t.x}" y="{t.y}" width="{t.w}" height="{t.h}">'
                             f'<title>{escape(t.id)}</title></rect>')
        parts.append("</g>")
    return "".join(parts) + "</svg>\n"
