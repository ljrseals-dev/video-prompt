# Geospatial Camera Mathematics

## Spatial references
Preserve horizontal WKID/EPSG, vertical datum, units, axis order, source resolution and
coordinate epoch. WGS84 geographic coordinates are angular; convert to a local metric frame
before applying camera distances or collision radii.

## Local frame
The initial implementation approximates a local east-north-up tangent plane:
- east is positive toward increasing longitude;
- north is positive toward increasing latitude;
- up is altitude relative to the frame origin.

For a small local area, the implementation uses a spherical Earth radius and mean-latitude
longitude scale. Use a geodesic/projected-CRS implementation for large areas or survey work.

## Terrain visibility
Elevation-grid sampling uses bilinear interpolation. A line-of-sight ray is sampled between
observer and target. A terrain sample at or above the ray blocks visibility. Missing/nodata
coverage produces an unknown result. This is a terrain-only prefilter; buildings, foliage,
moving objects and actual engine occlusion require a scene-query provider.

## Cinematic optimization
Future camera candidates should combine:
- framing and subject screen-space scale;
- terrain/building clearance and collision;
- terrain-aware visibility and landmark visibility;
- lens field of view and sensor geometry;
- path speed, acceleration and jerk;
- continuity and edit-transition costs.

A GIS-derived candidate is advisory until the engine validates the final path against its
renderable scene geometry.
