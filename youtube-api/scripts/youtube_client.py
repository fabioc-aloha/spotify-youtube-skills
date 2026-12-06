"""
YouTube Data API v3 Client Wrapper

Provides access to YouTube for video search, video and playlist reads,
and (with OAuth) playlist creation. This is the YouTube sibling of
spotify-api/scripts/spotify_client.py.

Two auth modes, kept separate on purpose:

- API key (read-only): search, video details, public playlist reads.
  Set YOUTUBE_API_KEY. An API key cannot write, ever.
- OAuth 2.0 (writes): create playlists and add items. Set
  YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN
  (a refresh token for the youtube scope, obtained from a one-time
  consent flow). Write methods refuse to run without these.

Quota: the documented default quota is 10,000 units/day. A search call
costs 100 units, most reads cost 1, a playlist insert costs 50. Search
is the expensive operation, so batch and cache instead of searching
per keystroke.

Credentials are read from environment variables only. Nothing is
stored in this file.
"""

import os
import time
import requests
from typing import Dict, List, Optional
from pathlib import Path

# Try to load environment variables from .env file
try:
    from dotenv import load_dotenv
    # Look for .env file in the parent directory (youtube-api folder)
    env_path = Path(__file__).parent.parent / '.env'
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
except ImportError:
    # dotenv not available, will use system environment variables
    pass


class YouTubeError(Exception):
    """Base error for YouTube API failures."""
    pass


class QuotaExceededError(YouTubeError):
    """Raised when the daily YouTube Data API quota is exhausted."""
    pass


class MissingCredentialsError(YouTubeError):
    """Raised when a read runs without YOUTUBE_API_KEY set."""
    pass


class OAuthRequiredError(YouTubeError):
    """Raised when a write runs without the OAuth credentials set."""
    pass


