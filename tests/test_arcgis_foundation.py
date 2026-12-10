import pytest
from pxl2000.arcgis.coordinates import LocalFrame, local_to_wgs84, wgs84_to_local
from pxl2000.arcgis.terrain import ElevationGrid, line_of_sight, sample_elevation
from pxl2000.arcgis.client import ArcGISConfigurationError, validate_service_url
from pxl2000.arcgis.auth import access_token
from pxl2000.arcgis.catalog import list_sources

def test_local_coordinate_round_trip():
    frame=LocalFrame(-89.4, 35.1, 80)
    xyz=wgs84_to_local(-89.399,35.101,105,frame)
    lon,lat,alt=local_to_wgs84(*xyz,frame)
    assert lon == pytest.approx(-89.399, abs=1e-6)
    assert lat == pytest.approx(35.101, abs=1e-6)
    assert alt == pytest.approx(105)

def test_grid_bilinear_interpolation():
    grid=ElevationGrid(((0,10),(20,30)),0,0,10,10)
    assert sample_elevation(grid,5,5) == pytest.approx(15)
    assert sample_elevation(grid,-1,0) is None

def test_terrain_visibility_and_blockage():
    clear=ElevationGrid(((0,0,0),(0,0,0),(0,0,0)),0,0,10,10)
    blocked=ElevationGrid(((0,0,0),(0,20,0),(0,0,0)),0,0,10,10)
    assert line_of_sight(clear,(0,0,10),(20,20,10),samples=8)["visible"] is True
    assert line_of_sight(blocked,(0,0,10),(20,20,10),samples=8)["visible"] is False

def test_url_requires_https_and_no_embedded_secrets():
    assert validate_service_url("https://example.com/arcgis/rest") == "https://example.com/arcgis/rest"
    for url in ("http://example.com/a","https://user:pass@example.com/a","https://example.com/a?token=x"):
        with pytest.raises(ArcGISConfigurationError): validate_service_url(url)

def test_credentials_are_not_guessed():
    assert access_token({}) is None

def test_catalog_has_sources():
    assert {x["id"] for x in list_sources()} >= {"terrain_elevation","world_imagery","world_topo","custom_feature_layer"}

def test_rest_client_sends_bearer_token_in_header_only():
    import httpx
    from pxl2000.arcgis.client import ArcGISRestClient
    seen={}
    def handler(request):
        seen["authorization"]=request.headers.get("authorization")
        seen["query"]=request.url.query.decode() if isinstance(request.url.query,bytes) else request.url.query
        return httpx.Response(200,json={"name":"demo"})
    transport=httpx.MockTransport(handler)
    result=ArcGISRestClient(token="secret-test-token",transport=transport).service_info(
        "https://example.com/arcgis/rest/services/demo/MapServer")
    assert result["name"] == "demo"
    assert seen["authorization"] == "Bearer secret-test-token"
    assert "secret-test-token" not in seen["query"]
