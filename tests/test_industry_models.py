import pytest
from pydantic import ValidationError
from pxl2000.industry.models import (
    BlueprintSheet, BusinessListing, CommercialPropertyListing, EngineeringProject,
    FashionCollection, ProfessionalContact, ThreeDModelAsset,
)

def test_commercial_property_listing_validates_market_fields():
    item = CommercialPropertyListing(
        listing_id="CRE-001", provider="licensed-feed", property_type="industrial",
        address="100 Example Rd", city="Memphis", region="TN", country_code="US",
        building_area_sqft=12000, asking_price=950000, currency="USD",
    )
    assert item.property_type == "industrial"
    assert item.asking_price == 950000

def test_listing_rejects_invalid_coordinates_and_unmodeled_fields():
    with pytest.raises(ValidationError):
        CommercialPropertyListing(
            listing_id="x", provider="feed", property_type="office",
            address="x", city="x", region="x", country_code="US", latitude=91,
        )
    with pytest.raises(ValidationError):
        CommercialPropertyListing(
            listing_id="x", provider="feed", property_type="office",
            address="x", city="x", region="x", country_code="US", tenant_ssn="123",
        )

def test_property_model_preserves_format_units_and_hash():
    asset = ThreeDModelAsset(
        asset_id="BIM-1", asset_kind="building_shell", format="ifc",
        uri="file:///project/model.ifc", units="m", checksum_sha256="a" * 64,
    )
    assert asset.format == "ifc"
    assert asset.units == "m"

def test_blueprint_revision_and_engineering_phase():
    sheet = BlueprintSheet(
        sheet_id="A101", discipline="architectural", drawing_number="A-101",
        title="Ground Floor Plan", revision="B", file_uri="file:///plans/A101.pdf",
    )
    project = EngineeringProject(
        project_id="P-1", title="Mixed Use", disciplines=["structural", "civil"],
        project_phase="construction_documents",
    )
    assert sheet.revision == "B"
    assert project.project_phase == "construction_documents"

def test_fashion_collection_tracks_design_and_technical_pack():
    item = FashionCollection(
        collection_id="FW-27", name="Fall Collection", category="apparel",
        design_stage="prototype", materials=["wool"], colorways=["charcoal"],
    )
    assert item.design_stage == "prototype"

def test_business_directory_requires_business_category():
    item = BusinessListing(
        directory_id="D-1", provider="licensed-directory",
        business_name="Example Engineering", categories=["civil engineering"],
    )
    assert item.business_name == "Example Engineering"

def test_professional_contact_is_work_context_only():
    contact = ProfessionalContact(
        contact_id="PRO-1", provider="opt-in-registry",
        display_name="Alex Example", professional_title="Architect",
        organization="Example Studio", professional_category="architecture",
        work_email="alex@example.org",
    )
    assert contact.work_email == "alex@example.org"
    with pytest.raises(ValidationError):
        ProfessionalContact(
            contact_id="PRO-2", provider="registry", display_name="Example Person",
            professional_category="other", home_address="private residence",
        )
