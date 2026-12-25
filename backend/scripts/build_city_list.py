"""Build the bundled city list from Natural Earth's populated places (public domain).

Download ne_10m_populated_places_simple.geojson from
https://github.com/nvkelso/natural-earth-vector/tree/master/geojson, then run:

    uv run python -m scripts.build_city_list path/to/file.geojson
"""

import json
import sys
from pathlib import Path

from planner.providers.map_data import CITY_FILE

COUNTRIES_NAMED_BY_REGION = {"USA", "CAN"}


def main(source: Path) -> None:
    places = json.loads(source.read_text(encoding="utf-8"))["features"]
    rows = []
    for place in (feature["properties"] for feature in places):
        by_region = place["adm0_a3"] in COUNTRIES_NAMED_BY_REGION and place["adm1name"]
        name = " ".join(place["name"].split()).replace("Ft. ", "Fort ")
        region = place["adm1name"] if by_region else place["adm0name"]
        position = [round(place["latitude"], 4), round(place["longitude"], 4)]
        rows.append([name, region, place["adm0_a3"], *position, place["pop_max"]])
    rows.sort(key=lambda row: (row[1], row[0]))

    lines = ",\n".join(f"  {json.dumps(row, ensure_ascii=False)}" for row in rows)
    CITY_FILE.write_text(
        '{"source": "Natural Earth 1:10m populated places, public domain",\n'
        ' "columns": ["name", "region", "country", "lat", "lon", "population"],\n'
        f' "cities": [\n{lines}\n]}}\n',
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} cities to {CITY_FILE}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
