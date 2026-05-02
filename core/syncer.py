"""
core/syncer.py
Main orchestration: syncs a Spotify playlist to YouTube.
"""

import time
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional

from googleapiclient.errors import HttpError

from core.spotify_client import get_playlist_tracks
from core.youtube_client import (
    search_video,
    create_playlist,
    add_video_to_playlist,
    get_existing_playlists,
    get_playlist_video_ids,
)
from core.matcher import is_good_match

SYNC_LOG_PATH = os.path.join("data", "sync_log.json")
REQUEST_DELAY = 0.5  # seconds between YouTube API calls


def _load_log() -> Dict[str, Any]:
    """Load or initialise the sync log file."""
    if os.path.exists(SYNC_LOG_PATH):
        with open(SYNC_LOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"runs": []}


def _save_log(log: Dict[str, Any]) -> None:
    os.makedirs("data", exist_ok=True)
    with open(SYNC_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)


def _sanitise_query(text: str) -> str:
    """Remove characters that can break YouTube search queries."""
    return text.replace('"', "").replace("'", "").strip()


def sync_playlist(
    sp,
    youtube,
    spotify_playlist_id: str,
    playlist_name: str,
    options: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Syncs a single Spotify playlist to YouTube.

    Args:
        sp: Authenticated Spotify client.
        youtube: Authenticated YouTube service object.
        spotify_playlist_id: The Spotify playlist ID to sync.
        playlist_name: Human-readable name for the playlist.
        options: Dict with optional keys:
            - update (bool): Reuse existing YouTube playlist if found.
            - dry_run (bool): Simulate without making API calls.
            - threshold (int): Fuzzy match threshold (default 75).

    Returns:
        Summary dict with counts and skipped tracks.
    """
    options = options or {}
    dry_run: bool = options.get("dry_run", False)
    update: bool = options.get("update", False)
    threshold: int = options.get("threshold", 75)

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Syncing: '{playlist_name}'")

    # -- 1. Fetch Spotify tracks ----------------------------------------------
    tracks = get_playlist_tracks(sp, spotify_playlist_id)
    if not tracks:
        print(f"  [WARN] Playlist '{playlist_name}' is empty — skipping.")
        return {"total": 0, "synced": 0, "skipped": 0, "failed": 0, "skipped_tracks": []}

    print(f"  Found {len(tracks)} tracks on Spotify.")

    # -- 2. Resolve YouTube playlist ------------------------------------------
    yt_playlist_id: Optional[str] = None
    existing_video_ids: set = set()

    if not dry_run:
        existing_playlists = get_existing_playlists(youtube)
        match = next((p for p in existing_playlists if p["title"] == playlist_name), None)

        if match and update:
            yt_playlist_id = match["id"]
            existing_video_ids = get_playlist_video_ids(youtube, yt_playlist_id)
            print(f"  ♻ Updating existing YouTube playlist '{playlist_name}' ({yt_playlist_id})")
        elif match and not update:
            new_title = f"{playlist_name} (Synced)"
            yt_playlist_id = create_playlist(
                youtube,
                new_title,
                f"Synced from Spotify playlist '{playlist_name}' on {datetime.now().strftime('%Y-%m-%d')}",
            )
        else:
            yt_playlist_id = create_playlist(
                youtube,
                playlist_name,
                f"Synced from Spotify on {datetime.now().strftime('%Y-%m-%d')}",
            )

        if not yt_playlist_id:
            print("  [FAIL] Could not create/find YouTube playlist. Aborting.")
            return {"total": len(tracks), "synced": 0, "skipped": 0, "failed": len(tracks), "skipped_tracks": []}
    else:
        yt_playlist_id = "DRY_RUN_PLAYLIST"

    # -- 3. Process each track ------------------------------------------------
    synced, skipped, failed = 0, 0, 0
    skipped_tracks = []

    for i, track in enumerate(tracks, 1):
        artist = _sanitise_query(track["artist_name"])
        title = _sanitise_query(track["track_name"])
        query = f"{artist} - {title} official audio"

        prefix = f"  [{i:>3}/{len(tracks)}]"

        if dry_run:
            print(f"{prefix} [DRY RUN] Would search: {query}")
            synced += 1
            time.sleep(0.05)
            continue

        try:
            result = search_video(youtube, query)
        except HttpError as e:
            if e.resp.status == 403:
                print("\n  [FAIL] YouTube quota exceeded (HTTP 403). Stopping sync.")
                print("    Wait until midnight Pacific Time for quota to reset.")
                failed += 1
                break
            result = None

        if not result:
            print(f"{prefix} [FAIL] No results — {artist} - {title}")
            failed += 1
            skipped_tracks.append({"track": title, "artist": artist, "reason": "no_results"})
            time.sleep(REQUEST_DELAY)
            continue

        is_match, score = is_good_match(track, result, threshold)

        if not is_match:
            print(f"{prefix} [WARN] Low confidence ({score:.0f}) — {artist} - {title}")
            skipped += 1
            skipped_tracks.append(
                {
                    "track": title,
                    "artist": artist,
                    "reason": "low_confidence",
                    "score": score,
                    "youtube_title": result["title"],
                }
            )
            time.sleep(REQUEST_DELAY)
            continue

        # Skip duplicates
        if result["video_id"] in existing_video_ids:
            print(f"{prefix} [SKIP] Already in playlist — {artist} - {title}")
            synced += 1  # Count as synced (already there)
            time.sleep(REQUEST_DELAY)
            continue

        try:
            success = add_video_to_playlist(youtube, yt_playlist_id, result["video_id"])
        except HttpError as e:
            if e.resp.status == 403:
                print("\n  [FAIL] YouTube quota exceeded (HTTP 403). Stopping sync.")
                failed += 1
                break
            success = False

        if success:
            existing_video_ids.add(result["video_id"])
            synced += 1
            print(f"{prefix} [OK] {score:.0f}  {artist} - {title}")
        else:
            failed += 1
            skipped_tracks.append({"track": title, "artist": artist, "reason": "insert_failed"})

        time.sleep(REQUEST_DELAY)

    # -- 4. Print & log summary ------------------------------------------------
    print(f"\n  -- Summary for '{playlist_name}' --")
    print(f"     Total   : {len(tracks)}")
    print(f"     Synced  : {synced}")
    print(f"     Skipped : {skipped}")
    print(f"     Failed  : {failed}")

    if not dry_run:
        log = _load_log()
        log["runs"].append(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "spotify_playlist": playlist_name,
                "spotify_playlist_id": spotify_playlist_id,
                "youtube_playlist_id": yt_playlist_id,
                "total": len(tracks),
                "synced": synced,
                "skipped": skipped,
                "failed": failed,
                "skipped_tracks": skipped_tracks,
            }
        )
        _save_log(log)

    return {
        "total": len(tracks),
        "synced": synced,
        "skipped": skipped,
        "failed": failed,
        "skipped_tracks": skipped_tracks,
    }
