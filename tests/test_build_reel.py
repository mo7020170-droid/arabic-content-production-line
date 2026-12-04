"""اختبارات حساب معدل البت في build_reel — الجزء اللي بيضمن إن الملف يطلع تحت سقف الرفع."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from build_reel import AUDIO_KBPS, MIN_VIDEO_KBPS, video_bitrate_for


def _size_mb(kbps, duration_s, audio_kbps=AUDIO_KBPS):
    return ((kbps + audio_kbps) * 1000 / 8) * duration_s / (1024 * 1024)


def test_thirty_second_reel_under_two_and_a_half_mb():
    kbps, ok = video_bitrate_for(2.5, 30)
    assert ok
    assert _size_mb(kbps, 30) <= 2.5
    assert kbps >= MIN_VIDEO_KBPS


def test_longer_video_gets_a_lower_bitrate():
    short, _ = video_bitrate_for(3, 20)
    long, _ = video_bitrate_for(3, 90)
    assert long < short


def test_tighter_budget_gets_a_lower_bitrate():
    loose, _ = video_bitrate_for(8, 60)
    tight, _ = video_bitrate_for(3, 60)
    assert tight < loose


def test_impossible_budget_flags_not_ok_and_uses_the_floor():
    kbps, ok = video_bitrate_for(0.2, 600)
    assert not ok
    assert kbps == MIN_VIDEO_KBPS


def test_zero_duration_is_rejected():
    with pytest.raises(ValueError):
        video_bitrate_for(3, 0)
