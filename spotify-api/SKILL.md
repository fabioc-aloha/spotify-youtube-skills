---
name: spotify-api
description: Create and manage Spotify playlists, search music, save tracks to the library, and control playback using the Spotify Web API, updated for the February 2026 API changes. Also generates custom playlist cover art (SVG to PNG) and uploads it. When generating cover art, read references/COVER_ART_LLM_GUIDE.md FIRST for complete execution instructions. Use this to create playlists by artist, theme, lyrics keywords, or a song list, add and remove tracks, search for music, and manage the user's Spotify account.
---

# Spotify API Skill

**Version**: 1.0.0 | **Release Date**: December 6, 2026

## Overview

This skill talks to the Spotify Web API through the `SpotifyClient` class in
`scripts/spotify_client.py`. Version 1.0.0 targets the API as it exists after
Spotify's February 2026 changes for Development Mode apps: playlist contents
live under `/playlists/{id}/items`, library writes go through `/me/library`,
playlist creation is `POST /me/playlists`, and search returns at most 10
results per call.

Use this skill when you need to:

- **Create playlists** from artist names, themes, lyric keywords, or a song list
- **Search** for tracks, artists, albums, and playlists
- **Add and remove tracks** in playlists, and save tracks to the library
- **Control playback** (play, pause, skip, volume, shuffle, repeat)
- **Read user data** (profile, top tracks and artists, saved tracks)
- **Generate playlist cover art** and upload it (see the cover art section)

## Core Capabilities

1. **Playlist Management** - Create, list, update playlists; unfollow to remove one from the library (Spotify has no delete-playlist endpoint)
2. **Playlist Creation Flows** - `PlaylistCreator` builds playlists by artist, theme, lyrics keywords, or song list, with deduplication
3. **Search** - Tracks, artists, albums, playlists, with field filters (`artist:`, `genre:`, `year:` and more). Maximum 10 results per call since Feb 2026
4. **Library** - Read saved tracks; save, remove, and check saved tracks through `/me/library`
5. **User Data** - Current user profile and top items (tracks or artists over 4 weeks, 6 months, or several years)
6. **Playback Control** - Play, pause, skip, seek, repeat, shuffle, volume, device list, currently playing
7. **Cover Art** - Generate SVG-based cover art, convert to PNG, and upload it to a playlist

Not available: Spotify removed its recommendations endpoint, genre seeds,
related artists, artist top tracks, and audio features, with no replacement.
Do not offer them. Discovery in this skill is search-based.

## Quick Start

### Prerequisites

**1. A Spotify app whose owner has Premium**

