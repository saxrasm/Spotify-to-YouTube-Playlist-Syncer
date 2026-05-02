"""
main.py
CLI entry point for Spotify-to-YouTube Playlist Syncer.

Usage:
    python main.py --list
    python main.py --sync <playlist_id>
    python main.py --sync all
    python main.py --sync <playlist_id> --update
    python main.py --sync <playlist_id> --dry-run
"""

import argparse
import sys

from dotenv import load_dotenv

from auth.spotify_auth import get_spotify_client
from auth.youtube_auth import get_youtube_service
from core.spotify_client import get_all_playlists
from core.syncer import sync_playlist

load_dotenv()


def cmd_list(sp) -> None:
    """List all Spotify playlists with index numbers."""
    playlists = get_all_playlists(sp)
    if not playlists:
        print("No playlists found on your Spotify account.")
        return

    print(f"\n{'#':>4}  {'Tracks':>6}  Playlist Name")
    print("-" * 60)
    for i, pl in enumerate(playlists):
        print(f"{i:>4}  {pl['track_count']:>6}  {pl['name']}")
        print(f"       ID: {pl['id']}")
    print(f"\nTotal: {len(playlists)} playlists")


def cmd_sync(sp, youtube, playlist_arg: str, options: dict) -> None:
    """Sync one or all Spotify playlists to YouTube."""
    playlists = get_all_playlists(sp)

    if playlist_arg.lower() == "all":
        targets = playlists
    else:
        target = next((p for p in playlists if p["id"] == playlist_arg), None)
        if not target:
            print(f"Error: Playlist ID '{playlist_arg}' not found in your Spotify account.")
            print("Run `python main.py --list` to see all playlist IDs.")
            sys.exit(1)
        targets = [target]

    print(f"\nSyncing {len(targets)} playlist(s)...")

    grand_total = grand_synced = grand_skipped = grand_failed = 0

    for pl in targets:
        result = sync_playlist(
            sp=sp,
            youtube=youtube,
            spotify_playlist_id=pl["id"],
            playlist_name=pl["name"],
            options=options,
        )
        grand_total += result["total"]
        grand_synced += result["synced"]
        grand_skipped += result["skipped"]
        grand_failed += result["failed"]

    if len(targets) > 1:
        print("\n" + "=" * 60)
        print("  Grand Total Summary")
        print(f"  Playlists : {len(targets)}")
        print(f"  Tracks    : {grand_total}")
        print(f"  Synced    : {grand_synced}")
        print(f"  Skipped   : {grand_skipped}")
        print(f"  Failed    : {grand_failed}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="spotify-to-youtube",
        description="Sync Spotify playlists to YouTube automatically.",
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", action="store_true", help="List all Spotify playlists")
    group.add_argument(
        "--sync",
        metavar="PLAYLIST_ID",
        help="Sync a playlist by ID, or 'all' to sync everything",
    )

    parser.add_argument(
        "--update",
        action="store_true",
        help="Update an existing YouTube playlist instead of creating a new one",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be synced without making any API calls",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=75,
        metavar="0-100",
        help="Fuzzy match confidence threshold (default: 75)",
    )

    args = parser.parse_args()

    print("Authenticating with Spotify...")
    sp = get_spotify_client()
    print("[OK] Spotify ready.")

    if args.list:
        cmd_list(sp)
        return

    print("Authenticating with YouTube...")
    youtube = get_youtube_service()
    print("[OK] YouTube ready.")

    options = {
        "update": args.update,
        "dry_run": args.dry_run,
        "threshold": args.threshold,
    }

    cmd_sync(sp, youtube, args.sync, options)


if __name__ == "__main__":
    main()
