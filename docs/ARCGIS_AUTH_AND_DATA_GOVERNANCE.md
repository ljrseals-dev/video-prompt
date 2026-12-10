# ArcGIS Authentication and Data Governance

- Prefer public, attribution-compliant services for prototypes; use organization-controlled
  ArcGIS Online or Enterprise layers for private production data.
- Configure only HTTPS service endpoints and keep bearer tokens in a secret manager or
  process environment. The REST client sends explicit tokens in the Authorization header,
  never as query parameters.
- The initial REST client accepts an explicit token and does not implement OAuth, token
  refresh, interactive login, or user impersonation.
- Never commit access tokens, portal passwords, client secrets or private location datasets.
- Apply least privilege and verify service-specific access controls.
- Confirm Esri licensing, attribution, export, offline caching, redistribution and derivative
  data terms before retaining or shipping map tiles, imagery, elevation or feature data.
- Keep user-provided location inputs local unless a cloud lookup is explicitly requested.
- Record source, retrieval time, spatial reference, resolution, vertical datum and license
  metadata with every derived scene asset.
- Remove cached private datasets and revoke credentials when disconnecting an account.
