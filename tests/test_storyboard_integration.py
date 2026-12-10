from pxl2000.planning.schema import PlanRequest
from pxl2000.planning.planner import RuleBasedPlanner
from pxl2000.storyboard import Storyboard


def test_existing_rule_planner_output_converts_to_storyboard():
    plan = RuleBasedPlanner().plan(PlanRequest(
        prompt="A lighthouse at dusk", duration_s=8, max_shot_s=4, max_total_s=8
    ))
    board = Storyboard.from_shot_plan(plan)
    assert len(board.shots) == len(plan.shots)
    assert board.shots[0].shot_id == "shot-001"
    assert board.shots[0].duration_s == plan.shots[0].duration_s
    assert board.metadata["preset"] == plan.preset
