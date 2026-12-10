"""Explicit ArcGIS token configuration and optional persisted PKCE session."""
from __future__ import annotations
import os

def access_token(environ=None) -> str | None:
    env = os.environ if environ is None else environ
    value = env.get("PXL_ARCGIS_TOKEN", "").strip()
    if value: return value
    if environ is not None: return None
    from .oauth import refresh_saved_token
    return refresh_saved_token()

def portal_url(environ=None) -> str | None:
    env = os.environ if environ is None else environ
    value = env.get("PXL_ARCGIS_PORTAL_URL", "").strip()
    return value.rstrip("/") if value else None
