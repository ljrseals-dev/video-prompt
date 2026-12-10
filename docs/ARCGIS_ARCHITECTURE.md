# ArcGIS Architecture for PXL Director

Status: live-service adapters and scene-export foundations implemented. No account has been
configured and no authenticated/live service call is claimed by this repository change.

## Data flow

1. User supplies authorized HTTPS FeatureServer layer URLs for buildings and roads.
2. ArcGISFeatureLayer reads layer metadata, then queries features with bounded pagination or
   object-ID batches. A configurable maximum feature count limits memory and network use.
3. EsriJSON point, multipoint, polyline and polygon geometries are normalized to GeoJSON.
   The source service URL, layer name, geometry type, source WKID and output WKID accompany data.
4. WGS84 coordinates are transformed to a local ENU metric frame. Vertical datum is mandatory
   at scene export time; the operator must verify that source Z values and frame altitude agree.
5. Scene export preserves ENU geometry and creates a documented game-engine coordinate view:
   right-handed Y-up, column-major, [0,1] projection depth, with ENU mapped to
   (east, up, -north). This matches the documented game-engine-docs / Modern Cinema contract.
6. The camera-scout adapter builds subject and conservative obstacle proxies from building
   geometry. The existing camera scorer can rank candidate poses; the proxies are not mesh
   collision and do not replace the engine's final scene query.

## Live elevation and terrain analysis

- ArcGIS Elevation at-many-points accepts up to 100 WGS84 points per request. The adapter can
  assemble an in-memory local elevation grid of up to 10 by 10 samples and run terrain-only
  line-of-sight checks.
- Elevation values are marked ephemeral. Esri's current service documentation says these
  returned elevation values cannot be permanently stored. Do not cache, write them to scene
  files, manifests, logs, datasets or generated assets. The terrain-check CLI returns only the
  visibility result and request metadata, not the sampled grid.
- The elevation service requires an ArcGIS Location Platform or ArcGIS Online account and an
  appropriately privileged access token. Usage may be billable; review current pricing before
  using the endpoint.
- The Viewshed adapter submits an asynchronous ArcGIS Elevation GP job and exposes status/result
  retrieval. It supports up to 1,000 observer points, a maximum distance up to 50 km, and
  selectable DEM resolution. Service resolution/coverage affects accuracy and runtime.
- Viewshed results represent terrain-surface visibility. They do not include building,
  vegetation, moving-object, atmospheric or renderer-specific occlusion unless those data are
  explicitly part of the source analysis.

## Feature-layer ingestion

Use explicit layer URLs such as a FeatureServer layer endpoint ending in /FeatureServer/{id}.
The adapter reads the layer's object ID field, maxRecordCount and pagination capability. If
pagination is unavailable, it retrieves bounded object-ID batches. It never edits source layers.
The default output spatial reference is WKID 4326; the source WKID is retained as provenance.
Large layers are truncated at the configured max_features limit and flagged in output metadata.

The first normalization supports point, multipoint, polyline and polygon EsriJSON. If the operator
selects a numeric building-height attribute and its units, polygon footprints are extruded into
parametric 3D shells with wall quads and preserved roof/base rings. Roof triangulation is left to
the engine adapter. This is not photogrammetric geometry or a true roof model. It does not yet
decode multipatch/3D Object Scene Layer I3S payloads, textures, material resources, true curves,
raster tiles or full BIM semantics; a native SceneServer/3D Object adapter remains future work.

## OAuth and credentials

- Desktop CLI login uses ArcGIS OAuth Authorization Code with PKCE and a loopback callback.
- Set PXL_ARCGIS_CLIENT_ID to an OAuth app registered with the exact PXL_ARCGIS_REDIRECT_URI.
- Default redirect: http://127.0.0.1:8765/callback. Register it in the ArcGIS OAuth app.
- PXL_ARCGIS_PORTAL_URL may point to ArcGIS Online or an authorized Enterprise portal.
- The CLI stores token JSON in a user config file with mode 0600 where supported. This is
  permission-restricted, not encrypted; use OS keychain or a secret manager on shared systems.
- An explicit PXL_ARCGIS_TOKEN environment variable takes precedence. Never log or commit tokens.
- OAuth login is initiated only by the operator using the CLI; no background login occurs.

## CLI

- pxl2000 arcgis status
- pxl2000 arcgis login
- pxl2000 arcgis sources
- pxl2000 arcgis inspect HTTPS_LAYER_OR_SERVICE_URL
- pxl2000 arcgis ingest --buildings-url URL --roads-url URL --origin-lon LON --origin-lat LAT --vertical-datum DATUM --out scene.json [--height-field FIELD --height-unit m|ft|cm] [--engine-out engine-scene.json --engine-target game_engine_docs|modern_cinema] [--scout-out scout.json]
- pxl2000 arcgis elevation --points-file points.json
- pxl2000 arcgis terrain-check --points-file terrain_request.json
- pxl2000 arcgis viewshed-submit --observers-file observers.json
- pxl2000 arcgis viewshed-status JOB_ID
- pxl2000 arcgis viewshed-result JOB_ID

All live requests are initiated by an explicit CLI command. Elevation and viewshed operations can
consume service credits. No request is made automatically during prompt planning or rendering.

### Input file examples

Point elevation request (the CLI prints only metadata/count; elevation values are never written):

    {"points":[[-89.4,35.1],[-89.401,35.101]],"relative_to":"meanSeaLevel"}

Terrain-check request. Observer and target are local ENU metres relative to origin; the grid
covers a centered rectangle around that origin and must use the same vertical datum:

    {
      "origin":{"longitude_deg":-89.4,"latitude_deg":35.1,"altitude_m":80},
      "relative_to":"meanSeaLevel",
      "grid":{"width_m":500,"height_m":500,"columns":10,"rows":10},
      "observer":[-20,0,5],
      "target":[200,0,5],
      "samples":64,
      "clearance_m":1
    }

Viewshed observer request:

    {"observers":[[-89.4,35.1],[-89.401,35.101]]}

The elevation grid is limited to 100 in-memory samples and 50 km per horizontal dimension.
The point elevation service has its own 50 km bounding-span limit. The 10m, 24m and 30m
viewshed resolutions are limited to a 15 km maximum distance; the service may select coarser
coverage depending on location and requested distance.

## Coordinate and engine conventions

GIS source coordinates are not game-engine coordinates. The scene contains both local ENU
geometry (east, north, up) and a separately transformed engine layer (east, up, -north).
The transform is a local tangent approximation, suitable only for local production scenes.
For survey-grade work, use a verified projected CRS/geodetic transformation and authoritative
vertical datum. The documented engine contract is only asserted for game-engine-docs and
Modern Cinema / Engine Cinema; other engine targets need separately verified adapters.

## Validation boundary

Unit tests cover mocked HTTP responses, pagination, geometry conversion, elevation request
limits, viewshed job submission and ENU-to-engine conversion. No live ArcGIS account, service,
billing configuration, OAuth client, real elevation result, or game engine renderer has been
tested by this change.
