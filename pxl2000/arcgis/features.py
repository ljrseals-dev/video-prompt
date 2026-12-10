"""Bounded ArcGIS FeatureServer ingestion and EsriJSON-to-GeoJSON normalization."""
from __future__ import annotations
from .client import ArcGISRestClient, validate_service_url

class FeatureIngestionError(RuntimeError):
    pass

def _signed_ring_area(ring):
    return sum(ring[i][0]*ring[i+1][1]-ring[i+1][0]*ring[i][1]
               for i in range(len(ring)-1))/2

def _point_in_ring(point, ring):
    x,y=point; inside=False
    for i in range(len(ring)-1):
        x1,y1=ring[i][:2]; x2,y2=ring[i+1][:2]
        if (y1>y)!=(y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1:
            inside=not inside
    return inside

def _polygon_rings_to_geojson(rings):
    if not rings: raise FeatureIngestionError("polygon has no rings")
    outer=[r for r in rings if _signed_ring_area(r)<0]
    holes=[r for r in rings if _signed_ring_area(r)>=0]
    if not outer:
        outer=[rings[0]]
        holes=[r for r in rings[1:]]
    polygons=[[list(reversed(r)) if _signed_ring_area(r)<0 else r] for r in outer]
    for hole in holes:
        owners=[i for i,ring in enumerate(outer) if _point_in_ring(hole[0],ring)]
        if owners:
            owner=min(owners,key=lambda i:abs(_signed_ring_area(outer[i])))
            ring=list(reversed(hole)) if _signed_ring_area(hole)>0 else hole
            polygons[owner].append(ring)
    if len(polygons)==1: return {"type":"Polygon","coordinates":polygons[0]}
    return {"type":"MultiPolygon","coordinates":polygons}

def _geojson_geometry(geometry: dict | None, geometry_type: str | None) -> dict | None:
    if geometry is None: return None
    if "x" in geometry and "y" in geometry:
        coords=[geometry["x"],geometry["y"]]
        if "z" in geometry: coords.append(geometry["z"])
        return {"type":"Point","coordinates":coords}
    if "points" in geometry: return {"type":"MultiPoint","coordinates":geometry["points"]}
    if "paths" in geometry:
        paths=geometry["paths"]
        if len(paths)==1: return {"type":"LineString","coordinates":paths[0]}
        return {"type":"MultiLineString","coordinates":paths}
    if "rings" in geometry: return _polygon_rings_to_geojson(geometry["rings"])
    raise FeatureIngestionError(f"unsupported Esri geometry shape: {geometry_type or 'unknown'}")

class ArcGISFeatureLayer:
    """Read-only, record-bounded feature layer adapter."""
    def __init__(self, client: ArcGISRestClient | None = None):
        self.client=client or ArcGISRestClient()

    def metadata(self, layer_url: str) -> dict:
        return self.client.get_json(validate_service_url(layer_url))

    def query_all(self, layer_url: str, *, where: str = "1=1", out_fields: str = "*",
                  out_wkid: int | None = 4326, page_size: int = 500,
                  max_features: int = 5000) -> dict:
        if not 1<=page_size<=2000 or not 1<=max_features<=50000:
            raise ValueError("page_size must be 1..2000 and max_features 1..50000")
        base=validate_service_url(layer_url)
        meta=self.metadata(base)
        oid=meta.get("objectIdField") or meta.get("objectIdFieldName")
        if not oid: raise FeatureIngestionError("layer has no object ID field; bounded ingestion cannot continue")
        supported=bool(meta.get("advancedQueryCapabilities",{}).get("supportsPagination"))
        server_limit=int(meta.get("maxRecordCount") or page_size)
        size=min(page_size,server_limit,2000)
        features=[]
        if supported:
            offset=0
            while len(features)<max_features:
                params={"where":where,"outFields":out_fields,"returnGeometry":"true",
                    "resultOffset":offset,"resultRecordCount":min(size,max_features-len(features))}
                if out_wkid is not None: params["outSR"]=out_wkid
                page=self.client.get_json(base+"/query",params)
                batch=page.get("features",[])
                if not isinstance(batch,list): raise FeatureIngestionError("invalid features response")
                features.extend(batch); offset+=len(batch)
                if not batch or not page.get("exceededTransferLimit",len(batch)==size): break
        else:
            ids=self.client.get_json(base+"/query",{"where":where,"returnIdsOnly":"true"})
            object_ids=ids.get("objectIds",[])
            if not isinstance(object_ids,list): raise FeatureIngestionError("invalid objectIds response")
            object_ids=object_ids[:max_features]
            for start in range(0,len(object_ids),size):
                params={"objectIds":",".join(map(str,object_ids[start:start+size])),
                    "outFields":out_fields,"returnGeometry":"true"}
                if out_wkid is not None: params["outSR"]=out_wkid
                page=self.client.get_json(base+"/query",params)
                batch=page.get("features",[])
                if not isinstance(batch,list): raise FeatureIngestionError("invalid features response")
                features.extend(batch)
        features=features[:max_features]
        sr=meta.get("extent",{}).get("spatialReference") or meta.get("sourceSpatialReference")
        out_features=[]
        for feature in features:
            if not isinstance(feature,dict): continue
            out_features.append({"type":"Feature","geometry":_geojson_geometry(
                feature.get("geometry"),meta.get("geometryType")),
                "properties":feature.get("attributes") or {}})
        return {"type":"FeatureCollection","features":out_features,
            "pxl2000_source":{"service_url":base,"layer_name":meta.get("name"),
                "geometry_type":meta.get("geometryType"),"object_id_field":oid,
                "source_spatial_reference":sr,"output_wkid":out_wkid,
                "record_count":len(out_features),"max_features":max_features,
                "truncated":len(out_features)>=max_features}}
