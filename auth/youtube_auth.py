"""
auth/youtube_auth.py
Handles YouTube OAuth authentication using Google's client libraries.
"""

import os
import json
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/youtube"]
TOKEN_FILE = "token.json"


def get_youtube_service():
    """
    Returns an authenticated YouTube API service object.
    Caches credentials to token.json for subsequent runs.
    Automatically refreshes expired tokens using the cached refresh token.
    """
    client_secrets_file = os.getenv("GOOGLE_CLIENT_SECRETS_FILE", "client_secrets.json")

    if not os.path.exists(client_secrets_file):
        raise FileNotFoundError(
            f"Google client secrets file '{client_secrets_file}' not found.\n"
            "Download it from Google Cloud Console → Credentials → OAuth 2.0 Client IDs."
        )

    creds = None

    # Load cached credentials if available
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # Refresh or re-authenticate as needed
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                print("[YouTube Auth] Access token refreshed automatically.")
            except Exception as e:
                print(f"[YouTube Auth] Token refresh failed ({e}), re-authenticating...")
                creds = None

        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
            creds = flow.run_local_server(port=8080, prompt="consent")
            print("[YouTube Auth] Authentication successful.")

        # Persist the credentials
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)
