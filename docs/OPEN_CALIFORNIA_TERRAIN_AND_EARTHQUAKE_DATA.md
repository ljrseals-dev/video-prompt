# Open California Terrain and Earthquake Data

Status: provider design and source policy for the next geospatial increment. This document does
not claim that the providers are already connected to the CLI or that a live download was tested.

## Decision: replace the metered elevation dependency for durable terrain

Do not attempt to bypass Esri's storage restriction. Do not persist or redistribute Esri Elevation
at-many-points responses. Instead, add a separate open-data terrain provider that obtains the
actual USGS 3DEP DEM products as downloadable files. The 3DEP products are free and public domain,
with no use restrictions stated by USGS. Once a DEM tile is downloaded from an authorized USGS
distribution endpoint, PXL Director can retain the original tile and derived local products,
subject to retaining its provenance and respecting any third-party source data embedded in
composite products.

Preferred acquisition:
- TNM Access API: https://tnmaccess.nationalmap.gov/api/v1/
- USGS National Map data delivery and LidarExplorer: https://www.usgs.gov/the-national-map-data-delivery/gis-data-download
- 3DEP program, product coverage and terms: https://www.usgs.gov/3d-elevation-program/
- 1/3 arc-second DEM metadata: https://data.usgs.gov/datacatalog/data/USGS%3A3a81321b-c153-416f-98b7-cc8e5f0e17c3
- 1-meter DEM metadata: https://data.usgs.gov/datacatalog/data/USGS%3A77ae0551-c61e-4979-aedd-d797abdcde0e

Use the TNM product search API to discover available products by bounding box and dataset. Download
only products returned by the API. Do not hard-code expiring product URLs. The one-third arc-second
DEM (about 10 m) is a practical statewide baseline; use 1 m DEMs or source lidar only where the
coverage index confirms availability. USGS notes that high-resolution coverage is not uniform.
Do not silently upsample coarse DEMs and label them high resolution.

The new provider should be independent of ArcGIS OAuth and should not request an Esri token,
register an OAuth application, or invoke Esri Elevation. HTTPS is required for transport even
though the user-facing workflow needs no account or login.

## California earthquake and fault overlays

Use these open sources as separate, attributed overlays; do not mistake earthquake observations
for terrain elevation.

| Layer | Source | Intended use | Terms / access |
|---|---|---|---|
| Recent and historical earthquake events | USGS ComCat FDSN Event API | epicenters, origin time, magnitude, depth, event metadata | public API; no user login; use GeoJSON |
| Recent event feeds | USGS real-time GeoJSON feeds | low-latency map overlays | public feed; no user login |
| California earthquake hazard zones | California Geological Survey (CGS) Earthquake Zones of Required Investigation / EQ Zapp | mapped fault-rupture, liquefaction and earthquake-induced landslide zone overlays | California Open Data identifies CC BY attribution; inspect current layer metadata before caching/redistribution |
| California Quaternary faults | CGS / California Open Data Fault Activity Map and Quaternary Faults | fault traces, fault attributes and distance measurements | public access; current dataset record identifies CC BY attribution |
| National Quaternary faults | USGS Quaternary Fault and Fold Database | broader fault context and fault metadata | USGS public-domain GIS/KML downloads |
| Shaking intensity | USGS ShakeMap products associated with ComCat events | event-specific shaking intensity and instrumental ground-motion estimates | use product metadata and event links; distinguish modelled products from station observations |

Primary references:
- USGS ComCat API: https://earthquake.usgs.gov/fdsnws/event/1/application.wadl
- USGS earthquake developer resources: https://earthquake.usgs.gov/data/software/
- USGS Q-Faults and downloadable GIS data: https://www.usgs.gov/programs/earthquake-hazards/earthquake-geology
- California EQ Zapp: https://www.conservation.ca.gov/cgs/sh/eqzapp
- California Open Data earthquake hazard zones: https://publish.data.ca.gov/dataset/earthquake-zones-of-required-investigation1
- California Open Data Fault Activity Map: https://data.ca.gov/@california-department-of-conservation/fault-activity-map-of-california-2010

The EQ Zapp map is a public-facing map, not itself a blanket license to scrape its UI. Consume the
published GIS service or downloadable dataset, inspect its item/service metadata and attribution,
and apply its current license. Use bounded, paginated read-only queries. Never scrape the map
application or assume all CGS layers have identical terms.

## Free, no-login measurement instruments

The open-data increment should expose deterministic local measurements after the relevant data
has been downloaded:

1. **Terrain ruler:** horizontal distance, 3D surface distance, bearing/azimuth and elevation
   difference between two map points.
2. **Elevation profile:** sampled ground profile along a line, with source resolution, vertical
   datum and nodata gaps shown.
3. **Slope and aspect:** local gradient and downhill direction, with units and raster resolution.
4. **Terrain line of sight:** observer-to-target visibility against the downloaded DEM. Return
   visibility and the blocking-distance/terrain summary, not an invented building visibility.
5. **Terrain viewshed:** local CPU viewshed from one or more observer points, bounded by an
   explicit radius and cell-count budget.
6. **Fault proximity:** geodesic distance from a point or footprint to the nearest mapped fault
   trace; show fault name/age/metadata when available. This is a screening measurement, not a
   prediction of earthquake timing or rupture.
