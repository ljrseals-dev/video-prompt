"""GeoJSON-to-local-ENU normalization and game-engine camera-scout handoff."""
from __future__ import annotations
import json, math
from pathlib import Path
from .coordinates import LocalFrame, wgs84_to_local

def _positions(coords, frame):
    if isinstance(coords,(list,tuple)) and len(coords)>=2 and all(isinstance(v,(int,float)) for v in coords[:2]):
        z=float(coords[2]) if len(coords)>2 else frame.altitude_m
        return list(wgs84_to_local(float(coords[0]),float(coords[1]),z,frame))
    if isinstance(coords,(list,tuple)): return [_positions(v,frame) for v in coords]
    raise ValueError("unsupported GeoJSON coordinate structure")

def _enu_to_engine(coords):
    if isinstance(coords,(list,tuple)) and len(coords)>=3 and all(isinstance(v,(int,float)) for v in coords[:3]):
        return [coords[0],coords[2],-coords[1]]
    if isinstance(coords,(list,tuple)): return [_enu_to_engine(v) for v in coords]
    raise ValueError("unsupported local coordinate structure")

def normalize_feature_collection(collection: dict, frame: LocalFrame, *, source_label: str) -> dict:
    if collection.get("type")!="FeatureCollection" or not isinstance(collection.get("features"),list):
        raise ValueError("expected a GeoJSON FeatureCollection")
    out=[]
    for feature in collection["features"]:
        geom=feature.get("geometry")
        normalized=None if geom is None else {"type":geom["type"],"coordinates":_positions(geom["coordinates"],frame)}
        out.append({"type":"Feature","geometry":normalized,"properties":feature.get("properties") or {}})
    return {"type":"FeatureCollection","features":out,
        "source":{"label":source_label,"source_metadata":collection.get("pxl2000_source",{})}}

def build_scene(buildings: dict, roads: dict, frame: LocalFrame, *,
                vertical_datum: str, scene_name: str = "ArcGIS production scene") -> dict:
    if not vertical_datum.strip(): raise ValueError("vertical_datum must be explicit")
    b=normalize_feature_collection(buildings,frame,source_label="buildings")
    r=normalize_feature_collection(roads,frame,source_label="roads")
    engine_layers=[]
    for layer in (b,r):
        engine_features=[]
        for feature in layer["features"]:
            geom=feature.get("geometry")
            if geom:
                engine_features.append({"type":"Feature","geometry":{"type":geom["type"],
                    "coordinates":_enu_to_engine(geom["coordinates"])},
                    "properties":feature.get("properties") or {}})
            else: engine_features.append(feature)
        engine_layers.append({"id":layer["source"]["label"],
            "data":{"type":"FeatureCollection","features":engine_features}})
    return {"schema":"pxl2000.geospatial-scene/1","name":scene_name,
        "coordinate_system":{"name":"local_enu","axes":["east","north","up"],"units":"m",
            "source_horizontal_crs":"EPSG:4326","vertical_datum":vertical_datum,
            "origin_wgs84":{"longitude":frame.longitude_deg,"latitude":frame.latitude_deg,
                            "altitude_m":frame.altitude_m},
            "transform_accuracy":"local tangent approximation; not survey grade"},
        "engine_contract":{"handedness":"right-handed","up_axis":"Y","projection_depth":[0,1],
            "matrix_layout":"column-major","enu_to_engine":"(east, up, -north)",
            "engine_profiles":["game_engine_docs","modern_cinema"]},
        "layers":[{"id":"buildings","kind":"building_geometry","data":b},
                  {"id":"roads","kind":"road_centerlines","data":r}],
        "engine_layers":engine_layers,
        "provenance":{"elevation_policy":"do not persist Esri Elevation service point responses",
                      "source_attribution_required":True}}

def _vertices(coords):
    if isinstance(coords,(list,tuple)) and len(coords)>=2 and all(isinstance(v,(int,float)) for v in coords[:2]):
        yield coords
    elif isinstance(coords,(list,tuple)):
        for child in coords: yield from _vertices(child)

def _summary(feature):
    geom=feature.get("geometry") or {}
    pts=list(_vertices(geom.get("coordinates",[])))
    if not pts: return None
    xs=[p[0] for p in pts]; ys=[p[1] for p in pts]; zs=[p[2] if len(p)>2 else 0 for p in pts]
    center=((min(xs)+max(xs))/2,(min(ys)+max(ys))/2,(min(zs)+max(zs))/2)
    radius=max(0.5,math.sqrt((max(xs)-min(xs))**2+(max(ys)-min(ys))**2+(max(zs)-min(zs))**2)/2)
    return center,radius

def camera_scout_input(scene: dict, *, height_field: str | None = None) -> dict:
    if scene.get("schema")!="pxl2000.geospatial-scene/1": raise ValueError("unsupported scene schema")
    layer=next(x for x in scene["layers"] if x["id"]=="buildings")
    subjects=[]; obstacles=[]
    for index,feature in enumerate(layer["data"]["features"]):
        summary=_summary(feature)
        if summary is None: continue
        enu_center,radius=summary
        center=(enu_center[0],enu_center[2],-enu_center[1])
        props=feature.get("properties") or {}
        if height_field and props.get(height_field) is not None:
            try: radius=max(radius,float(props[height_field])/2)
            except (TypeError,ValueError): pass
        name=str(props.get("name") or props.get("building_name") or f"building_{index}")
        subjects.append({"name":name,"center":list(center),"radius_m":radius,"importance":1.0})
        obstacles.append({"center":list(center),"radius_m":radius,"kind":"conservative_building_proxy"})
    if not subjects: raise ValueError("building layer has no usable geometry")
    return {"subjects":subjects,"obstacles":obstacles,
            "coordinate_system":"right_handed_y_up_meters","enu_to_engine":"(east, up, -north)",
            "source_scene_schema":scene["schema"],
            "limitations":["Building geometry is approximated by bounding spheres for camera pre-scoring.",
                           "Use engine mesh collision and depth/visibility queries for final validation.",
                           "Road centerlines are retained in scene export but not treated as camera obstacles."]}

def export_scene(scene: dict, path: str | Path) -> Path:
    target=Path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(scene,indent=2)+"\n",encoding="utf-8")
    return target
