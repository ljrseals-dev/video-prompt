"""ArcGIS Elevation viewshed asynchronous geoprocessing adapter."""
from __future__ import annotations
import json, math, re
from .client import ArcGISRestClient, validate_service_url

VIEWSHED_SUBMIT = "https://elevation.arcgis.com/arcgis/rest/services/Tools/Elevation/GPServer/Viewshed/submitJob"

def submit_viewshed(observers, token: str, *, maximum_distance_m: float = 5000,
                    dem_resolution: str = "FINEST", observer_height_m: float = 1.75,
                    surface_offset_m: float = 0.0, client=None) -> dict:
    """Submit explicit WGS84 observer points. This can consume Esri service credits."""
    points=tuple((float(lon),float(lat)) for lon,lat in observers)
    if not points or len(points)>1000: raise ValueError("viewshed requires 1..1000 observers")
    if not 0 < maximum_distance_m <= 50000: raise ValueError("maximum distance must be 1..50000 metres")
    if dem_resolution not in ("FINEST","10m","24m","30m","90m"): raise ValueError("unsupported DEM resolution")
    if dem_resolution in ("10m","24m","30m") and maximum_distance_m>15000: raise ValueError("10m, 24m and 30m DEM resolutions require maximum distance <= 15000m")
    if not math.isfinite(observer_height_m) or not math.isfinite(surface_offset_m) or observer_height_m < 0 or surface_offset_m < 0: raise ValueError("height offsets must be finite and non-negative")
    if not math.isfinite(maximum_distance_m): raise ValueError("maximum distance must be finite")
    for lon,lat in points:
        if not math.isfinite(lon) or not math.isfinite(lat) or not -180<=lon<=180 or not -90<=lat<=90: raise ValueError("invalid WGS84 observer coordinate")
    if not token: raise ValueError("explicit ArcGIS token required")
    feature_set={"geometryType":"esriGeometryPoint","spatialReference":{"wkid":4326},
        "fields":[],"features":[{"geometry":{"x":lon,"y":lat,"spatialReference":{"wkid":4326}},"attributes":{}}
                                for lon,lat in points]}
    api=client or ArcGISRestClient(token=token)
    result=api.post_json(VIEWSHED_SUBMIT,{
        "InputPoints":json.dumps(feature_set),"MaximumDistance":maximum_distance_m,
        "MaximumDistanceUnits":"Meters","DEMResolution":dem_resolution,
        "ObserverHeight":observer_height_m,"ObserverHeightUnits":"Meters",
        "SurfaceOffset":surface_offset_m,"SurfaceOffsetUnits":"Meters",
        "GeneralizeViewshedPolygons":"true"})
    if not result.get("jobId"): raise RuntimeError("viewshed service did not return a job ID")
    return {"job_id":result["jobId"],"job_status":result.get("jobStatus"),
            "service_url":VIEWSHED_SUBMIT.rsplit("/submitJob",1)[0],
            "maximum_distance_m":maximum_distance_m,"dem_resolution":dem_resolution,
            "observer_count":len(points),"credit_usage_possible":True}

def _job_endpoint(job: dict) -> tuple[str,str]:
    job_id=str(job.get("job_id",""))
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",job_id): raise ValueError("invalid ArcGIS viewshed job ID")
    return validate_service_url(job["service_url"]),job_id

def viewshed_status(job: dict, *, client=None) -> dict:
    base,job_id=_job_endpoint(job)
    return (client or ArcGISRestClient()).get_json(base+"/jobs/"+job_id)

def viewshed_result(job: dict, *, client=None) -> dict:
    base,job_id=_job_endpoint(job)
    return (client or ArcGISRestClient()).get_json(base+"/jobs/"+job_id+"/results/OutputViewshed")
