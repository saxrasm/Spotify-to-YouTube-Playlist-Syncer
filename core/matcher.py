"""
core/matcher.py
Fuzzy matching logic to validate YouTube search results against Spotify tracks.
"""

import re
from typing import Tuple, Dict, Any

from rapidfuzz import fuzz

# Noise words to strip before comparing
_STRIP_PATTERNS = [
    r"\(official.*?\)",
    r"\[official.*?\]",
    r"\(lyrics.*?\)",
    r"\[lyrics.*?\]",
    r"\(audio.*?\)",
    r"\[audio.*?\]",
    r"\(video.*?\)",
    r"\[video.*?\]",
    r"\(visualizer.*?\)",
    r"\[visualizer.*?\]",
    r"\bofficial\b",
    r"\blyrics\b",
    r"\baudio\b",
    r"\bvideo\b",
    r"\bft\.?\b",
    r"\bfeat\.?\b",
    r"\bexplicit\b",
    r"\bremastered\b",
    r"\bremix\b",
]

_NOISE_RE = re.compile("|".join(_STRIP_PATTERNS), re.IGNORECASE)
_PUNCT_RE = re.compile(r"[^\w\s]")


def _normalize(text: str) -> str:
    """Lowercase, remove noise words and punctuation, collapse whitespace."""
    text = _NOISE_RE.sub(" ", text)
    text = _PUNCT_RE.sub(" ", text)
    return " ".join(text.lower().split())


def is_good_match(
    spotify_track: Dict[str, Any],
    youtube_result: Dict[str, Any],
    threshold: int = 75,
) -> Tuple[bool, float]:
    """
    Compares a Spotify track against a YouTube search result using fuzzy matching.

    Args:
        spotify_track: Dict with keys 'track_name' and 'artist_name'.
        youtube_result: Dict with keys 'title' and 'channel'.
        threshold: Minimum score (0-100) to consider a good match.

    Returns:
        Tuple of (is_match: bool, confidence_score: float)
    """
    spotify_str = _normalize(f"{spotify_track['artist_name']} {spotify_track['track_name']}")
    youtube_str = _normalize(youtube_result["title"])

    score = fuzz.token_sort_ratio(spotify_str, youtube_str)

    return score >= threshold, float(score)