class YouTubeClient:
    """Thin YouTube Data API v3 client (requests only)."""

    BASE_URL = "https://www.googleapis.com/youtube/v3"
    TOKEN_URL = "https://oauth2.googleapis.com/token"

    # Documented quota costs (units) for the calls this client makes.
    QUOTA_COSTS = {"search": 100, "videos": 1, "playlistItems": 1,
                   "playlists.insert": 50, "playlistItems.insert": 50}

    def __init__(self, api_key: str = None, client_id: str = None,
                 client_secret: str = None, refresh_token: str = None,
                 access_token: str = None):
        self.api_key = api_key
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.access_token = access_token
        self.token_expires_at = None

    # -- auth helpers -------------------------------------------------

    def _require_api_key(self):
        if not self.api_key:
            raise MissingCredentialsError(
                "YOUTUBE_API_KEY is not set. Reads (search, video and "
                "playlist lookups) need an API key from the Google Cloud "
                "Console (APIs & Services -> Credentials). Writes need "
                "OAuth instead; see SKILL.md."
            )

    def _require_oauth(self):
        missing = [name for name, value in (
            ("YOUTUBE_CLIENT_ID", self.client_id),
            ("YOUTUBE_CLIENT_SECRET", self.client_secret),
            ("YOUTUBE_REFRESH_TOKEN", self.refresh_token),
        ) if not value]
        if missing:
            raise OAuthRequiredError(
                "Playlist writes need OAuth 2.0; an API key cannot write. "
                "Missing environment variables: " + ", ".join(missing) +
                ". Create an OAuth client in the Google Cloud Console, "
                "run a one-time consent for the youtube scope, and store "
                "the refresh token. See SKILL.md."
            )

    def _get_access_token(self) -> str:
        if self.access_token and self.token_expires_at \
                and time.time() < self.token_expires_at:
            return self.access_token
        self._require_oauth()
        resp = requests.post(self.TOKEN_URL, data={
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token",
        })
        if resp.status_code != 200:
            raise YouTubeError(
                f"OAuth token exchange failed ({resp.status_code}): "
                f"{resp.text[:200]}"
            )
        data = resp.json()
        self.access_token = data["access_token"]
        self.token_expires_at = time.time() + data.get("expires_in", 3600) - 60
        return self.access_token

    # -- request plumbing ----------------------------------------------

    def _request(self, method: str, path: str, params: Dict = None,
                 json_body: Dict = None, auth: str = "key") -> Dict:
        params = dict(params or {})
        headers = {}
        if auth == "key":
            self._require_api_key()
            params["key"] = self.api_key
        elif auth == "oauth":
            headers["Authorization"] = f"Bearer {self._get_access_token()}"
        else:
            raise ValueError(f"unknown auth mode: {auth}")

        resp = requests.request(method, f"{self.BASE_URL}/{path}",
                                params=params, json=json_body,
                                headers=headers)
        if resp.status_code >= 400:
            self._raise_for_status(resp)
        return resp.json() if resp.text else {}

    @staticmethod
    def _raise_for_status(resp):
        reason = None
        message = resp.text[:200]
        try:
            error = resp.json().get("error", {})
            message = error.get("message", message)
            errors = error.get("errors") or []
            if errors:
                reason = errors[0].get("reason")
        except ValueError:
            pass
        if resp.status_code == 403 and reason in (
                "quotaExceeded", "dailyLimitExceeded"):
            raise QuotaExceededError(
                "YouTube Data API quota exceeded (documented default is "
                "10,000 units/day and search costs 100 units a call). "
                "Wait for the Pacific-midnight reset or request a quota "
                "increase in the Google Cloud Console."
            )
        raise YouTubeError(f"YouTube API error {resp.status_code}: {message}")

    # -- reads (API key) -----------------------------------------------

    def search_videos(self, query: str, max_results: int = 10) -> List[Dict]:
        """Search videos. Costs 100 quota units per call.

        Returns a list of {video_id, title, channel_title} dicts.
        """
        data = self._request("GET", "search", params={
            "part": "snippet", "type": "video", "q": query,
            "maxResults": max(1, min(max_results, 50)),
        })
        return [{
            "video_id": item["id"]["videoId"],
            "title": item["snippet"]["title"],
            "channel_title": item["snippet"].get("channelTitle", ""),
        } for item in data.get("items", []) if item.get("id", {}).get("videoId")]

    def get_video(self, video_id: str) -> Optional[Dict]:
        """Fetch one video's snippet and content details. Costs 1 unit."""
        data = self._request("GET", "videos", params={
            "part": "snippet,contentDetails", "id": video_id,
        })
        items = data.get("items", [])
        if not items:
            return None
        item = items[0]
        return {
            "video_id": item["id"],
            "title": item["snippet"]["title"],
            "channel_title": item["snippet"].get("channelTitle", ""),
            "duration": item.get("contentDetails", {}).get("duration"),
        }

    def get_playlist_items(self, playlist_id: str,
                           max_results: int = 50) -> List[Dict]:
        """List a playlist's videos. Costs 1 unit per page of 50.

        Returns a list of {video_id, title, channel_title} dicts.
        """
        results = []
        page_token = None
        while len(results) < max_results:
            params = {"part": "snippet", "playlistId": playlist_id,
                      "maxResults": min(50, max_results - len(results))}
            if page_token:
                params["pageToken"] = page_token
            data = self._request("GET", "playlistItems", params=params)
            for item in data.get("items", []):
                snippet = item.get("snippet", {})
                video_id = snippet.get("resourceId", {}).get("videoId")
                if video_id:
                    results.append({
                        "video_id": video_id,
                        "title": snippet.get("title", ""),
                        "channel_title": snippet.get(
                            "videoOwnerChannelTitle", ""),
                    })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return results

    # -- writes (OAuth) --------------------------------------------------

    def create_playlist(self, title: str, description: str = "",
                        privacy: str = "private") -> Dict:
        """Create a playlist on the authorized user's channel.

        Requires OAuth. Costs 50 quota units.
        Returns {playlist_id, title}.
        """
        if privacy not in ("private", "public", "unlisted"):
            raise ValueError(
                f"privacy must be private, public, or unlisted, "
                f"got {privacy!r}")
        data = self._request("POST", "playlists",
                             params={"part": "snippet,status"},
                             json_body={
                                 "snippet": {"title": title,
                                             "description": description},
                                 "status": {"privacyStatus": privacy},
                             }, auth="oauth")
        return {"playlist_id": data["id"], "title": title}

    def add_to_playlist(self, playlist_id: str, video_id: str) -> Dict:
        """Add a video to a playlist. Requires OAuth. Costs 50 units.

        Returns {playlist_item_id, playlist_id, video_id}.
        """
        data = self._request("POST", "playlistItems",
                             params={"part": "snippet"},
                             json_body={"snippet": {
                                 "playlistId": playlist_id,
                                 "resourceId": {"kind": "youtube#video",
                                                "videoId": video_id},
                             }}, auth="oauth")
        return {"playlist_item_id": data["id"],
                "playlist_id": playlist_id, "video_id": video_id}


def create_client_from_env() -> YouTubeClient:
    """
    Create YouTubeClient from environment variables.

    Reads (search, lookups) need:
    - YOUTUBE_API_KEY

    Writes (create playlist, add items) additionally need:
    - YOUTUBE_CLIENT_ID
    - YOUTUBE_CLIENT_SECRET
    - YOUTUBE_REFRESH_TOKEN

    Nothing is required at construction time; each method raises a
    helpful error when its own auth mode is not configured.
    """
    return YouTubeClient(
        api_key=os.getenv('YOUTUBE_API_KEY'),
        client_id=os.getenv('YOUTUBE_CLIENT_ID'),
        client_secret=os.getenv('YOUTUBE_CLIENT_SECRET'),
        refresh_token=os.getenv('YOUTUBE_REFRESH_TOKEN'),
        access_token=os.getenv('YOUTUBE_ACCESS_TOKEN'),
    )
