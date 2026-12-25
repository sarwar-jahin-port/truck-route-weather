"""Groups nearby places into cells that share one forecast."""

from collections.abc import Iterable
from dataclasses import dataclass

from planner.domain.geo import Coordinate

# The free weather service allows 600 places a minute, so one trip must stay well below that.
MAX_CELLS = 400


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
