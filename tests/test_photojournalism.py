import pytest
from pxl2000.photojournalism import PHOTOJOURNALISM_DIRECTORS, detect_photojournalism, direct_photojournalism_action

@pytest.mark.parametrize(("prompt", "profile"), [
    ("Photojournalism for an insurance claim with property damage inspection", "insurance_documentation"),
    ("Investigative journalism examining public records", "investigative_reporting"),
    ("Police department press conference and public safety announcement", "police_public_information"),
    ("Homicide investigation news report", "homicide_news"),
    ("Burger restaurant kitchen and cheeseburger feature", "food_burger_photojournalism"),
])
def test_detect_photojournalism_profiles(prompt, profile):
    assert detect_photojournalism(prompt) == profile

def test_photojournalism_shots_vary_and_preserve_guardrails():
    prompt = "Homicide investigation news report"
    first = direct_photojournalism_action(prompt, 0)
    second = direct_photojournalism_action(prompt, 1)
    assert first != second
    assert "no bodies" in first
    assert "presume innocence" in first

def test_unmatched_prompt_is_unchanged():
    prompt = "A quiet mountain lake at sunrise"
    assert direct_photojournalism_action(prompt) == prompt

def test_all_profiles_have_four_coverage_beats_and_guardrails():
    for profile in PHOTOJOURNALISM_DIRECTORS.values():
        assert len(profile["coverage"]) == 4
        assert profile["guardrails"]
