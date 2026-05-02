# 🎵 Spotify-to-YouTube Playlist Syncer

> Automatically sync your Spotify playlists to YouTube using official APIs — with fuzzy matching, quota awareness, and an optional Streamlit web UI.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## ✨ Features

- 🔄 Sync any or all Spotify playlists to YouTube in one command
- 🤖 Fuzzy matching to avoid wrong versions, covers, and live recordings
- ♻️ Update existing YouTube playlists (or create new ones)
- 🚫 Duplicate prevention — won't add a video already in the playlist
- 📊 Full sync log saved to `data/sync_log.json`
- 🛡️ Handles quota errors, empty playlists, and expired tokens gracefully
- 🌐 Optional Streamlit web UI for a visual workflow

---

## 📋 Prerequisites

- Python 3.10 or higher
- A **Spotify Developer** account
- A **Google Cloud** account

---

## 🚀 Quick Start

### 1. Clone the repo

```bash
git clone https://github.com/saxrasm/Spotify-to-YouTube-Playlist-Syncer.git
cd Spotify-to-YouTube-Playlist-Syncer
```

### 2. Create a virtual environment & install dependencies

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux

pip install -r requirements.txt
```

### 3. Set up your `.env` file

Copy the example and fill in your credentials:

```bash
cp .env.example .env
```

```
SPOTIFY_CLIENT_ID=your_spotify_client_id
SPOTIFY_CLIENT_SECRET=your_spotify_client_secret
SPOTIFY_REDIRECT_URI=http://localhost:8888/callback
GOOGLE_CLIENT_SECRETS_FILE=client_secrets.json
```

---

## 🔑 API Setup (One-time)

### Spotify

1. Go to [https://developer.spotify.com/dashboard](https://developer.spotify.com/dashboard)
2. Click **Create App**
3. Under **Redirect URIs**, add `http://localhost:8888/callback`
4. Copy your **Client ID** and **Client Secret** into `.env`

### YouTube (Google)

1. Go to [https://console.cloud.google.com](https://console.cloud.google.com)
2. Create a new project (e.g. `spotify-yt-sync`)
3. Navigate to **APIs & Services → Library** → search and enable **YouTube Data API v3**
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID**
   - Application type: **Desktop App**
5. Under **Authorized redirect URIs**, add `http://localhost:8080/`
6. Click **Download JSON** and rename/move the file to the project root as `client_secrets.json`

---

## 🖥️ CLI Usage

### List all your Spotify playlists

```bash
python main.py --list
```

Output:
```
   #  Tracks  Playlist Name
────────────────────────────────────────────────────────────
   0      42  Chill Vibes
       ID: 37i9dQZF1DX...
   1      88  Road Trip Bangers
       ID: 6rqhFgbbKwnb...
```

### Sync a single playlist

```bash
python main.py --sync <playlist_id>
```

### Sync all playlists

```bash
python main.py --sync all
```

### Update an existing YouTube playlist

```bash
python main.py --sync <playlist_id> --update
```

> Without `--update`, a new playlist named `Playlist Name (Synced)` is created.

### Dry run (preview without making changes)

```bash
python main.py --sync <playlist_id> --dry-run
```

### Adjust fuzzy match threshold

```bash
python main.py --sync <playlist_id> --threshold 80
```

> Default threshold is `75`. Higher values = stricter matching.

---

## 🌐 Web UI (Streamlit)

For a visual interface:

```bash
streamlit run ui/app.py
```

This opens a browser UI where you can:
- Connect to Spotify and YouTube with a button click
- Browse and select playlists from a dropdown
- Toggle update/dry-run/threshold options
- Watch a live progress bar as tracks sync
- View a per-track results table with confidence scores

---

## ⚠️ YouTube API Quota

The YouTube Data API v3 has a **10,000 unit/day** free quota.

| Operation | Cost |
|---|---|
| `search.list` (find video) | 100 units |
| `playlistItems.insert` (add video) | 50 units |
| **Per song** | **~150 units** |
| **Max songs/day** | **~66** |

If you hit the daily limit, the tool will detect the `HTTP 403` error, stop gracefully, and tell you to wait until midnight Pacific Time.

For higher limits, apply for a quota increase in the [Google Cloud Console](https://console.cloud.google.com/apis/api/youtube.googleapis.com/quotas).

---

## 📁 Project Structure

```
spotify-to-youtube/
├── .env                    # Your secrets (never commit this)
├── .env.example            # Template for .env
├── client_secrets.json     # Google OAuth credentials (never commit)
├── token.json              # Cached YouTube token (auto-generated)
├── .spotify_cache          # Cached Spotify token (auto-generated)
├── requirements.txt
├── README.md
├── main.py                 # CLI entry point
├── auth/
│   ├── spotify_auth.py     # Spotify OAuth
│   └── youtube_auth.py     # YouTube OAuth with auto-refresh
├── core/
│   ├── spotify_client.py   # Spotify API helpers
│   ├── youtube_client.py   # YouTube API helpers
│   ├── matcher.py          # Fuzzy match validation
│   └── syncer.py           # Orchestration logic
├── data/
│   └── sync_log.json       # Persistent sync history
├── ui/
│   └── app.py              # Streamlit web UI
└── tests/
    └── test_matcher.py     # Unit tests
```

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

---

## 🛠️ Edge Cases Handled

| Situation | Handling |
|---|---|
| Track has multiple artists | Uses primary artist only |
| Track name has special characters | Stripped before building query |
| YouTube returns no results | Logged as `failed`, sync continues |
| Spotify playlist is empty | Skipped with a warning |
| YouTube playlist already has the video | Detected and skipped (no duplicates) |
| API token expired | Auto-refreshes using cached refresh token |
| Daily YouTube quota exceeded | Detects HTTP 403, stops and notifies |
| Local files / podcast episodes | Detected and skipped |

---

## 📝 Sync Log

Every run appends to `data/sync_log.json`:

```json
{
  "runs": [
    {
      "timestamp": "2026-05-03T10:00:00",
      "spotify_playlist": "Chill Vibes",
      "spotify_playlist_id": "37i9dQZF1DX...",
      "youtube_playlist_id": "PLxxxxxx",
      "total": 50,
      "synced": 47,
      "skipped": 2,
      "failed": 1,
      "skipped_tracks": [
        {
          "track": "Song Name",
          "artist": "Artist",
          "reason": "low_confidence",
          "score": 62.0,
          "youtube_title": "Some Cover Version"
        }
      ]
    }
  ]
}
```

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🙌 Contributing

Pull requests are welcome! Please open an issue first to discuss major changes.
