import pytest

from pxl2000.cinematography import (
    CAMERA_MOVES, LENS_LOOKS, SPORT_DIRECTORS, detect_sport, direct_sports_action,
)


@pytest.mark.parametrize(("prompt", "sport"), [
    ("Cinematic basketball dunk in a packed arena", "basketball"),
    ("NFL quarterback throws a touchdown pass", "american_football"),
    ("Soccer striker scores a goal", "soccer"),
    ("Baseball batter hits a home run", "baseball"),
    ("Ice hockey goalie makes a save", "hockey"),
    ("Tennis player serves at match point", "tennis"),
    ("Formula 1 race car enters a corner", "motorsport"),
    ("Boxing match with two athletes", "combat_sport"),
    ("Gymnast performs a balance beam routine", "gymnastics"),
    ("Skateboarder lands a halfpipe trick", "skateboarding"),
    ("100 meter sprinter crosses the finish", "track_field"),
])
def test_detect_sports(prompt, sport):
    assert detect_sport(prompt) == sport


def test_non_sports_prompt_is_unchanged():
    prompt = "A lighthouse at dusk"
    assert direct_sports_action(prompt) == prompt


def test_sports_direction_changes_coverage_by_shot():
    prompt = "A basketball game"
    first = direct_sports_action(prompt, 0)
    second = direct_sports_action(prompt, 1)
    assert first != second
    assert "footwork" in first
    assert "sideline tracking" in second


def test_camera_and_lens_catalogs_are_available():
    assert "orbit" in CAMERA_MOVES
    assert "telephoto" in LENS_LOOKS
    assert len(SPORT_DIRECTORS) >= 10


def test_rule_planner_integrates_sports_direction_across_shots():
    from pxl2000.planning.planner import RuleBasedPlanner
    from pxl2000.planning.schema import PlanRequest

    plan = RuleBasedPlanner().plan(PlanRequest(
        prompt="Cinematic soccer striker attacking the goal",
        duration_s=12,
        max_shot_s=4,
        max_total_s=12,
        max_shots=4,
    ))
    assert len(plan.shots) == 3
    assert "pitch orientation" in plan.shots[0].prompt
    assert "sideline" in plan.shots[1].prompt


from pxl2000.cinematography import (
    DOCUMENTARY_DIRECTORS, detect_documentary, direct_documentary_action,
)


@pytest.mark.parametrize(("prompt", "profile"), [
    ("PBS style documentary about public libraries", "public_broadcast"),
    ("National Geographic wildlife documentary about snow leopards", "natural_history"),
    ("Reader's Digest human-interest documentary about a volunteer", "human_interest"),
    ("Investigative documentary about public records", "investigative"),
    ("Historical documentary with oral history interviews", "historical"),
])
def test_detect_documentary_grammar(prompt, profile):
    assert detect_documentary(prompt) == profile


def test_documentary_shots_use_distinct_coverage_and_guardrails():
    prompt = "PBS documentary about a rural community"
    first = direct_documentary_action(prompt, 0)
    second = direct_documentary_action(prompt, 1)
    assert first != second
    assert "evidence-led" in first
    assert "interview" in second
    assert "no invented quotations" in first


def test_documentary_nonmatching_prompt_is_unchanged():
    prompt = "A fantasy castle above the clouds"
    assert direct_documentary_action(prompt) == prompt


def test_documentary_profiles_have_balanced_coverage():
    assert {"public_broadcast", "natural_history", "human_interest",
            "investigative", "historical"} <= set(DOCUMENTARY_DIRECTORS)


def test_rule_planner_integrates_documentary_direction():
    from pxl2000.planning.planner import RuleBasedPlanner
    from pxl2000.planning.schema import PlanRequest

    plan = RuleBasedPlanner().plan(PlanRequest(
        prompt="PBS documentary about a historic railway",
        duration_s=12,
        max_shot_s=4,
        max_total_s=12,
        max_shots=4,
    ))
    assert len(plan.shots) == 3
    assert "Documentary direction" in plan.shots[0].prompt
    assert "interview" in plan.shots[1].prompt
