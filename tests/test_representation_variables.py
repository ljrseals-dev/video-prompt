import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_representation_schema_is_valid_json_and_requires_parity_invariants():
    schema = json.loads((ROOT / "profiles/representation_variables.schema.json").read_text())
    required = schema["properties"]["representation"]["required"]
    assert set(required) == {
        "equal_narrative_depth",
        "avoid_stereotypes",
        "identity_is_user_controlled",
        "do_not_gate_by_race_or_ethnicity",
        "cultural_specificity_requires_context",
        "no_inferred_biography",
    }


def test_education_stages_are_independently_configurable():
    schema = json.loads((ROOT / "profiles/representation_variables.schema.json").read_text())
    education = schema["properties"]["education"]["properties"]
    assert {"school_level", "college_subject", "masters_subject", "doctoral_field"} <= set(education)


def test_demographic_identity_is_not_a_scene_eligibility_variable():
    schema = json.loads((ROOT / "profiles/representation_variables.schema.json").read_text())
    assert "race" not in schema["properties"]
    assert "ethnicity" not in schema["properties"]
    representation = schema["properties"]["representation"]["properties"]
    assert representation["do_not_gate_by_race_or_ethnicity"] == {"const": True}
