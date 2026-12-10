"""Explicit CLI workflows for live ArcGIS services."""
from __future__ import annotations
import json, sys
from pathlib import Path

def run_extended(a) -> int:
    from .auth import access_token
    if a.action == "login":
        from .oauth import login
        try: print(json.dumps(login(),indent=2)); return 0
        except Exception as exc:
            print(f"ArcGIS login failed: {exc}",file=sys.stderr); return 2
    if a.action == "ingest":
        from .features import ArcGISFeatureLayer
        from .coordinates import LocalFrame
        from .scene import build_scene,export_scene,camera_scout_input
        try:
            if a.origin_lon is None or a.origin_lat is None or not a.buildings_url or not a.roads_url:
                raise ValueError("ingest requires --buildings-url, --roads-url, --origin-lon and --origin-lat")
            if not a.vertical_datum:
                raise ValueError('ingest requires --vertical-datum; verify the source vertical datum')
            adapter=ArcGISFeatureLayer()
            buildings=adapter.query_all(a.buildings_url,max_features=a.max_features)
            roads=adapter.query_all(a.roads_url,max_features=a.max_features)
            frame=LocalFrame(a.origin_lon,a.origin_lat,a.origin_alt)
            scene=build_scene(buildings,roads,frame,vertical_datum=a.vertical_datum,scene_name=a.name,
                height_field=a.height_field,height_unit=a.height_unit)
            target=export_scene(scene,a.out)
            print(f"scene exported: {target}")
            print(f"buildings: {len(buildings['features'])}; roads: {len(roads['features'])}")
            if a.engine_out:
                from .engine_adapters import export_engine_scene
                engine_path=export_engine_scene(scene,a.engine_target,a.engine_out)
                print(f"engine adapter export: {engine_path} ({a.engine_target})")
            if a.scout_out:
                scout=camera_scout_input(scene,height_field=a.height_field,height_unit=a.height_unit)
                Path(a.scout_out).write_text(json.dumps(scout,indent=2)+"\n",encoding="utf-8")
                print(f"camera scout input: {a.scout_out}")
            return 0
        except Exception as exc:
            print(f"ArcGIS ingestion failed: {exc}",file=sys.stderr); return 2
    if a.action == "elevation":
        from .elevation import fetch_elevations
        try:
            request=json.loads(Path(a.points_file).read_text(encoding="utf-8"))
            result=fetch_elevations(request["points"],access_token(),relative_to=request.get("relative_to","meanSeaLevel"))
            print("NOTICE: elevation results are ephemeral; values are not printed or written to disk.")
            summary={k:result[k] for k in ("relative_to","spatial_reference","persistence")}
            summary["sample_count"]=len(result["points"])
            print(json.dumps(summary,indent=2)); return 0
        except Exception as exc:
            print(f"Elevation request failed: {exc}",file=sys.stderr); return 2

    if a.action == "terrain-check":
        from .elevation import fetch_local_elevation_grid
        from .coordinates import LocalFrame
        from .terrain import line_of_sight
        try:
            request=json.loads(Path(a.points_file).read_text(encoding="utf-8"))
            origin=request["origin"]
            frame=LocalFrame(origin["longitude_deg"],origin["latitude_deg"],origin["altitude_m"])
            grid,meta=fetch_local_elevation_grid(frame,access_token(),
                width_m=request["grid"]["width_m"],height_m=request["grid"]["height_m"],
                columns=request["grid"].get("columns",10),rows=request["grid"].get("rows",10),
                relative_to=request.get("relative_to","meanSeaLevel"))
            report=line_of_sight(grid,tuple(request["observer"]),tuple(request["target"]),
                samples=request.get("samples",64),clearance_m=request.get("clearance_m",0.0))
            print(json.dumps({"terrain_line_of_sight":report,"elevation_sampling":meta,
                "warning":"Elevation samples are ephemeral and must not be persisted."},indent=2))
            return 0
        except Exception as exc:
            print(f"Terrain check failed: {exc}",file=sys.stderr); return 2
    if a.action == "viewshed-submit":
        from .viewshed import submit_viewshed
        try:
            request=json.loads(Path(a.observers_file).read_text(encoding="utf-8"))
            job=submit_viewshed(request["observers"],access_token(),maximum_distance_m=a.maximum_distance,
                dem_resolution=a.dem_resolution,observer_height_m=a.observer_height,surface_offset_m=a.surface_offset)
            print(json.dumps(job,indent=2)); return 0
        except Exception as exc:
            print(f"Viewshed submission failed: {exc}",file=sys.stderr); return 2
    if a.action in ("viewshed-status","viewshed-result"):
        from .viewshed import viewshed_status,viewshed_result
        job={"job_id":a.url,"service_url":"https://elevation.arcgis.com/arcgis/rest/services/Tools/Elevation/GPServer/Viewshed"}
        try:
            result=viewshed_status(job) if a.action=="viewshed-status" else viewshed_result(job)
            print(json.dumps(result,indent=2)); return 0
        except Exception as exc:
            print(f"Viewshed request failed: {exc}",file=sys.stderr); return 2
    return 2
