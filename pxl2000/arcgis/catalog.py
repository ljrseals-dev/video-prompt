"""Curated ArcGIS service catalog; URLs are examples, not live service guarantees."""
from __future__ import annotations
import json
from pathlib import Path

def load_catalog(path: str | Path | None = None) -> dict:
    source = Path(path) if path else Path(__file__).resolve().parents[2] / "profiles" / "arcgis_sources.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("sources"), list):
        raise ValueError("unsupported ArcGIS source catalog")
    return data

def list_sources(path: str | Path | None = None) -> list[dict]:
    return load_catalog(path)["sources"]
