import json
import pytest
import httpx
from pxl2000.arcgis.features import ArcGISFeatureLayer, _geojson_geometry
from pxl2000.arcgis.elevation import fetch_elevations
from pxl2000.arcgis.viewshed import submit_viewshed
from pxl2000.arcgis.coordinates import LocalFrame
from pxl2000.arcgis.scene import build_scene, camera_scout_input

class FakeFeatureClient:
    def __init__(self): self.calls=[]
    def get_json(self,url,params=None):
        self.calls.append((url,params))
        if not params:
            return {"name":"Buildings","objectIdField":"OBJECTID",
                "advancedQueryCapabilities":{"supportsPagination":True},
                "maxRecordCount":2,"geometryType":"esriGeometryPolygon",
                "extent":{"spatialReference":{"wkid":3857}}}
        offset=params.get("resultOffset",0)
        if offset==0:
            return {"features":[{"geometry":{"rings":[[[0,0],[0.001,0],[0.001,0.001],[0,0]]]},
                "attributes":{"OBJECTID":1,"name":"Tower"}}],"exceededTransferLimit":False}
        return {"features":[],"exceededTransferLimit":False}

def test_feature_layer_paginates_and_preserves_provenance():
    client=FakeFeatureClient()
    result=ArcGISFeatureLayer(client).query_all(
        "https://example.org/arcgis/rest/services/Buildings/FeatureServer/0",max_features=20)
    assert result["type"]=="FeatureCollection"
    assert result["features"][0]["properties"]["name"]=="Tower"
    assert result["pxl2000_source"]["output_wkid"]==4326
    assert len(client.calls)==2

def test_esri_geometry_normalizes_point_line_polygon():
    assert _geojson_geometry({"x":1,"y":2,"z":3},"point")["coordinates"]==[1,2,3]
    assert _geojson_geometry({"paths":[[[0,0],[1,1]]]},"polyline")["type"]=="LineString"
    assert _geojson_geometry({"rings":[[[0,0],[1,0],[1,1],[0,0]]]},"polygon")["type"]=="Polygon"

def test_elevation_client_uses_bearer_header_and_ephemeral_policy():
    seen={}
    def handler(request):
        seen["auth"]=request.headers.get("authorization")
        seen["body"]=json.loads(request.content)
        return httpx.Response(200,json={"elevationInfo":{"relativeTo":"meanSeaLevel"},
            "result":{"points":[{"x":-89.4,"y":35.1,"z":82.0,"spatialReference":{"wkid":4326,"vcsWkid":105700}}]}})
    result=fetch_elevations([(-89.4,35.1)],"demo-token",transport=httpx.MockTransport(handler))
    assert seen["auth"]=="Bearer demo-token"
    assert "token" not in seen["body"]
    assert result["points"][0]["z"]==82.0
    assert result["persistence"]=="ephemeral_only"
    with pytest.raises(ValueError): fetch_elevations([(0,0)]*101,"token")

def test_viewshed_submits_bounded_feature_set():
    class Fake:
        def post_json(self,url,data):
            assert url.endswith("/Viewshed/submitJob")
            payload=json.loads(data["InputPoints"])
            assert len(payload["features"])==1
            assert data["DEMResolution"]=="FINEST"
            return {"jobId":"job-123","jobStatus":"esriJobSubmitted"}
    result=submit_viewshed([(-89.4,35.1)],"token",client=Fake())
    assert result["job_id"]=="job-123"
    assert result["credit_usage_possible"] is True

def test_scene_export_converts_enu_to_documented_y_up_engine_frame():
    buildings={"type":"FeatureCollection","features":[{"type":"Feature",
        "geometry":{"type":"Polygon","coordinates":[[[-89.4,35.1,5],[-89.3999,35.1,5],
            [-89.3999,35.1001,5],[-89.4,35.1,5]]]},
        "properties":{"name":"Studio","height_m":20}}]}
    roads={"type":"FeatureCollection","features":[{"type":"Feature",
        "geometry":{"type":"LineString","coordinates":[[-89.4,35.1],[-89.3999,35.1001]]},
        "properties":{"name":"Access road"}}]}
    scene=build_scene(buildings,roads,LocalFrame(-89.4,35.1,0),vertical_datum="MSL",height_field="height_m")
    assert scene["engine_contract"]["enu_to_engine"]=="(east, up, -north)"
    point=scene["layers"][0]["data"]["features"][0]["geometry"]["coordinates"][0][0]
    engine=scene["engine_layers"][0]["data"]["features"][0]["geometry"]["coordinates"][0][0]
    assert engine[0]==pytest.approx(point[0])
    assert engine[1]==pytest.approx(point[2])
    assert engine[2]==pytest.approx(-point[1])
    assert scene["building_models"][0]["height_m"]==pytest.approx(20)
    assert len(scene["building_models"][0]["wall_quads"])==3
    from pxl2000.arcgis.engine_adapters import adapt_scene
    adapted=adapt_scene(scene,"game_engine_docs")
    assert adapted["schema"]=="pxl2000.engine-scene/1"
    assert adapted["provenance"]["native_renderer_execution"] is False
    scout=camera_scout_input(scene,height_field="height_m")
    assert scout["subjects"][0]["name"]=="Studio"
    assert scout["subjects"][0]["center"][1]==pytest.approx(15)
    assert scout["coordinate_system"]=="right_handed_y_up_meters"

