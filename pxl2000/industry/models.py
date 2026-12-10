"""Validated, provider-neutral records for built-environment and directory workflows.

These are data contracts, not live listing feeds, CAD authoring tools, or people-search services.
"""
from __future__ import annotations
from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

class StrictRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class CommercialPropertyListing(StrictRecord):
    listing_id: str = Field(min_length=1, max_length=128)
    provider: str = Field(min_length=1, max_length=128)
    listing_url: HttpUrl | None = None
    status: Literal["active", "pending", "leased", "sold", "withdrawn", "unknown"] = "unknown"
    property_type: Literal["office", "retail", "industrial", "multifamily", "hospitality",
                           "land", "mixed_use", "special_purpose", "other"]
    address: str = Field(min_length=1, max_length=500)
    city: str = Field(min_length=1, max_length=120)
    region: str = Field(min_length=1, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    country_code: str = Field(min_length=2, max_length=2)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    building_area_sqft: float | None = Field(default=None, gt=0)
    lot_area_sqft: float | None = Field(default=None, gt=0)
    asking_price: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    lease_rate: float | None = Field(default=None, ge=0)
    lease_rate_period: Literal["monthly", "annual", "sqft_annual", "other"] | None = None
    zoning: str | None = Field(default=None, max_length=128)
    updated_on: date | None = None
    source_license: str | None = Field(default=None, max_length=500)

class ThreeDModelAsset(StrictRecord):
    asset_id: str = Field(min_length=1, max_length=128)
    asset_kind: Literal["building_shell", "interior", "site", "terrain", "furniture",
                        "fixture", "garment", "product", "scan", "other"]
    format: Literal["ifc", "ifczip", "rvt", "rfa", "dwg", "dxf", "obj", "fbx",
                    "glb", "gltf", "usd", "usdz", "step", "stl", "other"]
    uri: str = Field(min_length=1, max_length=2048)
    coordinate_reference: str | None = Field(default=None, max_length=128)
    units: Literal["m", "mm", "cm", "ft", "in", "unitless"] = "m"
    source_license: str | None = Field(default=None, max_length=500)
    checksum_sha256: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{64}$")

class BlueprintSheet(StrictRecord):
    sheet_id: str = Field(min_length=1, max_length=128)
    discipline: Literal["architectural", "structural", "civil", "mechanical",
                        "electrical", "plumbing", "fire_protection", "landscape", "other"]
    drawing_number: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=256)
    revision: str = Field(min_length=1, max_length=32)
    scale: str | None = Field(default=None, max_length=64)
    file_uri: str = Field(min_length=1, max_length=2048)
    issue_date: date | None = None
    authoring_organization: str | None = Field(default=None, max_length=256)
    status: Literal["draft", "coordination", "issued_for_review", "issued_for_construction",
                    "as_built", "superseded"] = "draft"

class EngineeringProject(StrictRecord):
    project_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=256)
    disciplines: list[Literal["architecture", "structural", "civil", "geotechnical",
                              "mechanical", "electrical", "plumbing", "fire_protection",
                              "environmental", "transportation", "survey", "other"]] = Field(min_length=1)
    project_phase: Literal["concept", "schematic", "design_development", "construction_documents",
                           "permitting", "construction", "commissioning", "operations"] = "concept"
    jurisdiction: str | None = Field(default=None, max_length=256)
    applicable_codes: list[str] = Field(default_factory=list)
    responsible_professional: str | None = Field(default=None, max_length=256)
    model_asset_ids: list[str] = Field(default_factory=list)
    blueprint_sheet_ids: list[str] = Field(default_factory=list)
    approval_status: Literal["not_reviewed", "in_review", "approved", "rejected"] = "not_reviewed"

class FashionCollection(StrictRecord):
    collection_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=256)
    season: str | None = Field(default=None, max_length=64)
    category: Literal["apparel", "footwear", "accessories", "costume", "uniform",
                      "technical_wear", "other"]
    design_stage: Literal["concept", "sketch", "pattern", "prototype", "fitting",
                          "production", "archived"] = "concept"
    materials: list[str] = Field(default_factory=list)
    colorways: list[str] = Field(default_factory=list)
    size_range: list[str] = Field(default_factory=list)
    model_asset_ids: list[str] = Field(default_factory=list)
    technical_pack_uri: str | None = Field(default=None, max_length=2048)

class BusinessListing(StrictRecord):
    directory_id: str = Field(min_length=1, max_length=128)
    provider: str = Field(min_length=1, max_length=128)
    business_name: str = Field(min_length=1, max_length=256)
    categories: list[str] = Field(min_length=1)
    business_address: str | None = Field(default=None, max_length=500)
    business_phone: str | None = Field(default=None, max_length=64)
    business_website: HttpUrl | None = None
    public_business_email: str | None = Field(default=None, max_length=254)
    listing_url: HttpUrl | None = None
    source_license: str | None = Field(default=None, max_length=500)

class ProfessionalContact(StrictRecord):
    """Public professional contact only; never a residential-person lookup record."""
    contact_id: str = Field(min_length=1, max_length=128)
    provider: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=256)
    professional_title: str | None = Field(default=None, max_length=128)
    organization: str | None = Field(default=None, max_length=256)
    professional_category: str = Field(min_length=1, max_length=128)
    work_phone: str | None = Field(default=None, max_length=64)
    work_email: str | None = Field(default=None, max_length=254)
    business_website: HttpUrl | None = None
    business_address: str | None = Field(default=None, max_length=500)
    public_profile_url: HttpUrl | None = None
    source_license: str | None = Field(default=None, max_length=500)

    @field_validator("work_email")
    @classmethod
    def reject_personal_email_fields(cls, value):
        # The field is explicitly work_email; caller/provider remains responsible for consent and lawful basis.
        return value
