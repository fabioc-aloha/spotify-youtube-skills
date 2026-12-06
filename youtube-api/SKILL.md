---
name: youtube-api
description: Search YouTube videos, read video and playlist details, create YouTube playlists, and add videos to them using the YouTube Data API v3, from Claude. Also mirrors playlists between Spotify and YouTube with the cross-platform matching tool in tools/mirror_playlist.py. Use this when the user wants to find videos, inspect or build a YouTube playlist, or copy a playlist between Spotify and YouTube. Reads use an API key; playlist writes use OAuth 2.0. Enforces YouTube quota discipline (search is expensive).
---

# YouTube API Skill

## Overview

**This skill lets Claude work with YouTube through the YouTube Data API v3: search, read, and (with OAuth) write playlists.**

It is the YouTube sibling of the `spotify-api` skill in this repo. Together they cover both platforms, and the mirroring tool (`tools/mirror_playlist.py`) copies a playlist from one to the other with a match report instead of silent guesses.

Use this skill when you need to:

- 🔍 **Search** for videos by title, artist, or topic
- 🎬 **Read** a video's title, channel, and duration
- 📋 **Read** the contents of a YouTube playlist
- ➕ **Create playlists** and add videos to them (OAuth required)
- 🔀 **Mirror a playlist** between Spotify and YouTube

## Core Capabilities

1. **Video Search** - Find videos, returns ids, titles, and channel names
2. **Video and Playlist Reads** - Details for one video, contents of a playlist
3. **Playlist Writes** - Create a playlist (private by default) and add videos
4. **Cross-Platform Mirroring** - Match a Spotify playlist's tracks to YouTube videos (or the reverse) and report matched, ambiguous, and unmatched items

## Quick Start

All YouTube operations use the `YouTubeClient` class from `scripts/youtube_client.py`.

### Prerequisites

**1. Enable Network Access (REQUIRED)**

This skill requires network access to reach `www.googleapis.com`. In Claude Desktop, enable network egress (Settings → Developer → Allow network egress) and allow `www.googleapis.com` and `oauth2.googleapis.com` if you use a domain allowlist.

**2. Install Dependencies**

```bash
pip install -r requirements.txt
```

Required packages:

- `requests>=2.31.0` - HTTP requests for the YouTube Data API
- `python-dotenv>=1.0.0` - Environment variable management

**3. Configure Credentials**

Copy `.env.example` to `.env` and fill in what you need (see Authentication). No credentials are stored in code.

### Basic Setup

```python
from youtube_client import create_client_from_env

client = create_client_from_env()   # reads environment / .env

# Reads (API key)
results = client.search_videos("Carl Perkins Blue Suede Shoes", max_results=5)
video = client.get_video(results[0]["video_id"])
items = client.get_playlist_items("PL...")   # a playlist id

# Writes (OAuth)
playlist = client.create_playlist("My DJ set, on video", privacy="private")
client.add_to_playlist(playlist["playlist_id"], results[0]["video_id"])
```

## Authentication

Two modes, kept separate on purpose. Mixing them up is the most common setup mistake.

| Mode | Used for | Environment variables |
| --- | --- | --- |
| API key | Reads only: search, video details, public playlist contents | `YOUTUBE_API_KEY` |
| OAuth 2.0 | Writes: create playlist, add items | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` |

- Get an **API key** in the Google Cloud Console: enable "YouTube Data API v3", then APIs & Services → Credentials → Create credentials → API key.
- An API key **cannot write**. There is no key-only way to create a playlist.
- For **OAuth**, create an OAuth client (Desktop app type) in the same console, run a one-time consent flow for the scope `https://www.googleapis.com/auth/youtube`, and store the resulting refresh token as `YOUTUBE_REFRESH_TOKEN`. The client exchanges it for short-lived access tokens automatically.
- The client raises a specific error for each missing piece (`MissingCredentialsError` for reads, `OAuthRequiredError` for writes) rather than failing with a raw HTTP 401.

## Quota Discipline

The YouTube Data API runs on a quota budget. The documented defaults:

- **10,000 units per day**, resetting at midnight Pacific.
- **Search costs 100 units per call.** That is the whole day's budget in 100 searches.
- Most reads (videos, playlistItems) cost **1 unit** per call.
- Playlist inserts (create, add item) cost **50 units** each.

Rules this skill follows:

1. **Search is the budget.** Never search inside a loop over user input without counting first: N tracks to mirror = N searches = 100N units.
2. **Batch and cache.** Search once per unique query, reuse results, and prefer `videos` / `playlistItems` reads (1 unit) to confirm details instead of searching again.
3. **Plan big jobs.** A 100-track mirror costs about 10,000 units in search alone, the full default day. Split large mirrors across days or request a quota increase in the console (Quotas page) before starting.
4. On a `quotaExceeded` error the client raises `QuotaExceededError`. Stop, report what is done, and resume after the reset; do not retry in a loop.

## Mirroring Playlists

`tools/mirror_playlist.py` (repo root) matches a source playlist's items on the other platform and writes a report: each item is **matched** (with the chosen id/uri and a score), **ambiguous** (two close candidates; a human picks), or **unmatched** (with near-misses listed). It never guesses below its match threshold.

```bash
# Fully offline: source tracks + pre-fetched candidates, no credentials
python tools/mirror_playlist.py --from-file tracks.json candidates.json --out report.json

# Live, Spotify -> YouTube (needs Spotify creds + YOUTUBE_API_KEY)
python tools/mirror_playlist.py --direction spotify-to-youtube --source-file tracks.json
```

Matching normalizes titles (drops "(Official Video)", "[Remastered]", "feat. ..." suffixes) and scores title + artist token overlap. See the tool's docstring for the file formats.

## Version

**Version**: 1.0.0 | **Added**: December 6, 2026, as the YouTube half of the spotify-youtube-skills modernization.
