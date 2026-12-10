# ArcGIS Authentication and Data Governance

## OAuth registration and login

1. Register a user-authentication OAuth application in ArcGIS Online or your ArcGIS Enterprise
   portal. Select the Authorization Code with PKCE flow.
2. Register the exact loopback redirect URI used by the CLI. The default is
   http://127.0.0.1:8765/callback.
3. Set PXL_ARCGIS_CLIENT_ID to the application ID.
4. Optionally set PXL_ARCGIS_PORTAL_URL for Enterprise; ArcGIS Online is the default.
5. Run pxl2000 arcgis login. A browser opens for user authentication and consent.
6. The local callback validates the state parameter and exchanges the authorization code with
   the PKCE verifier. The CLI saves the token response to the user config directory.

The token file is permission-restricted to mode 0600 where supported, but it is not encrypted.
Use an OS keychain or secret manager on shared or managed systems. Set PXL_ARCGIS_TOKEN to
override the saved token for one process. Do not put tokens in URLs, source files, scene JSON,
logs, screenshots or committed configuration.

OAuth app registration and account privileges remain operator responsibilities. This repo does
not bundle an ArcGIS client ID, client secret, account, portal, subscription or billing setup.

## Data and service rules

- Use authorized HTTPS service endpoints and provider-approved credentials.
- Use provider-authorized APIs, licensed feeds or datasets the operator owns.
- Preserve source URL, layer identity, retrieval time where available, attribution, license,
  horizontal WKID, vertical datum, units, resolution and cache restrictions.
- Review Esri service terms, attribution requirements, account privileges and current pricing
  before running metered location or analysis services.
- ArcGIS Elevation at-many-points accepts at most 100 points per request. Esri's current
  documentation explicitly says returned elevation values cannot be permanently stored.
  PXL Director therefore keeps sampled values in memory for the terrain check and does not
  write them to disk or include them in exported scenes.
- Viewshed is an asynchronous geoprocessing operation. It can consume service credits; the CLI
  submits only after an explicit operator command. Review DEM coverage and resolution limits.
- Feature ingestion is read-only. It is bounded by max_features and page-size limits; it does
  not edit, delete or publish source data.
- Do not scrape portals or bulk-harvest commercial/property/people datasets.
- Keep private location datasets local unless cloud transfer is explicitly requested.
- Revoke OAuth credentials and remove the local token file when disconnecting an account.

## People and property data

Property and directory modules must use licensed feeds or operator-owned data. Public
professional directory fields are limited to work identity/contact channels. Private residential
addresses, personal phone numbers, family relationships, sensitive traits and private-person
lookup are out of scope. Do not enrich identity or infer personal attributes.

## Engineering and production safety

Geospatial geometry, blueprint metadata and camera scouting are planning aids. They are not
survey certification, title verification, legal due diligence, zoning determinations, engineering
calculations, stamped construction documents, code compliance or professional approval.
Validate the coordinate reference, vertical datum, survey control, data freshness and licensing
with qualified sources before real-world decisions.
