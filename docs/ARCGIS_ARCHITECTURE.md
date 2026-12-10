# ArcGIS Architecture for PXL Director

Status: initial offline-first foundation. This is not a complete ArcGIS product integration.
The REST client, local coordinate transforms, elevation-grid analysis and source catalog are
implemented as a starting layer. Live service access, imagery downloads, ArcGIS OAuth, scene
export adapters and engine integrations remain future work.

## Architecture

1. **Provider boundary** — read-only ArcGIS REST client for user-supplied HTTPS service URLs.
   Public services may work without credentials; secured services accept an explicit
   `PXL_ARCGIS_TOKEN`. No interactive login, token refresh or credential discovery occurs.
2. **Source catalog** — declarative catalog of example elevation, imagery, topographic and
   user-owned feature-layer sources. Verify service availability, terms, attribution and
   authentication before use.
3. **Coordinate layer** — WGS84 longitude/latitude/altitude to a local east-north-up frame.
   The current tangent-plane approximation is suitable for local scenes, not continental
   distances or survey-grade geodesy. Preserve source WKID, vertical datum and units in
   production datasets.
4. **Offline spatial core** — elevation grids support bilinear sampling and sampled terrain
   line-of-sight. Unknown grid coverage returns unknown visibility rather than a false clear.
   This check does not account for buildings, trees, weather, refraction or dynamic objects.
5. **Cinematic layer** — future terrain, urban, aerial, documentary and sports scouts will
   consume normalized spatial data and submit candidate poses to the camera scorer.
6. **Engine adapters** — future adapters convert local ENU data to each engine's documented
   coordinate and matrix convention; no renderer control is claimed.

## Authentication and privacy

- The REST client is read-only and requires HTTPS.
- Tokens are read from `PXL_ARCGIS_TOKEN` only when explicitly provided and sent in an HTTPS Authorization bearer header, not query parameters.
- Never put tokens in URLs, source files, scene JSON, logs, screenshots or committed configs.
- Configure `PXL_ARCGIS_PORTAL_URL` only as deployment metadata; the foundation does not
  perform OAuth or exchange credentials.
- Treat imagery, feature data and elevation as licensed third-party data. Preserve attribution,
  terms, credits, source URL, retrieval date, spatial reference and cache restrictions.
- Avoid collecting precise location data unless the user explicitly supplies it for the
  location-scouting task. Scene files may reveal sensitive locations; keep them local by default.

## Coordinate and camera conventions

The GIS layer uses WGS84 longitude/latitude and metres for local ENU coordinates. Camera
mathematics and engine adapters must explicitly convert ENU into the target engine frame.
Never assume EPSG:4326 degrees are metres or that vertical elevation shares the horizontal
datum. For production-grade projects, use an authoritative projected CRS and geodetic library
rather than the local approximation.

## CLI

- `pxl2000 arcgis status` — report configured portal and whether a token is present (never print it).
- `pxl2000 arcgis sources` — list catalog source IDs and intended use.
- `pxl2000 arcgis inspect URL` — query service metadata (requires network when run).

## Future milestones

- Secure OAuth authorization-code flow with state/PKCE and token storage.
- Layer discovery, pagination, rate limits, retries and response-size caps.
- Elevation profile acquisition with datum/resolution metadata.
- Feature-layer normalization for buildings, roads, venues and obstacles.
- Viewshed and visibility calculations against actual terrain/mesh geometry.
- Scene export with source provenance and engine-specific transforms.
- Terrain/urban/aerial/documentary/sports camera scouts and real engine consumption.

## Validation boundary

Unit tests are authored for coordinate round-tripping, interpolation, terrain visibility,
URL validation, token defaults and catalog loading. They have not yet been executed in this
change; no live ArcGIS service or authenticated account is claimed.
