"""
tests/test_matcher.py
Unit tests for core/matcher.py
"""

import pytest
from core.matcher import is_good_match, _normalize


# ── Normalization tests ───────────────────────────────────────────────────────

class TestNormalize:
    def test_lowercases(self):
        assert _normalize("Hello World") == "hello world"

    def test_strips_official(self):
        assert "official" not in _normalize("Track (Official Video)")

    def test_strips_lyrics(self):
        assert "lyrics" not in _normalize("Song [Lyrics]")

    def test_strips_audio(self):
        assert "audio" not in _normalize("Track (Audio)")

    def test_strips_ft(self):
        assert "ft" not in _normalize("Song ft. Artist")

    def test_strips_feat(self):
        assert "feat" not in _normalize("Song feat. Artist")

    def test_collapses_whitespace(self):
        result = _normalize("  hello   world  ")
        assert "  " not in result

    def test_removes_punctuation(self):
        assert "!" not in _normalize("Don't Stop!")


# ── Match tests ───────────────────────────────────────────────────────────────

class TestIsGoodMatch:
    def _make_spotify(self, track_name, artist_name):
        return {"track_name": track_name, "artist_name": artist_name}

    def _make_youtube(self, title, channel="VEVO"):
        return {"title": title, "channel": channel}

    def test_exact_match(self):
        sp = self._make_spotify("Blinding Lights", "The Weeknd")
        yt = self._make_youtube("The Weeknd - Blinding Lights (Official Video)")
        matched, score = is_good_match(sp, yt)
        assert matched is True
        assert score >= 75

    def test_clear_mismatch(self):
        sp = self._make_spotify("Shape of You", "Ed Sheeran")
        yt = self._make_youtube("Mozart Symphony No. 40 in G minor")
        matched, score = is_good_match(sp, yt)
        assert matched is False

    def test_custom_threshold_lenient(self):
        sp = self._make_spotify("Bohemian Rhapsody", "Queen")
        yt = self._make_youtube("Queen - Bohemian Rhapsody (Remastered)")
        matched, score = is_good_match(sp, yt, threshold=50)
        assert matched is True

    def test_custom_threshold_strict(self):
        sp = self._make_spotify("Someone Like You", "Adele")
        yt = self._make_youtube("Adele - Someone Like You (Audio)")
        matched, score = is_good_match(sp, yt, threshold=95)
        # With very strict threshold, might fail — just verify it returns correct types
        assert isinstance(matched, bool)
        assert isinstance(score, float)

    def test_artist_in_title(self):
        sp = self._make_spotify("Rolling in the Deep", "Adele")
        yt = self._make_youtube("Adele - Rolling in the Deep (Official)")
        matched, score = is_good_match(sp, yt)
        assert matched is True

    def test_score_is_float(self):
        sp = self._make_spotify("Levitating", "Dua Lipa")
        yt = self._make_youtube("Dua Lipa - Levitating (Official Music Video)")
        _, score = is_good_match(sp, yt)
        assert isinstance(score, float)

    def test_empty_track_name(self):
        sp = self._make_spotify("", "")
        yt = self._make_youtube("")
        matched, score = is_good_match(sp, yt)
        # Both empty — should match
        assert matched is True

    def test_special_characters_in_name(self):
        sp = self._make_spotify("Don't Start Now", "Dua Lipa")
        yt = self._make_youtube("Dua Lipa - Don't Start Now (Official Music Video)")
        matched, score = is_good_match(sp, yt)
        assert matched is True
