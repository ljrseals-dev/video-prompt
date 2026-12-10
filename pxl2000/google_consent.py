"""Google integration scope registry and explicit-consent guard.

This module never starts OAuth, contacts Google, or stores credentials. Provider adapters
must call require_consent() before initiating a user-data operation.
"""
from __future__ import annotations
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class GoogleFeature:
    key: str
    description: str
    scopes: tuple[str, ...]
    consent_env: str
    credential_env: str

FEATURES = {
    "gemini_api": GoogleFeature("gemini_api", "Send selected prompts/assets to Gemini API", (), "PXL_CONSENT_GEMINI_API", "GEMINI_API_KEY"),
    "vertex_gemini": GoogleFeature("vertex_gemini", "Send selected prompts/assets to Gemini on Vertex AI", ("https://www.googleapis.com/auth/cloud-platform",), "PXL_CONSENT_VERTEX_GEMINI", "GOOGLE_APPLICATION_CREDENTIALS"),
    "youtube_upload": GoogleFeature("youtube_upload", "Upload selected rendered videos to the authorized YouTube channel", ("https://www.googleapis.com/auth/youtube.upload",), "PXL_CONSENT_YOUTUBE_UPLOAD", "PXL_GOOGLE_OAUTH_CLIENT_FILE"),
    "youtube_readonly": GoogleFeature("youtube_readonly", "Read the authorized YouTube account", ("https://www.googleapis.com/auth/youtube.readonly",), "PXL_CONSENT_YOUTUBE_READONLY", "PXL_GOOGLE_OAUTH_CLIENT_FILE"),
    "drive_file": GoogleFeature("drive_file", "Create/open files explicitly selected or shared with this app", ("https://www.googleapis.com/auth/drive.file",), "PXL_CONSENT_DRIVE_FILE", "PXL_GOOGLE_OAUTH_CLIENT_FILE"),
    "drive_metadata": GoogleFeature("drive_metadata", "Read metadata for files accessible through a selected-file workflow", ("https://www.googleapis.com/auth/drive.metadata.readonly",), "PXL_CONSENT_DRIVE_METADATA", "PXL_GOOGLE_OAUTH_CLIENT_FILE"),
    "cloud_storage": GoogleFeature("cloud_storage", "Read/write objects in a configured Cloud Storage bucket under IAM", ("https://www.googleapis.com/auth/devstorage.read_write",), "PXL_CONSENT_CLOUD_STORAGE", "GOOGLE_APPLICATION_CREDENTIALS"),
}

class GoogleConsentError(PermissionError):
    """Raised when a Google feature has not received explicit local opt-in."""

def feature_info(key: str) -> dict:
    try: f = FEATURES[key]
    except KeyError as exc: raise KeyError(f"unknown Google feature: {key}") from exc
    return {"key":f.key,"description":f.description,"scopes":list(f.scopes),
            "consent_env":f.consent_env,"credential_env":f.credential_env}

def consent_granted(key: str, environ=None) -> bool:
    try: f=FEATURES[key]
    except KeyError as exc: raise KeyError(f"unknown Google feature: {key}") from exc
    env=os.environ if environ is None else environ
    return env.get(f.consent_env,"").strip().lower() in {"1","true","yes","on"}

def require_consent(key: str, environ=None) -> GoogleFeature:
    try: f=FEATURES[key]
    except KeyError as exc: raise KeyError(f"unknown Google feature: {key}") from exc
    if not consent_granted(key,environ):
        raise GoogleConsentError(f"Google feature {key!r} is disabled; explicit opt-in requires {f.consent_env}=true")
    return f

def list_features() -> list[dict]:
    return [feature_info(k) for k in FEATURES]
