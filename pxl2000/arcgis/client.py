"""Small ArcGIS REST client. No credential discovery or interactive login."""
from __future__ import annotations
from urllib.parse import urlparse
import httpx
from .auth import access_token

class ArcGISConfigurationError(ValueError):
    pass

class ArcGISRequestError(RuntimeError):
    pass

def validate_service_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ArcGISConfigurationError("ArcGIS service URL must be an absolute HTTPS URL")
    if parsed.username or parsed.password:
        raise ArcGISConfigurationError("credentials must not be embedded in service URLs")
    if parsed.query or parsed.fragment:
        raise ArcGISConfigurationError("service URL must not contain query strings or fragments")
    return url.rstrip("/")

class ArcGISRestClient:
    """Read-only-by-default ArcGIS REST client for public or authorized services."""
    def __init__(self, token: str | None = None, timeout_s: float = 20.0,
                 transport=None):
        self._token = token if token is not None else access_token()
        self._timeout = timeout_s
        self._transport = transport

    def get_json(self, url: str, params: dict | None = None) -> dict:
        endpoint = validate_service_url(url)
        query = {"f": "json", **(params or {})}
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport,
                              follow_redirects=False) as client:
                response = client.get(endpoint, params=query, headers=headers)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ArcGISRequestError(f"ArcGIS request failed: {type(exc).__name__}") from exc
        if not isinstance(payload, dict):
            raise ArcGISRequestError("ArcGIS returned a non-object JSON response")
        if "error" in payload:
            error = payload["error"]
            code = error.get("code", "unknown") if isinstance(error, dict) else "unknown"
            raise ArcGISRequestError(f"ArcGIS service error (code {code})")
        return payload


    def post_json(self, url: str, data: dict) -> dict:
        endpoint = validate_service_url(url)
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        payload = {"f": "json", **(data or {})}
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport,
                              follow_redirects=False) as client:
                response = client.post(endpoint, data=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ArcGISRequestError(f"ArcGIS request failed: {type(exc).__name__}") from exc
        if not isinstance(result, dict):
            raise ArcGISRequestError("ArcGIS returned a non-object JSON response")
        if "error" in result:
            error = result["error"]
            code = error.get("code", "unknown") if isinstance(error, dict) else "unknown"
            raise ArcGISRequestError(f"ArcGIS service error (code {code})")
        return result

    def service_info(self, service_url: str) -> dict:
        return self.get_json(service_url)

    def query_features(self, layer_url: str, where: str = "1=1",
                       out_fields: str = "*", return_geometry: bool = True,
                       result_record_count: int = 1000) -> dict:
        if not where.strip() or result_record_count < 1 or result_record_count > 2000:
            raise ValueError("where must be non-empty and result_record_count must be 1..2000")
        return self.get_json(validate_service_url(layer_url) + "/query", {
            "where": where, "outFields": out_fields,
            "returnGeometry": str(bool(return_geometry)).lower(),
            "resultRecordCount": result_record_count,
        })
