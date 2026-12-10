"""ArcGIS Elevation service client. Responses are ephemeral and never cached to disk."""
from __future__ import annotations
import math
import httpx

ELEVATION_ENDPOINT = "https://elevation-api.arcgis.com/arcgis/rest/services/elevation-service/v1/elevation/at-many-points"

class ElevationServiceError(RuntimeError):
    pass

def fetch_elevations(points, token: str, *, relative_to: str = "meanSeaLevel",
                     timeout_s: float = 30.0, transport=None) -> dict:
    """Fetch up to 100 WGS84 (lon, lat) points. Caller must not persist results.

    Esri's current service terms prohibit permanently storing returned elevation values.
    """
    pts = tuple((float(lon), float(lat)) for lon, lat in points)
    if not pts or len(pts) > 100:
        raise ValueError("provide between 1 and 100 coordinate pairs")
    if relative_to not in ("meanSeaLevel", "ellipsoid"):
        raise ValueError("relative_to must be meanSeaLevel or ellipsoid")
    for lon, lat in pts:
        if not math.isfinite(lon) or not math.isfinite(lat) or not -179.99 <= lon <= 179.99 or not -85.05 <= lat <= 85.05:
            raise ValueError("coordinates must be finite WGS84 lon/lat within service limits")
    if not token or not token.strip():
        raise ValueError("an explicit ArcGIS access token is required")
    try:
        with httpx.Client(timeout=timeout_s, transport=transport, follow_redirects=False) as client:
            response = client.post(ELEVATION_ENDPOINT,
                json={"f":"json", "relativeTo":relative_to, "coordinates":[list(p) for p in pts]},
                headers={"Authorization":f"Bearer {token}"})
            response.raise_for_status()
            data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ElevationServiceError(f"elevation request failed: {type(exc).__name__}") from exc
    if not isinstance(data, dict) or "error" in data:
        raise ElevationServiceError("elevation service returned an error response")
    values = data.get("result", {}).get("points")
    if not isinstance(values, list) or len(values) != len(pts):
        raise ElevationServiceError("elevation response did not match requested point count")
    return {"relative_to": relative_to, "spatial_reference": (values[0].get("spatialReference") if values else None),
            "points": values, "persistence": "ephemeral_only"}


def fetch_local_elevation_grid(frame, token: str, *, width_m: float, height_m: float,
                              columns: int = 10, rows: int = 10,
                              relative_to: str = "meanSeaLevel", transport=None):
    """Build an in-memory <=100-point local ENU grid. Do not persist this grid.

    frame.altitude_m must use the same vertical datum selected by relative_to.
    """
    from .coordinates import local_to_wgs84
    from .terrain import ElevationGrid
    if not math.isfinite(width_m) or not math.isfinite(height_m) or width_m <= 0 or height_m <= 0 or width_m > 50000 or height_m > 50000:
        raise ValueError("grid width and height must be positive finite metres and no more than 50 km")
    if not 2 <= columns <= 10 or not 2 <= rows <= 10 or columns * rows > 100:
        raise ValueError("grid dimensions must be 2..10 per axis and at most 100 samples")
    east_values=[-width_m/2 + i*width_m/(columns-1) for i in range(columns)]
    north_values=[-height_m/2 + j*height_m/(rows-1) for j in range(rows)]
    coordinates=[]
    for north in north_values:
        for east in east_values:
            lon,lat,_=local_to_wgs84(east,north,0.0,frame)
            coordinates.append((lon,lat))
    result=fetch_elevations(coordinates,token,relative_to=relative_to,transport=transport)
    elevations=[float(p["z"])-frame.altitude_m for p in result["points"]]
    values=tuple(tuple(elevations[j*columns:(j+1)*columns]) for j in range(rows))
    grid=ElevationGrid(values,-width_m/2,-height_m/2,
        width_m/(columns-1),height_m/(rows-1))
    metadata={"sample_count":len(elevations),"relative_to":relative_to,
        "spatial_reference":result["spatial_reference"],"persistence":"ephemeral_only"}
    return grid,metadata
