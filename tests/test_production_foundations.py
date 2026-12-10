import hashlib
import pytest

from pxl2000.storyboard import ShotCard, Storyboard
from pxl2000.continuity import ContinuityEntity, ContinuityLedger, ShotContinuity
from pxl2000.trajectory import CameraTrajectory, Pose, TrajectoryPoint
from pxl2000.model_registry import ModelCapabilities, ModelManifest, ModelRegistry
from pxl2000.timeline import EditTimeline, TimelineClip
from pxl2000.provenance import RenderManifest
from pxl2000.quality import inspect_media


def test_storyboard_json_round_trip_and_stable_shot_ids():
    board = Storyboard("Test film", [ShotCard("shot-01", "A train arrives", 4.0, 0)])
    restored = Storyboard.from_json(board.to_json())
    assert restored.ordered_shots()[0].shot_id == "shot-01"


def test_storyboard_rejects_duplicate_ids_and_invalid_duration():
    with pytest.raises(ValueError):
        Storyboard("Bad", [
            ShotCard("same", "first", 2, 0),
            ShotCard("same", "second", 2, 1),
        ]).validate()
    with pytest.raises(ValueError):
        ShotCard("s", "empty duration", 0, 0).validate()


def test_continuity_ledger_reports_missing_state_and_rejects_unknown_entities():
    ledger = ContinuityLedger()
    ledger.add_entity(ContinuityEntity("person-1", "character", "Lead presenter"))
    ledger.record_shot(ShotContinuity("shot-1", "scene-1"))
    assert ledger.check_required_entities()[0].code == "missing_entity_state"
    with pytest.raises(ValueError):
        ledger.record_shot(ShotContinuity("shot-2", "scene-1", {"unknown": {}}))


def test_trajectory_requires_normalized_quaternion_and_renderer_points():
    pose = Pose((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))
    trajectory = CameraTrajectory("shot-1", 3.0, [
        TrajectoryPoint(0.0, pose), TrajectoryPoint(3.0, pose)
    ], mode="renderer_controlled")
    trajectory.validate()
    bad = Pose((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 2.0))
    with pytest.raises(ValueError):
        bad.validate()


def test_model_registry_is_local_and_verifies_explicit_hashes(tmp_path):
    checkpoint = tmp_path / "weights.safetensors"
    checkpoint.write_bytes(b"local-checkpoint-fixture")
    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    manifest = ModelManifest(
        "fixture", "test", "rev-1", str(tmp_path), "test-license",
        ModelCapabilities(tasks=["text-to-video"], max_frames=16),
        checkpoint_sha256={"weights.safetensors": digest},
    )
    registry = ModelRegistry()
    registry.register(manifest)
    assert registry.get("fixture").verify_checkpoint_hashes()["weights.safetensors"] is True


def test_timeline_calculates_end_time_and_rejects_duplicate_track_shot():
    timeline = EditTimeline()
    timeline.add_clip(TimelineClip("shot-1", "one.mp4", 0, 0, 4))
    timeline.add_clip(TimelineClip("shot-2", "two.mp4", 4, 0, 3))
    assert timeline.duration_s() == 7
    with pytest.raises(ValueError):
        timeline.add_clip(TimelineClip("shot-1", "duplicate.mp4", 7, 0, 2))


def test_provenance_manifest_validates_hashes_and_serializes():
    manifest = RenderManifest(1, "a lighthouse", "procedural", "none", "none")
    assert '"schema_version": 1' in manifest.to_json()
    with pytest.raises(ValueError):
        RenderManifest(1, "prompt", "backend", "model", "rev",
                       output_sha256={"out.mp4": "not-a-hash"}).to_json()


def test_media_inspection_never_claims_success_for_missing_file(tmp_path):
    report = inspect_media(str(tmp_path / "missing.mp4"))
    assert report.passed is False
    assert report.checks[0].status == "fail"