7. **Earthquake ruler:** distance and azimuth from a selected site to event epicenters, plus
   event magnitude, depth and origin time. Use a documented geodesic calculation.
8. **ShakeMap inspector:** query an event's available ShakeMap products and display their
   intensity/ground-motion layers with event ID, product version, units and source metadata.
9. **Hazard-zone intersection:** report whether a geometry intersects a mapped CGS zone and
   identify the mapped zone category. Do not call this a parcel determination or engineering
   conclusion.

For every instrument, preserve horizontal CRS, vertical datum, units, source URL, source dataset
ID/version, retrieval timestamp, source resolution, license/attribution, processing version and
nodata handling. Display unavailable coverage distinctly from a measured zero.

## API and CLI shape

Keep this provider separate from the existing authenticated `pxl2000 arcgis` command group:

```text
pxl2000 geo sources
pxl2000 geo terrain search --bbox west,south,east,north --dataset dem_1m|dem_1_3as
pxl2000 geo terrain download --product-id PRODUCT_ID --cache-dir PATH
pxl2000 geo terrain inspect --raster PATH
pxl2000 geo measure distance --from lon,lat --to lon,lat
pxl2000 geo measure profile --raster PATH --line coordinates.json
pxl2000 geo measure slope --raster PATH --point lon,lat
pxl2000 geo measure viewshed --raster PATH --observer lon,lat --radius-m 5000
pxl2000 geo seismic events --bbox west,south,east,north --days 30 --min-magnitude 2
pxl2000 geo seismic faults --bbox west,south,east,north
pxl2000 geo seismic hazard-zones --bbox west,south,east,north
pxl2000 geo seismic shake-map --event-id EVENT_ID
pxl2000 geo measure fault-distance --point lon,lat
```

These are target command names, not commands claimed to exist today. The provider should work
without account registration, OAuth, API keys, paid service credits or cloud fallback. Network
access occurs only after an explicit CLI command; downloaded open datasets are cached locally.
Provide `--offline` for cached-data-only operation and a `sources` command that prints the
provider URL, license, resolution and last retrieval time.

## Technical implementation constraints

- Keep the core install lean. Put raster processing in an optional `geo` extra (for example,
  rasterio/GDAL and pyproj); use Shapely only if its geometry operations are needed. Document
  native GDAL wheel/platform constraints rather than silently installing a system stack.
- Prefer GeoTIFF DEM tiles and LAZ/LAS lidar when coverage warrants it. Do not require a paid
  cloud bucket or AWS requester-pays dataset for the default workflow.
- Mosaic and reproject only into user-selected local cache/output directories. Never modify
  original source tiles.
- Enforce AOI area, product count, download-size, decompressed-size, raster-cell and CPU budgets.
  Validate content type, file signature, dimensions and CRS before processing; use temporary
  files plus atomic rename; never trust a URL or filename returned by a remote service.
- Prevent path traversal and archive extraction attacks. Reject unexpected archive members,
  oversized files, invalid rasters, NaN/Inf coordinates and out-of-range geographic bounds.
- Do not send private site coordinates to a third party by default. A user explicitly requests
  a download/search, and the AOI is sent only to the selected public data provider.
- Keep seismic event data, fault geometry, hazard zones and DEM elevation as separate typed
  layers. A fault trace is not an earthquake event; ShakeMap intensity is not raw station data;
  a hazard-zone polygon is not a site-specific geotechnical report.
- For camera scouting, convert local raster-derived terrain to bounded mesh/heightfield samples
  and combine it with building/road feature layers. Scene exports may include locally acquired
  public-domain DEM-derived terrain plus provenance. The existing Esri ephemeral elevation
  values remain excluded.
- Treat all geospatial outputs as cinematic planning aids, not survey-grade measurements,
  seismic design values, title/zoning determinations or life-safety guidance.

## Acceptance gates

1. Unit tests use fixture GeoTIFFs and mocked TNM/ComCat/CGS responses; no live API is required
   for ordinary CI.
2. Test TNM pagination, empty coverage, multi-product AOIs, interrupted downloads, checksum or
   file-signature failure, malicious archive paths, raster CRS mismatch, nodata, antimeridian and
   invalid coordinate bounds.
3. Test geodesic distance/bearing against known fixtures; test profile, slope, aspect, line of
   sight and viewshed on small synthetic DEMs with known answers.
4. Test event/fault/hazard-zone provenance, license attribution, stable IDs, pagination and
   unavailable-vs-zero handling.
5. Test that no ArcGIS token is requested and no Esri Elevation endpoint is called by this
   provider; ensure no Esri elevation samples enter cache, logs, exports or manifests.
6. Run the full project test suite and report exact output. Until run, mark validation NOT RUN.
7. A real-world data smoke test is opt-in, bounded to one small California AOI, and records only
   product metadata and hashes in CI logs; it must not make tests depend on external uptime.

## Source notes

USGS states that all 3DEP products are free of charge and have no use restrictions. The USGS
National Map offers direct HTTP(S) downloads and REST services; the TNM Access API exposes
datasets, products and services. USGS ComCat provides an unauthenticated FDSN event query API.
CGS earthquake-zone and fault datasets are available through California Open Data and published
GIS services; apply the license and attribution from each current dataset record rather than
assuming one blanket California license.