Since February 2026, Development Mode apps require the app owner to hold a
Spotify Premium account. Create the app in the
[Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and
add the redirect URI `http://127.0.0.1:8888/callback`.

**2. Enable Network Access (REQUIRED)**

This skill requires network access to reach `api.spotify.com`. In Claude
Desktop, enable network egress (Settings, Developer, Allow network egress)
and allow `api.spotify.com` if you use a domain allowlist. Without it, API
calls fail with connection errors, and the client raises a
`NetworkAccessError` explaining the fix.

**3. Install Dependencies**

```bash
pip install -r requirements.txt
```

- `requests` - HTTP calls to the Spotify Web API
- `python-dotenv` - Environment variable management
- `cairosvg` and `pillow` - Cover art generation only (SVG to PNG, image optimization)

**4. Credentials**

Copy `.env.example` to `.env` in the skill folder and fill in
`SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`, then run the repo root's
`get_refresh_token.py` once to obtain a refresh token and add it as
`SPOTIFY_REFRESH_TOKEN`. See `references/authentication_guide.md` for the
full OAuth walkthrough.

### Basic Setup

```python
from spotify_client import create_client_from_env

client = create_client_from_env()   # reads .env / environment
if client.refresh_token:
    client.refresh_access_token()
```

Or with explicit credentials:

```python
from spotify_client import SpotifyClient

client = SpotifyClient(
    client_id="YOUR_CLIENT_ID",
    client_secret="YOUR_CLIENT_SECRET",
    redirect_uri="http://127.0.0.1:8888/callback",
    refresh_token="YOUR_REFRESH_TOKEN"
)
client.refresh_access_token()
```

### Common Operations

```python
# List playlists (paginate: users can have more than 50)
playlists = client.get_user_playlists(limit=50, offset=0)
print(playlists[0]["name"], playlists[0]["items"]["total"])  # items, not tracks, since Feb 2026

# Create a playlist
playlist = client.create_playlist(name="My Playlist", description="...", public=True)

# Search (limit is clamped to 10, the Feb 2026 maximum)
results = client.search_tracks(query="artist:The Beatles", limit=10)

# Add and remove tracks
client.add_tracks_to_playlist(playlist["id"], ["track_id_1", "track_id_2"])
client.remove_tracks_from_playlist(playlist["id"], ["track_id_1"])

# Library
client.save_tracks(["track_id_1"])
print(client.check_saved_tracks(["track_id_1"]))
```

## Playlist Creation Workflows

`PlaylistCreator` (in `scripts/playlist_creator.py`) wraps the common flows.
Each returns the playlist plus track counts.

### By Artist

```python
from playlist_creator import PlaylistCreator

creator = PlaylistCreator(client)
result = creator.create_from_artist(artist_name="Radiohead", playlist_name="Radiohead Collection")
```

This searches with the `artist:` filter. It used to read the artist's top
tracks, but Spotify removed that endpoint in Feb 2026, so collections are
built from search results and capped by the 10-per-query search limit.

### By Theme or Mood

Run several focused searches (genre and mood keywords, year ranges), merge,
and deduplicate. Spotify's search ranking does the heavy lifting; three to
five good queries beat one broad one.

```python
result = creator.create_from_theme(
    theme_keywords=["indie chill", "indie year:2020-2024"],
    playlist_name="Chill Indie Evening"
)
```

### By Lyrics Keywords

Spotify search indexes titles and metadata, not full lyrics, so this matches
songs whose titles and descriptions carry the keywords.

```python
result = creator.create_from_lyrics(
    lyric_keywords=["love", "heartbreak", "midnight"],
    playlist_name="Love & Heartbreak"
)
```

### From a Song List

```python
result = creator.create_from_song_list(
    song_list=["Shape of You", "Blinding Lights", "As It Was"],
    playlist_name="My Favorites"
)
# result reports tracks_found and not_found_songs
```

### Seed-Based Discovery (search approximation)

`create_from_recommendations` keeps its name for compatibility, but Spotify's
recommendations endpoint is gone. It now turns each seed into a search
(artist names, track names, genre or mood keywords, not Spotify IDs), merges
the results, and deduplicates. Results are reasonable playlists, but they are
not Spotify's recommendation engine output.

```python
result = creator.create_from_recommendations(
    playlist_name="Discovery Mix",
    seed_artists=["Radiohead"],
    seed_genres=["trip hop"],
    limit=50
)
```

## Cover Art

The skill can generate a playlist cover (SVG rendered to PNG with large,
thumbnail-readable typography) and upload it.

> **Before generating cover art, read
> [references/COVER_ART_LLM_GUIDE.md](references/COVER_ART_LLM_GUIDE.md).**
> It holds the complete execution instructions: content analysis,
> genre-to-color and mood-to-color mapping, typography rules, and the
> quality checklist. Do not improvise cover art without it.

Uploading requires the `ugc-image-upload` scope in the token. Without it,
uploads return 401; the image can still be generated locally and uploaded
manually through Spotify's apps. Troubleshooting:
[COVER_ART_TROUBLESHOOTING.md](COVER_ART_TROUBLESHOOTING.md).

```python
from cover_art_generator import CoverArtGenerator

art_gen = CoverArtGenerator(client_id, client_secret, access_token)
art_gen.create_and_upload_cover(
    playlist_id=playlist["id"],
    title="Beast Mode",
    subtitle="Gym",
    gradient_start="#E63946",   # colors come from the guide's analysis
    gradient_end="#1D1D1D",
    text_color="#FFFFFF"
)
```

## Other Operations

```python
# Profile (Feb 2026 profiles no longer include email, country, or follower counts)
profile = client.get_current_user()
print(profile["display_name"], profile["id"])

# Top items: time_range is short_term (~4 weeks), medium_term (~6 months), long_term (several years)
top = client.get_top_items(item_type="tracks", time_range="medium_term", limit=20)

# Playback
client.start_playback(context_uri="spotify:playlist:PLAYLIST_ID")
client.pause_playback()
client.next_track()
current = client.get_currently_playing()
```

## Authentication & Credentials

See `references/authentication_guide.md` for the OAuth flow and credential
management. Environment variables: `SPOTIFY_CLIENT_ID`,
`SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI`, `SPOTIFY_REFRESH_TOKEN`,
and optionally `SPOTIFY_ACCESS_TOKEN`.

## API Reference

See `references/api_reference.md` for the endpoint list as of Feb 2026
(including the removed endpoints), and the repo's
`docs/spotify-api-reference.md` for the full client method map, the wrapper
and export tooling, and scope notes.

## Scripts

- `scripts/spotify_client.py` - The client: auth and token refresh, playlists,
  search, library, user data, playback. Also `SpotifyAPIWrapper` for
  graceful-degradation app use, `validate_credentials()`, and
  `check_network_access()`.
- `scripts/playlist_creator.py` - The creation flows above.
- `scripts/cover_art_generator.py` - Cover art generation and upload.
- `scripts/export_data.py` - Export profile, playlists, and top items as
  JSON for static apps (run it directly; see `docs/spotify-api-reference.md`).
- `scripts/test_credentials.py` - Smoke test for credentials and API access.
