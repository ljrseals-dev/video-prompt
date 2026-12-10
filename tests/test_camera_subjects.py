import pytest
from pxl2000.camera_subjects import CAMERA_SUBJECT_DIRECTORS, detect_camera_subject, direct_camera_subject_action

@pytest.mark.parametrize(("prompt", "profile"), [
    ("Domino computing with a falling domino chain reaction", "domino_computing"),
    ("Aerial photography using a drone camera", "aerial_drone"),
    ("A baby monitor camera in a nursery", "baby_monitor_camera"),
    ("A classic spaghetti western film", "western_cinematography"),
])
def test_detect_camera_subject_profiles(prompt, profile):
    assert detect_camera_subject(prompt) == profile

def test_camera_subject_shot_beats_vary():
    prompt = "Track falling dominoes in a domino computing demonstration"
    assert direct_camera_subject_action(prompt, 0) != direct_camera_subject_action(prompt, 1)

def test_drone_direction_includes_safety_requirements():
    result = direct_camera_subject_action("Aerial photography with a drone camera")
    assert "airspace authorization" in result
    assert "privacy" in result

def test_baby_monitor_direction_is_privacy_and_sleep_safety_aware():
    result = direct_camera_subject_action("Demonstrate a baby monitor camera")
    assert "doll or empty nursery" in result
    assert "within an infant's reach" in result
    assert "covert surveillance" in result

def test_western_direction_preserves_period_continuity():
    result = direct_camera_subject_action("A classic Western film")
    assert "period-consistent" in result
    assert "screen direction" in result

def test_unmatched_prompt_unchanged():
    prompt = "A calm seascape at dawn"
    assert direct_camera_subject_action(prompt) == prompt

def test_all_profiles_have_four_shots_and_guardrails():
    for profile in CAMERA_SUBJECT_DIRECTORS.values():
        assert len(profile["coverage"]) == 4
        assert profile["guardrails"]

@pytest.mark.parametrize("prompt", [
    "Track falling dominoes in a domino computing demonstration",
    "Aerial photography using a drone camera",
    "Demonstrate a baby monitor camera in an empty nursery",
    "A classic Western film with frontier landscape coverage",
])
def test_rule_planner_integrates_camera_subject_profiles(prompt):
    from pxl2000.planning.planner import RuleBasedPlanner
    from pxl2000.planning.schema import PlanRequest

    plan = RuleBasedPlanner().plan(PlanRequest(
        prompt=prompt,
        duration_s=8,
        max_shot_s=4,
        max_total_s=8,
        max_shots=4,
    ))
    assert len(plan.shots) == 2
    assert "Camera field-guide direction" in plan.shots[0].prompt
