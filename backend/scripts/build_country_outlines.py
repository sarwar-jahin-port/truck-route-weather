"""Build the bundled country outlines from Natural Earth's countries (public domain).

Download ne_10m_admin_0_countries.geojson from
https://github.com/nvkelso/natural-earth-vector/tree/master/geojson, then run:

    uv run python -m scripts.build_country_outlines path/to/file.geojson
"""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

from planner.providers.map_data import OUTLINE_FILE

# Straight-line error allowed when dropping points. 0.01 degrees is about 0.7 miles.
TOLERANCE_DEGREES = 0.01
# Smaller islands are left out, so places on them count as part of the nearest mainland.
MIN_SQUARE_MILES = 2000.0
# The two source files disagree on one code.
CODES_USED_BY_CITIES = {"SDS": "SSD"}

Point = tuple[float, float]


def main(source: Path) -> None:
    features = json.loads(source.read_text(encoding="utf-8"))["features"]
    lines = []
    for feature in features:
        shape = feature["geometry"]
        polygons = shape["coordinates"]
        if shape["type"] == "Polygon":
            polygons = [polygons]
        rings = sorted((polygon[0] for polygon in polygons), key=_square_miles, reverse=True)
        code = feature["properties"]["ADM0_A3"]
        code = CODES_USED_BY_CITIES.get(code, code)
        for index, ring in enumerate(rings):
            if index == 0 or _square_miles(ring) >= MIN_SQUARE_MILES:
                row = [code, _simplify([(p[1], p[0]) for p in ring])]
                lines.append(json.dumps(row, separators=(",", ":")))
    OUTLINE_FILE.write_text(
        '{"source": "Natural Earth 1:10m countries, public domain",\n'
        ' "columns": ["country", "outline as lat, lon"],\n'
        ' "lands": [\n' + ",\n".join(lines) + "\n]}\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(lines)} outlines to {OUTLINE_FILE}")


def _square_miles(ring: list[list[float]]) -> float:
    doubled = 0.0
    for a, b in pairwise(ring):
        doubled += (b[0] - a[0]) * (math.sin(math.radians(a[1])) + math.sin(math.radians(b[1])))
    return abs(math.radians(doubled) / 2) * 3958.8**2


def _simplify(ring: list[Point]) -> list[Point]:
    """Drop points that lie within the tolerance of a straight line (Douglas-Peucker)."""
    keep = {0, len(ring) // 2, len(ring) - 1}
    spans = [(0, len(ring) // 2), (len(ring) // 2, len(ring) - 1)]
    while spans:
        start, end = spans.pop()
        if end - start < 2:
            continue
        distance, index = max(
            (_off_line(ring[i], ring[start], ring[end]), i) for i in range(start + 1, end)
        )
        if distance > TOLERANCE_DEGREES:
            keep.add(index)
            spans += [(start, index), (index, end)]
    return [(round(ring[i][0], 3), round(ring[i][1], 3)) for i in sorted(keep)]


def _off_line(point: Point, a: Point, b: Point) -> float:
    length = math.dist(a, b)
    if length == 0:
        return math.dist(point, a)
    along = ((point[0] - a[0]) * (b[0] - a[0]) + (point[1] - a[1]) * (b[1] - a[1])) / length**2
    along = min(max(along, 0.0), 1.0)
    return math.dist(point, (a[0] + along * (b[0] - a[0]), a[1] + along * (b[1] - a[1])))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
