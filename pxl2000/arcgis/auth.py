"""Explicit environment-based ArcGIS credentials; never starts an OAuth flow."""
from __future__ import annotations
import os

def access_token(environ=None) -> str | None:
    env = os.environ if environ is None else environ
    value = env.get("PXL_ARCGIS_TOKEN", "").strip()
    return value or None

def portal_url(environ=None) -> str | None:
    env = os.environ if environ is None else environ
    value = env.get("PXL_ARCGIS_PORTAL_URL", "").strip()
    return value.rstrip("/") if value else None
