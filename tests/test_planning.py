import json

import httpx
import pytest

from pxl2000.planning.planner import (FallbackPlanner, LlamaCppPlanner, OllamaPlanner,
                                      RuleBasedPlanner, infer_duration_s)
from pxl2000.planning.schema import PlanRequest, extract_json, sanitize


def req(**kw):
    return PlanRequest(prompt=kw.pop("prompt", "a dog on a beach"), **kw)


GOOD = {"title": "Dog", "preset": "broadcast", "aspect": "16:9", "shots": [
    {"prompt": "wide shot of a dog running on a beach", "duration_s": 3, "light_level": 1.0},
    {"prompt": "close-up of the dog's face", "duration_s": 2, "light_level": 0.8, "aperture_f": 4}]}


def test_extract_json_handles_fences_and_chatter():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! Here is the plan: {"a": {"b": 2}} Hope it helps') == {"a": {"b": 2}}
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_sanitize_clamps_everything_an_llm_might_get_wrong():
    wild = {"preset": "ultra-hd-9000", "aspect": "21:9", "shots": [
        {"prompt": "x", "duration_s": 500, "light_level": 7, "aperture_f": 0.5},
        {"prompt": "y", "duration_s": -3, "light_level": "dark", "aperture_f": "nan"},
        {"prompt": "  "}, "not a dict", {"no_prompt": 1}]}
    p = sanitize(wild, req(max_shot_s=5))
    assert p.preset == "broadcast" and p.aspect == "16:9"
    assert [round(s.light_level, 3) for s in p.shots] == [1.0, 1.0]
    assert all(0.5 <= s.duration_s <= 5 for s in p.shots)
    assert all(2.8 <= s.aperture_f <= 16 for s in p.shots)
    assert len(p.shots) == 2


def test_sanitize_rejects_empty_and_non_objects():
    for bad in ('{"shots": []}', '{"nothing": 1}', "[1,2]", '{"shots":[{"prompt":""}]}'):
        with pytest.raises(ValueError):
            sanitize(bad, req())


def test_user_fields_override_llm_suggestions():
    p = sanitize(GOOD, req(preset="pxl2000", aspect="9:16", seed=42, duration_s=5))
    assert p.preset == "pxl2000" and p.aspect == "4:3"      # PXL tape is always 4:3
    assert p.seed == 42 and abs(p.total_duration_s - 5) < 0.3
    p2 = sanitize(GOOD, req(aspect="9:16"))
    assert p2.aspect == "9:16"


def test_limits_cap_total_length_and_shot_count():
    many = {"shots": [{"prompt": f"s{i}", "duration_s": 5} for i in range(20)]}
    p = sanitize(many, req(max_shots=4, max_total_s=12, max_shot_s=5))
    assert len(p.shots) == 4 and p.total_duration_s <= 12.01


def test_rule_planner_splits_long_requests_and_reads_keywords():
    p = RuleBasedPlanner().plan(req(prompt="candle lit cabin at night", duration_s=14, max_shot_s=5))
    assert len(p.shots) == 3 and abs(p.total_duration_s - 14) < 0.5
    assert all(s.light_level < 0.5 for s in p.shots)
    r = RuleBasedPlanner().plan(req(prompt="1987 Pixelvision toy camera footage of a cat"))
    assert r.preset == "pxl2000" and r.aspect == "4:3"
    v = RuleBasedPlanner().plan(req(prompt="vertical tiktok of a skateboarder"))
    assert v.aspect == "9:16"
    assert RuleBasedPlanner().plan(req(prompt="x", preset="broadcast_dual")).preset == "broadcast_dual"


class FakeLlama:
    def __init__(self, content=None, exc=None):
        self.content, self.exc, self.kwargs = content, exc, None

    def create_chat_completion(self, **kw):
        self.kwargs = kw
        if self.exc:
            raise self.exc
        return {"choices": [{"message": {"content": self.content}}]}


def test_llama_planner_passes_schema_and_validates():
    llm = FakeLlama(json.dumps(GOOD))
    pl = LlamaCppPlanner("/x.gguf", llm=llm, keep_loaded=True)
    plan = pl.plan(req(duration_s=5))
    assert llm.kwargs["response_format"]["type"] == "json_object"
    assert "shots" in llm.kwargs["response_format"]["schema"]["properties"]
    assert len(plan.shots) == 2


def test_llama_planner_unloads_after_each_plan_by_default():
    pl = LlamaCppPlanner("/x.gguf", llm=FakeLlama(json.dumps(GOOD)))
    pl.plan(req())
    assert pl._llm is None            # VRAM/RAM handed back before the video model loads