def test_ephemeral_local_elevation_grid_uses_requested_vertical_reference():
    from pxl2000.arcgis.elevation import fetch_local_elevation_grid
    from pxl2000.arcgis.coordinates import LocalFrame
    seen={}
    def handler(request):
        body=json.loads(request.content)
        seen["relativeTo"]=body["relativeTo"]
        points=[]
        for lon,lat in body["coordinates"]:
            points.append({"x":lon,"y":lat,"z":100.0,"spatialReference":{"wkid":4326,"vcsWkid":105700}})
        return httpx.Response(200,json={"result":{"points":points}})
    grid,meta=fetch_local_elevation_grid(LocalFrame(-89.4,35.1,90), "token",
        width_m=100,height_m=100,columns=2,rows=2,transport=httpx.MockTransport(handler))
    assert seen["relativeTo"]=="meanSeaLevel"
    assert grid.values_m==((10.0,10.0),(10.0,10.0))
    assert meta["persistence"]=="ephemeral_only"

def test_oauth_token_file_is_private_where_supported(monkeypatch,tmp_path):
    import os,stat
    from pxl2000.arcgis import oauth
    path=tmp_path/"arcgis-token.json"
    monkeypatch.setenv("PXL_ARCGIS_TOKEN_FILE",str(path))
    oauth._save_token({"access_token":"test","expires_at":123})
    assert oauth._read_token()["access_token"]=="test"
    if os.name=="posix":
        assert stat.S_IMODE(path.stat().st_mode)==0o600

def test_feature_layer_falls_back_to_bounded_object_id_batches():
    class FakeNoPaging:
        def get_json(self,url,params=None):
            if not params:
                return {"objectIdField":"OID","advancedQueryCapabilities":{"supportsPagination":False},
                    "maxRecordCount":2,"geometryType":"esriGeometryPoint"}
            if params.get("returnIdsOnly"):
                return {"objectIds":[1,2,3]}
            ids=params["objectIds"].split(",")
            return {"features":[{"geometry":{"x":float(i),"y":float(i)},
                "attributes":{"OID":int(i)}} for i in ids]}
    result=ArcGISFeatureLayer(FakeNoPaging()).query_all(
        "https://example.org/arcgis/rest/services/Places/FeatureServer/0",max_features=3)
    assert len(result["features"])==3
    assert [x["properties"]["OID"] for x in result["features"]]==[1,2,3]

def test_esri_disjoint_outer_rings_become_multipolygon_and_holes_are_grouped():
    from pxl2000.arcgis.features import _geojson_geometry
    outer_a=[[0,0],[0,2],[2,2],[2,0],[0,0]]
    hole_a=[[0.5,0.5],[1.5,0.5],[1.5,1.5],[0.5,1.5],[0.5,0.5]]
    outer_b=[[3,0],[3,2],[5,2],[5,0],[3,0]]
    result=_geojson_geometry({"rings":[outer_a,hole_a,outer_b]},"esriGeometryPolygon")
    assert result["type"]=="MultiPolygon"
    assert len(result["coordinates"])==2
    assert len(result["coordinates"][0])==2

def test_cli_arcgis_status_is_local_and_does_not_require_login(capsys,monkeypatch,tmp_path):
    monkeypatch.setenv("PXL_ARCGIS_TOKEN_FILE",str(tmp_path/"missing-token.json"))
    from pxl2000.cli import main
    assert main(["arcgis","status"])==0
    assert "access token:" in capsys.readouterr().out


def test_oauth_rejects_non_https_portal(monkeypatch):
    from pxl2000.arcgis.oauth import _portal, ArcGISOAuthError
    monkeypatch.setenv("PXL_ARCGIS_PORTAL_URL","http://example.org/portal")
    with pytest.raises(ArcGISOAuthError):
        _portal()

def test_viewshed_rejects_bad_job_ids_and_resolution_distance():
    from pxl2000.arcgis.viewshed import viewshed_status
    with pytest.raises(ValueError):
        viewshed_status({"job_id":"../secret","service_url":"https://example.org/GPServer/Viewshed"})
    with pytest.raises(ValueError):
        submit_viewshed([(-89.4,35.1)],"token",maximum_distance_m=20000,dem_resolution="10m")

def test_elevation_grid_rejects_extent_beyond_service_limit():
    from pxl2000.arcgis.elevation import fetch_local_elevation_grid
    with pytest.raises(ValueError):
        fetch_local_elevation_grid(LocalFrame(-89.4,35.1,0),"token",
            width_m=50001,height_m=100,columns=2,rows=2)
