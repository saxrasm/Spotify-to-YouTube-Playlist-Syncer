"""
core/spotify_client.py
Functions to interact with the Spotify Web API via spotipy.
"""

from typing import List, Dict, Any
import spotipy


def get_all_playlists(sp: spotipy.Spotify) -> List[Dict[str, Any]]:
    """
    Retrieves all playlists from the current user's Spotify account.

    Returns:
        List of dicts: [{id, name, track_count}]
    """
    playlists = []
    offset = 0
    limit = 50

    while True:
        response = sp.current_user_playlists(limit=limit, offset=offset)
        items = response.get("items", [])

        for item in items:
            if item is None:
                continue
            playlists.append(
                {
                    "id": item["id"],
                    "name": item["name"],
                    "track_count": item["tracks"]["total"],
                }
            )

        if response["next"] is None:
            break
        offset += limit

    return playlists


def get_playlist_tracks(sp: spotipy.Spotify, playlist_id: str) -> List[Dict[str, Any]]:
    """
    Fetches all tracks from a Spotify playlist, handling pagination.
    Skips local files and podcast episodes.

    Returns:
        List of dicts: [{track_name, artist_name, album_name, duration_ms}]
    """
    tracks = []
    offset = 0
    limit = 100

    while True:
        response = sp.playlist_items(
            playlist_id,
            limit=limit,
            offset=offset,
            additional_types=["track"],
        )
        items = response.get("items", [])

        for item in items:
            if item is None:
                continue

            track = item.get("track")

            # Skip None, local files, and episodes
            if not track:
                continue
            if track.get("is_local", False):
                continue
            if track.get("type") != "track":
                continue

            # Use primary artist only
            artists = track.get("artists", [])
            artist_name = artists[0]["name"] if artists else "Unknown Artist"

            tracks.append(
                {
                    "track_name": track.get("name", "Unknown"),
                    "artist_name": artist_name,
                    "album_name": track.get("album", {}).get("name", "Unknown"),
                    "duration_ms": track.get("duration_ms", 0),
                }
            )

        if response.get("next") is None:
            break
        offset += limit

    return tracks
