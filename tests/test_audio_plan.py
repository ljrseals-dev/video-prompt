import pytest

from pxl2000.audio import AudioPlan, AudioTrack


def test_audio_plan_tracks_and_serializes_without_claiming_to_mix():
    plan = AudioPlan()
    plan.add_track(AudioTrack("narration-1", "narration", "voice.wav"))
    plan.add_track(AudioTrack("ambience-1", "ambience", "forest.wav", gain_db=-8))
    assert '"sample_rate": 48000' in plan.to_json()
    assert len(plan.tracks) == 2


def test_audio_plan_rejects_duplicate_track_ids_and_bad_sample_rate():
    plan = AudioPlan()
    plan.add_track(AudioTrack("music-1", "music"))
    with pytest.raises(ValueError):
        plan.add_track(AudioTrack("music-1", "music"))
    with pytest.raises(ValueError):
        AudioPlan(sample_rate=12345).validate()
