# Geospatial Camera Mathematics

## Spatial references
Preserve horizontal WKID/EPSG, vertical datum, units, axis order, source resolution and
coordinate epoch. WGS84 geographic coordinates are angular; convert to a local metric frame
before applying camera distances or collision radii. Feature ingestion requests output WKID
4326 and retains source spatial-reference metadata.

## Local frame and engine conversion
The GIS layer uses local east-north-up metres. The documented game-engine-docs / Modern Cinema
contract is right-handed Y-up, column-major, [0,1] depth. The explicit conversion is:
- engine X = ENU east
- engine Y = ENU up
- engine Z = negative ENU north

This preserves a right-handed Y-up basis. The local tangent-plane transform is suitable for
small scenes only; use a verified projected CRS and geodetic transformation for survey work.
Vertical datum must be known and consistent across source geometries and frame altitude.

## Live terrain acquisition
ArcGIS Elevation at-many-points accepts up to 100 WGS84 coordinate pairs. PXL Director can
sample a local grid up to 10x10 points in memory. The service returns elevations in metres
referenced to mean sea level by default or ellipsoid when requested. The selected vertical
reference must match the scene origin. Esri's current terms prohibit permanently storing the
returned elevation values; the terrain-check workflow therefore emits only the line-of-sight
result and sampling metadata, not the elevation grid.

## Feature geometry and buildings
The feature-layer adapter ingests bounded ArcGIS FeatureServer queries and normalizes supported
point, multipoint, polyline and polygon geometries. Building footprints become camera-scene
subjects and conservative bounding-sphere obstacle proxies. These proxies are coarse screening
geometry only; actual mesh collision and visibility require engine-side geometry.

Road centerlines are preserved in the exported scene for geographic composition, blocking,
route context and sports/documentary location planning. They are not currently treated as
camera collision geometry.

## Viewshed
The ArcGIS Elevation Viewshed task returns polygons representing terrain-based visibility.
Resolution and maximum-distance settings trade precision for service runtime. Viewshed is a
terrain visibility product, not a substitute for building/foliage occlusion or renderer depth
queries. Treat output as geographic evidence with source and DEM resolution metadata.

## Cinematic optimization
Camera candidates should combine:
- framing, subject screen-space scale and safe margins;
- terrain and building clearance;
- terrain-aware viewshed and landmark visibility;
- lens field of view and sensor geometry;
- path speed, acceleration and jerk;
- continuity and edit-transition costs.

A GIS-derived candidate is advisory until the target engine validates the final path against
its renderable scene geometry.
