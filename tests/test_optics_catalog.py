import pytest
from pxl2000.optics import build_rig, camera_fov, field_of_view, list_cameras, load_catalog, nd_exposure_factor, period_profile

def test_catalog_ids_are_unique_and_spans_film_and_digital():
    data=load_catalog(); ids=[x["id"] for x in data["cameras"]]
    assert len(ids)==len(set(ids))
    assert {"bell_howell_2709","mitchell_bnc","arri_alexa35","sony_venice2"} <= set(ids)

def test_period_mode_returns_mitchell_for_1940():
    assert "mitchell_bnc" in {x["id"] for x in period_profile(1940)["cameras"]}

def test_period_mode_discloses_curated_shortlist():
    assert "not exhaustive" in period_profile(2026)["warning"]

def test_fov_uses_camera_sensor_dimensions():
    assert camera_fov("sony_venice2",50)["horizontal_degrees"] == pytest.approx(39.6,abs=0.5)

def test_fov_rejects_invalid_dimensions():
    with pytest.raises(ValueError): field_of_view(50,0,24)

def test_nd_exposure_factor():
    assert nd_exposure_factor(3)==pytest.approx(8)
    with pytest.raises(ValueError): nd_exposure_factor(-1)

def test_rig_mount_and_component_validation():
    rig=build_rig("arri_alexa35","LPL",accessories=["matte_box"],filters=["nd_09"])
    assert rig["accessories"][0]["id"]=="matte_box"
    with pytest.raises(ValueError): build_rig("sony_venice2","B4")

def test_camera_filtering():
    assert all(x["medium"]=="Digital" for x in list_cameras(medium="Digital"))
    assert "bell_howell_2709" in {x["id"] for x in list_cameras(year=1920)}
