"""WGS84 longitude/latitude to a local east-north-up tangent frame."""
from __future__ import annotations
from dataclasses import dataclass
import math
EARTH_RADIUS_M = 6371008.8

@dataclass(frozen=True)
class LocalFrame:
    longitude_deg: float
    latitude_deg: float
    altitude_m: float = 0.0
    def __post_init__(self):
        if not -180 <= self.longitude_deg <= 180 or not -90 <= self.latitude_deg <= 90:
            raise ValueError("origin must be valid WGS84 longitude/latitude")
        if not math.isfinite(self.altitude_m):
            raise ValueError("altitude must be finite")

def wgs84_to_local(longitude_deg: float, latitude_deg: float, altitude_m: float,
                   frame: LocalFrame) -> tuple[float, float, float]:
    """Approximate local ENU tangent-plane coordinates in metres; best for local scenes."""
    if not -180 <= longitude_deg <= 180 or not -90 <= latitude_deg <= 90:
        raise ValueError("coordinates must be valid WGS84 longitude/latitude")
    lat0, lat = math.radians(frame.latitude_deg), math.radians(latitude_deg)
    dlat = lat - lat0
    dlon = math.radians(longitude_deg - frame.longitude_deg)
    east = EARTH_RADIUS_M * dlon * math.cos((lat + lat0) / 2)
    north = EARTH_RADIUS_M * dlat
    up = altitude_m - frame.altitude_m
    return east, north, up

def local_to_wgs84(east_m: float, north_m: float, up_m: float,
                   frame: LocalFrame) -> tuple[float, float, float]:
    lat0 = math.radians(frame.latitude_deg)
    lat = lat0 + north_m / EARTH_RADIUS_M
    lon = math.radians(frame.longitude_deg) + east_m / (EARTH_RADIUS_M * math.cos(lat0))
    return math.degrees(lon), math.degrees(lat), frame.altitude_m + up_m
