import pytest
from pxl2000.google_consent import (GoogleConsentError, consent_granted, feature_info,
                                    list_features, require_consent)

def test_registry_has_all_requested_service_families():
    keys={x["key"] for x in list_features()}
    assert {"gemini_api","vertex_gemini","youtube_upload","youtube_readonly",
            "drive_file","drive_metadata","cloud_storage"} <= keys

def test_no_consent_by_default():
    assert not consent_granted("youtube_upload", {})
    # Empty environment does not grant anything.
    assert not consent_granted("youtube_upload", {"PXL_CONSENT_YOUTUBE_UPLOAD":"false"})
    with pytest.raises(GoogleConsentError):
        require_consent("youtube_upload", {})

def test_explicit_opt_in_is_required():
    feature=require_consent("youtube_upload", {"PXL_CONSENT_YOUTUBE_UPLOAD":"true"})
    assert "youtube.upload" in feature.scopes[0]

def test_drive_uses_narrow_file_scope():
    assert feature_info("drive_file")["scopes"] == ["https://www.googleapis.com/auth/drive.file"]

def test_unknown_feature_rejected():
    with pytest.raises(KeyError): require_consent("drive_everything", {})
