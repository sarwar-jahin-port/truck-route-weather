from zoneinfo import ZoneInfo

import tzfpy

from planner.domain.geo import Coordinate


def time_zone_at(place: Coordinate) -> ZoneInfo:
    return ZoneInfo(tzfpy.get_tz(place.lon, place.lat) or "UTC")