@pytest.mark.parametrize("llm", [FakeLlama("lol not json"), FakeLlama('{"shots": []}'),
                                 FakeLlama(exc=RuntimeError("CUDA out of memory"))])
def test_fallback_planner_survives_bad_llm(llm):
    fp = FallbackPlanner(LlamaCppPlanner("/x.gguf", llm=llm, keep_loaded=True))
    plan = fp.plan(req(prompt="a quiet harbour", duration_s=4))
    assert plan.shots[0].prompt == "a quiet harbour" and fp.last_error


def test_missing_gguf_falls_back_cleanly(tmp_path):
    fp = FallbackPlanner(LlamaCppPlanner(tmp_path / "missing.gguf"))
    assert fp.plan(req()).shots and "not found" in fp.last_error


def _ollama(handler):
    return OllamaPlanner("qwen-test", transport=httpx.MockTransport(handler))


def test_ollama_planner_request_shape_and_reuse_after_close():
    seen = []

    def handler(r: httpx.Request):
        seen.append(json.loads(r.content))
        return httpx.Response(200, json={"message": {"content": json.dumps(GOOD)}})

    pl = _ollama(handler)
    pl.plan(req())
    pl.close()
    pl.plan(req())                      # Studio closes after every plan; must still work
    body = seen[0]
    assert body["model"] == "qwen-test" and body["stream"] is False and body["keep_alive"] == 0
    assert body["format"]["type"] == "object"


def test_ollama_http_error_falls_back():
    fp = FallbackPlanner(_ollama(lambda r: httpx.Response(500, text="boom")))
    assert fp.plan(req()).shots and "500" in fp.last_error


def test_ollama_refuses_non_loopback_in_offline_mode():
    with pytest.raises(ValueError, match="non-loopback"):
        OllamaPlanner("m", host="http://10.1.2.3:11434")
    OllamaPlanner("m", host="http://localhost:11434")
    OllamaPlanner("m", host="http://[::1]:11434")
    OllamaPlanner("m", host="http://10.1.2.3:11434", allow_remote=True)


def test_explicit_long_duration_expands_plan_to_model_sized_shots():
    plan = sanitize(GOOD, req(duration_s=30, max_shot_s=5, max_total_s=120, max_shots=24))
    assert len(plan.shots) == 6
    assert plan.total_duration_s == pytest.approx(30)
    assert all(s.duration_s == pytest.approx(5) for s in plan.shots)
    assert "Continue the same action" in plan.shots[-1].prompt


def test_rule_planner_supports_two_minute_clip_as_continuous_shots():
    plan = RuleBasedPlanner().plan(req(
        prompt="a red fox exploring a snowy forest",
        duration_s=120, max_shot_s=5, max_total_s=120, max_shots=24,
    ))
    assert len(plan.shots) == 24
    assert plan.total_duration_s == pytest.approx(120)
    assert plan.shots[0].prompt == "a red fox exploring a snowy forest"
    assert any("medium camera distance" in s.prompt for s in plan.shots[1:])


def test_llm_planner_message_receives_separate_lexical_sources():
    from pxl2000.planning.planner import _user_message

    request = req(
        prompt="A crane lifts a shipping container",
        duration_s=12,
        lexicon_context=(
            "WORD: crane [OPEN_ENGLISH_WORDNET_2025]\\n"
            "  crane.n.01: a wading bird\\n"
            "  crane.n.02: a lifting machine\\n"
            "  WEBSTER_1913 historical cross-reference (separate source): bird"
        ),
    )
    message = _user_message(request)
    assert "crane.n.01" in message and "crane.n.02" in message
    assert "WEBSTER_1913" in message and "OPEN_ENGLISH_WORDNET_2025" in message


@pytest.mark.parametrize(("prompt", "expected"), [
    ("make a short video of a fox", 8.0),
    ("make a medium clip of a fox", 30.0),
    ("make a long film of a fox", 90.0),
    ("a fox in a 12 second clip", 12.0),
    ("a fox in a 2-minute film", 120.0),
])
def test_infer_clip_duration_from_prompt(prompt, expected):
    assert infer_duration_s(prompt) == pytest.approx(expected)


def test_explicit_duration_argument_overrides_prompt_duration():
    from pxl2000.config import StudioConfig
    from pxl2000.generation.procedural import ProceduralBackend
    from pxl2000.studio import Studio

    studio = Studio(ProceduralBackend(), cfg=StudioConfig())
    plan = studio.plan("make a long video of a fox", duration_s=4)
    assert plan.total_duration_s == pytest.approx(4)
