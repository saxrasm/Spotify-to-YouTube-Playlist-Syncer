"""
core/youtube_client.py
Functions to interact with the YouTube Data API v3.
"""

from typing import Optional, Dict, Any, List
from googleapiclient.errors import HttpError


def search_video(youtube, query: str) -> Optional[Dict[str, Any]]:
    """
    Searches YouTube for a video matching the given query.

    Args:
        youtube: Authenticated YouTube service object.
        query: Search string (e.g. "Artist - Track official audio").

    Returns:
        Dict with {video_id, title, channel} or None if no results found.
    """
    try:
        response = youtube.search().list(
            q=query,
            part="snippet",
            maxResults=1,
            type="video",
        ).execute()

        items = response.get("items", [])
        if not items:
            return None

        item = items[0]
        return {
            "video_id": item["id"]["videoId"],
            "title": item["snippet"]["title"],
            "channel": item["snippet"]["channelTitle"],
        }

    except HttpError as e:
        if e.resp.status == 403:
            raise  # Re-raise quota errors so syncer can handle them
        print(f"[YouTube] Search error: {e}")
        return None


def create_playlist(youtube, title: str, description: str = "") -> Optional[str]:
    """
    Creates a new YouTube playlist.

    Returns:
        The new playlist ID, or None on failure.
    """
    try:
        response = youtube.playlists().insert(
            part="snippet,status",
            body={
                "snippet": {
                    "title": title,
                    "description": description,
                },
                "status": {
                    "privacyStatus": "private",
                },
            },
        ).execute()

        playlist_id = response["id"]
        print(f"[YouTube] Created playlist '{title}' → {playlist_id}")
        return playlist_id

    except HttpError as e:
        print(f"[YouTube] Failed to create playlist: {e}")
        return None


def add_video_to_playlist(youtube, playlist_id: str, video_id: str) -> bool:
    """
    Adds a video to a YouTube playlist.

    Returns:
        True on success, False on failure.
    """
    try:
        youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {
                        "kind": "youtube#video",
                        "videoId": video_id,
                    },
                }
            },
        ).execute()
        return True

    except HttpError as e:
        if e.resp.status == 403:
            raise  # Re-raise quota errors
        print(f"[YouTube] Failed to add video {video_id}: {e}")
        return False


def get_existing_playlists(youtube) -> List[Dict[str, Any]]:
    """
    Returns a list of the authenticated user's YouTube playlists.

    Returns:
        List of dicts: [{id, title}]
    """
    playlists = []
    page_token = None

    while True:
        request = youtube.playlists().list(
            part="snippet",
            mine=True,
            maxResults=50,
            pageToken=page_token,
        )
        response = request.execute()

        for item in response.get("items", []):
            playlists.append(
                {
                    "id": item["id"],
                    "title": item["snippet"]["title"],
                }
            )

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return playlists


def get_playlist_video_ids(youtube, playlist_id: str) -> set:
    """
    Returns a set of video IDs already in a YouTube playlist.
    Used to avoid duplicate insertions.
    """
    video_ids = set()
    page_token = None

    while True:
        response = youtube.playlistItems().list(
            part="contentDetails",
            playlistId=playlist_id,
            maxResults=50,
            pageToken=page_token,
        ).execute()

        for item in response.get("items", []):
            video_ids.add(item["contentDetails"]["videoId"])

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return video_ids
