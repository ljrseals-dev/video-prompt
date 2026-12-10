import pytest
from pxl2000.life_journey import LIFE_JOURNEY_DIRECTORS, detect_life_journey, detect_life_journey_profiles, direct_life_journey_action

@pytest.mark.parametrize(("prompt", "expected"), [
    ("POV seated in the fifth or sixth row in church", "church"),
    ("young man progresses through college, masters and PhD research lab", "school"),
    ("professional work with colleagues", "work"),
    ("create music in his home studio", "home_studio"),
    ("first person dunk in basketball", "basketball_pov"),
    ("military specialized training and service", "military_training"),
    ("warrior for Christ in symbolic Christian Templar costume", "christian_templar"),
])
def test_life_journey_profile_detection(prompt, expected):
    assert detect_life_journey(prompt) == expected

def test_church_view_is_seated_fifth_or_sixth_row():
    result = direct_life_journey_action("POV seated in the fifth row in church")
    assert "fifth or sixth pew row" in result
    assert "pulpit and choir" in result

def test_basketball_pov_has_continuous_dunk_action():
    result = direct_life_journey_action("first person dunk in basketball", 2)
    assert "takeoff and dunk" in result
    assert "ball continuity" in result

def test_military_profile_stays_non_operational():
    result = direct_life_journey_action("military specialty training")
    assert "non-operational" in result
    assert "classified details" in result

def test_templar_is_peaceful_symbolic_allegory():
    result = direct_life_journey_action("warrior for Christ Christian Templar")
    assert "symbolic" in result
    assert "no religious supremacy" in result
    assert "no glorification of violence" in result

def test_unmatched_prompt_unchanged():
    prompt = "A quiet mountain lake at dawn"
    assert direct_life_journey_action(prompt) == prompt

def test_every_profile_has_four_coverage_beats_and_guardrails():
    for profile in LIFE_JOURNEY_DIRECTORS.values():
        assert len(profile["coverage"]) == 4
        assert profile["guardrails"]

def test_rule_planner_integration():
    from pxl2000.planning.planner import RuleBasedPlanner
    from pxl2000.planning.schema import PlanRequest
    plan = RuleBasedPlanner().plan(PlanRequest(
        prompt="A young Black man seated in the fifth row in church",
        duration_s=8, max_shot_s=4, max_total_s=8, max_shots=4))
    assert "Life-journey field-guide direction" in plan.shots[0].prompt

def test_full_life_story_advances_through_stages_in_chronological_order():
    prompt = ("church fifth row, school, college, masters, PhD, work, home studio, "
              "basketball POV dunk, military specialty training, warrior for Christ Templar")
    stages = detect_life_journey_profiles(prompt)
    assert stages == ["church", "school", "work", "home_studio", "basketball_pov",
                      "military_training", "christian_templar"]
    shot_prompts = [direct_life_journey_action(prompt, i) for i in range(len(stages))]
    assert "Life-journey field-guide direction (church)" in shot_prompts[0]
    assert "Life-journey field-guide direction (school)" in shot_prompts[1]
    assert "Life-journey field-guide direction (christian_templar)" in shot_prompts[-1]
