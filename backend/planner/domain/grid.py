"""Groups nearby places into cells that share one forecast."""

from collections.abc import Iterable
from dataclasses import dataclass

from planner.domain.geo import Coordinate

# The free weather service allows 600 places a minute, so one trip must stay below that in total.
MAX_CELLS = 350
MAX_CORRIDOR_CELLS = 200

# Half a degree is 25 to 35 miles, so a corridor reaches about that far beyond each road.
CORRIDOR_START_TENTHS = 5


@dataclass(frozen=True, slots=True)
class Grid:
    tenths: int
    """Cell size in tenths of a degree. Whole tenths let coarse and fine grids share places."""

    @property
    def degrees(self) -> float:
        return self.tenths / 10

    def cell(self, place: Coordinate) -> Coordinate:
        """The centre of the cell that contains a place."""
        return Coordinate(self._snap(place.lat), self._snap(place.lon))

    def _snap(self, degrees: float) -> float:
        return round(degrees * 10 / self.tenths) * self.tenths / 10


def grid_for(places: Iterable[Coordinate]) -> Grid:
    """The finest grid that covers all places within the limit."""
    places = list(places)
    grid = Grid(tenths=1)
    while len({grid.cell(place) for place in places}) > MAX_CELLS:
        grid = Grid(grid.tenths + 1)
    return grid


def corridor(places: Iterable[Coordinate]) -> tuple[Grid, list[Coordinate]]:
    """Cells under a line of places and one more on each side, for drawing a heatmap."""
    places = list(places)
    grid = Grid(tenths=CORRIDOR_START_TENTHS)
    while len(cells := _with_neighbours(grid, places)) > MAX_CORRIDOR_CELLS:
        grid = Grid(grid.tenths + 1)
    return grid, sorted(cells, key=lambda cell: (cell.lat, cell.lon))


def _with_neighbours(grid: Grid, places: Iterable[Coordinate]) -> set[Coordinate]:
    steps = (-grid.degrees, 0.0, grid.degrees)
    cells = set()
    for lat, lon in {(cell.lat, cell.lon) for cell in map(grid.cell, places)}:
        for north in steps:
            for east in steps:
                near = grid.cell(Coordinate(lat + north, lon + east))
                if abs(near.lat) <= 90 and abs(near.lon) <= 180:
                    cells.add(near)
    return cells
