"""
ui/app.py
Optional Streamlit web UI for the Spotify-to-YouTube Playlist Syncer.

Run with:
    streamlit run ui/app.py
"""

import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
import streamlit as st
from dotenv import load_dotenv

from auth.spotify_auth import get_spotify_client
from auth.youtube_auth import get_youtube_service
from core.spotify_client import get_all_playlists, get_playlist_tracks
from core.youtube_client import (
    search_video,
    create_playlist,
    add_video_to_playlist,
    get_existing_playlists,
    get_playlist_video_ids,
)
from core.matcher import is_good_match
from core.syncer import sync_playlist

load_dotenv()

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Spotify → YouTube Syncer",
    page_icon="🎵",
    layout="centered",
)

st.title("🎵 Spotify → YouTube Playlist Syncer")
st.markdown("Sync your Spotify playlists to YouTube in a few clicks.")

# ── Session state for cached API clients ──────────────────────────────────────
if "sp" not in st.session_state:
    st.session_state.sp = None
if "youtube" not in st.session_state:
    st.session_state.youtube = None

# ── Authentication ────────────────────────────────────────────────────────────
with st.expander("🔐 Authentication", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Connect Spotify", use_container_width=True):
            with st.spinner("Connecting to Spotify…"):
                try:
                    st.session_state.sp = get_spotify_client()
                    st.success("✓ Spotify connected")
                except Exception as e:
                    st.error(f"Spotify error: {e}")

    with col2:
        if st.button("Connect YouTube", use_container_width=True):
            with st.spinner("Connecting to YouTube…"):
                try:
                    st.session_state.youtube = get_youtube_service()
                    st.success("✓ YouTube connected")
                except Exception as e:
                    st.error(f"YouTube error: {e}")

sp = st.session_state.sp
youtube = st.session_state.youtube

# ── Playlist selection ────────────────────────────────────────────────────────
if sp:
    st.divider()
    st.subheader("📋 Select a Spotify Playlist")

    with st.spinner("Loading playlists…"):
        playlists = get_all_playlists(sp)

    playlist_names = [f"{p['name']}  ({p['track_count']} tracks)" for p in playlists]
    selected_idx = st.selectbox("Spotify Playlist", range(len(playlist_names)), format_func=lambda i: playlist_names[i])
    selected_playlist = playlists[selected_idx]

    # ── Options ───────────────────────────────────────────────────────────────
    st.divider()
    st.subheader("⚙️ Options")
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        update_existing = st.checkbox("Update existing playlist", value=False)
    with col_b:
        dry_run = st.checkbox("Dry run (no API writes)", value=False)
    with col_c:
        threshold = st.slider("Match threshold", 50, 100, 75)

    # ── Sync button ───────────────────────────────────────────────────────────
    st.divider()
    if st.button("🚀 Start Sync", type="primary", use_container_width=True, disabled=(youtube is None and not dry_run)):
        if not youtube and not dry_run:
            st.warning("Please connect to YouTube first.")
        else:
            tracks = get_playlist_tracks(sp, selected_playlist["id"])

            if not tracks:
                st.warning("This playlist is empty.")
            else:
                progress_bar = st.progress(0, text="Starting sync…")
                results_rows = []

                synced = skipped = failed = 0
                yt_playlist_id = "DRY_RUN" if dry_run else None

                if not dry_run and youtube:
                    existing = get_existing_playlists(youtube)
                    match = next((p for p in existing if p["title"] == selected_playlist["name"]), None)
                    if match and update_existing:
                        yt_playlist_id = match["id"]
                        existing_ids = get_playlist_video_ids(youtube, yt_playlist_id)
                    else:
                        title = selected_playlist["name"] if not match else f"{selected_playlist['name']} (Synced)"
                        yt_playlist_id = create_playlist(youtube, title)
                        existing_ids = set()
                else:
                    existing_ids = set()

                for i, track in enumerate(tracks):
                    query = f"{track['artist_name']} - {track['track_name']} official audio"
                    pct = (i + 1) / len(tracks)
                    progress_bar.progress(pct, text=f"[{i+1}/{len(tracks)}] {track['artist_name']} — {track['track_name']}")

                    if dry_run:
                        results_rows.append(
                            {"Track": track["track_name"], "Artist": track["artist_name"],
                             "Status": "🔵 Dry run", "Confidence": "—", "YouTube Title": "—"}
                        )
                        synced += 1
                        time.sleep(0.05)
                        continue

                    result = search_video(youtube, query)
                    if not result:
                        results_rows.append(
                            {"Track": track["track_name"], "Artist": track["artist_name"],
                             "Status": "❌ No results", "Confidence": "—", "YouTube Title": "—"}
                        )
                        failed += 1
                        continue

                    is_match, score = is_good_match(track, result, threshold)
                    if not is_match:
                        results_rows.append(
                            {"Track": track["track_name"], "Artist": track["artist_name"],
                             "Status": "⚠️ Low confidence", "Confidence": f"{score:.0f}", "YouTube Title": result["title"]}
                        )
                        skipped += 1
                        continue

                    if result["video_id"] in existing_ids:
                        results_rows.append(
                            {"Track": track["track_name"], "Artist": track["artist_name"],
                             "Status": "⏭ Already synced", "Confidence": f"{score:.0f}", "YouTube Title": result["title"]}
                        )
                        synced += 1
                        continue

                    ok = add_video_to_playlist(youtube, yt_playlist_id, result["video_id"])
                    if ok:
                        existing_ids.add(result["video_id"])
                        results_rows.append(
                            {"Track": track["track_name"], "Artist": track["artist_name"],
                             "Status": "✅ Synced", "Confidence": f"{score:.0f}", "YouTube Title": result["title"]}
                        )
                        synced += 1
                    else:
                        results_rows.append(
                            {"Track": track["track_name"], "Artist": track["artist_name"],
                             "Status": "❌ Failed", "Confidence": f"{score:.0f}", "YouTube Title": result["title"]}
                        )
                        failed += 1

                    time.sleep(0.5)

                progress_bar.progress(1.0, text="✅ Done!")

                st.subheader("📊 Results")
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Total", len(tracks))
                col2.metric("Synced", synced)
                col3.metric("Skipped", skipped)
                col4.metric("Failed", failed)

                st.dataframe(results_rows, use_container_width=True)
else:
    st.info("👆 Connect to Spotify first to load your playlists.")
