from hypothesis import given
from hypothesis import strategies as st

from planner.domain.geo import Coordinate
from planner.domain.grid import MAX_CELLS, MAX_CORRIDOR_CELLS, Grid, corridor, grid_for


def test_nearby_places_share_a_cell() -> None:
    grid = grid_for([Coordinate(41.88, -87.63)])

    assert grid.degrees == 0.1
    assert grid.cell(Coordinate(41.88, -87.63)) == Coordinate(41.9, -87.6)
    assert grid.cell(Coordinate(41.93, -87.57)) == Coordinate(41.9, -87.6)
    assert grid.cell(Coordinate(41.96, -87.63)) == Coordinate(42.0, -87.6)


def test_the_grid_grows_only_when_the_limit_is_passed() -> None:
    line = [Coordinate(40, -120 + index / 10) for index in range(MAX_CELLS + 1)]

    assert grid_for(line[:-1]).tenths == 1
    assert grid_for(line).tenths == 2


places = st.builds(Coordinate, st.floats(-90, 90), st.floats(-180, 180))


@given(places, st.integers(1, 9))
def test_a_cell_is_close_to_its_place_and_stable(place: Coordinate, tenths: int) -> None:
    grid = Grid(tenths)
    cell = grid.cell(place)

    assert abs(cell.lat - place.lat) <= grid.degrees / 2 + 1e-9
    assert abs(cell.lon - place.lon) <= grid.degrees / 2 + 1e-9
    assert grid.cell(cell) == cell


def test_a_corridor_has_the_cells_under_the_road_and_beside_it() -> None:
    grid, cells = corridor([Coordinate(40, -100), Coordinate(40, -99.5)])

    assert grid.degrees == 0.5
    assert len(cells) == 12
    assert Coordinate(40.5, -100.5) in cells


def test_a_long_corridor_uses_larger_cells() -> None:
    grid, cells = corridor([Coordinate(40, -120 + index / 10) for index in range(450)])

    assert grid.degrees > 0.5
    assert len(cells) <= MAX_CORRIDOR_CELLS
