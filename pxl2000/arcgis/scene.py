"""GeoJSON-to-local-ENU normalization, 3D building shells and camera-scout handoff."""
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

def _extrude_buildings(buildings: dict, height_field: str, height_unit: str) -> list[dict]:
    factors={"m":1.0,"ft":0.3048,"cm":0.01}
    if height_unit not in factors: raise ValueError("height_unit must be m, ft or cm")
    models=[]
    for index,feature in enumerate(buildings["features"]):
        geometry=feature.get("geometry") or {}
        kind=geometry.get("type")
        coords=geometry.get("coordinates")
        polygons=coords if kind=="MultiPolygon" else [coords] if kind=="Polygon" else []
        if not polygons: continue
        props=feature.get("properties") or {}
        try: height=float(props.get(height_field))*factors[height_unit]
        except (TypeError,ValueError): continue
        if not math.isfinite(height) or height<=0: continue
        walls=[]; roof_rings=[]; base_rings=[]
        for polygon in polygons:
            for ring in polygon:
                if len(ring)<4: continue
                base=[list(point) for point in ring]
                top=[[point[0],point[1],point[2]+height] for point in ring]
                base_rings.append(_enu_to_engine(base))
                roof_rings.append(_enu_to_engine(top))
                for j in range(len(ring)-1):
                    walls.append(_enu_to_engine([ring[j],ring[j+1],top[j+1],top[j]]))
        if not roof_rings: continue
        models.append({"asset_id":str(props.get("OBJECTID") or props.get("objectid") or index),
            "name":str(props.get("name") or props.get("building_name") or f"building_{index}"),
            "geometry_type":"parametric_extruded_building_shell",
            "height_m":height,"base_rings":base_rings,"roof_rings":roof_rings,"wall_quads":walls,
            "coordinate_system":"right_handed_y_up_meters",
            "roof_triangulation":"deferred_to_engine_adapter; ring topology and holes preserved"})
    return models

def build_scene(buildings: dict, roads: dict, frame: LocalFrame, *,
                vertical_datum: str, scene_name: str = "ArcGIS production scene",
                height_field: str | None = None, height_unit: str = "m") -> dict:
    if not isinstance(vertical_datum,str) or not vertical_datum.strip(): raise ValueError("vertical_datum must be explicit")
    b=normalize_feature_collection(buildings,frame,source_label="buildings")
    r=normalize_feature_collection(roads,frame,source_label="roads")
    building_models=_extrude_buildings(b,height_field,height_unit) if height_field else []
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
        "engine_layers":engine_layers,"building_models":building_models,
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

def camera_scout_input(scene: dict, *, height_field: str | None = None, height_unit: str = "m") -> dict:
    if scene.get("schema")!="pxl2000.geospatial-scene/1": raise ValueError("unsupported scene schema")
    height_factors={"m":1.0,"ft":0.3048,"cm":0.01}
    if height_unit not in height_factors: raise ValueError("height_unit must be m, ft or cm")
    layer=next(x for x in scene["layers"] if x["id"]=="buildings")
    subjects=[]; obstacles=[]
    for index,feature in enumerate(layer["data"]["features"]):
        summary=_summary(feature)
        if summary is None: continue
        enu_center,radius=summary
        center=(enu_center[0],enu_center[2],-enu_center[1])
        props=feature.get("properties") or {}
        if height_field and props.get(height_field) is not None:
            try:
                height_m=float(props[height_field])*height_factors[height_unit]
                if math.isfinite(height_m) and height_m>0:
                    center=(center[0],center[1]+height_m/2,center[2])
                    radius=math.sqrt(radius*radius+(height_m/2)**2)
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
