# Getting Started

Setup for the two Claude skills in this repo: `spotify-api` and
`youtube-api`. Each skill keeps its own credentials in its own `.env` file.

## Prerequisites

- Python 3.8 or higher
- Claude Desktop or another Agent Skills host, with network egress enabled
  (Settings, Developer, Allow network egress; allow `api.spotify.com` and
  `www.googleapis.com` if you use a domain allowlist)
- For Spotify: a Spotify account. Since February 2026, the owner of a
  Development Mode app must hold Spotify Premium
- For YouTube writes: a Google account with a Cloud project

## Spotify skill

### 1. Install dependencies

```bash
pip install -r spotify-api/requirements.txt
```

This installs `requests` and `python-dotenv`, plus `cairosvg` and `pillow`
for cover art generation.

### 2. Create a Spotify app

1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
2. Create an app
3. Add the redirect URI: `http://127.0.0.1:8888/callback`
4. Copy the **Client ID** and **Client Secret**

### 3. Configure credentials

```bash
cp spotify-api/.env.example spotify-api/.env
```

Fill in:

```env
SPOTIFY_CLIENT_ID=your_client_id_here
SPOTIFY_CLIENT_SECRET=your_client_secret_here
```

### 4. Get a refresh token

```bash
python get_refresh_token.py
```

This opens a browser to authorize with Spotify and prints a refresh token.
Add it to `spotify-api/.env`:

```env
SPOTIFY_REFRESH_TOKEN=your_refresh_token_here
```

The token helper requests the `ugc-image-upload` scope, which cover art
upload needs. Development Mode refresh tokens live 180 days; re-run the
helper when yours expires.

### 5. Test

```bash
python spotify-api/scripts/test_credentials.py
```

### 6. Use it

```python
from spotify_client import create_client_from_env

client = create_client_from_env()
client.refresh_access_token()

playlists = client.get_user_playlists()
for playlist in playlists:
    print(playlist["name"], playlist["items"]["total"])  # items, not tracks, since Feb 2026

from playlist_creator import PlaylistCreator
creator = PlaylistCreator(client)
creator.create_from_artist(artist_name="Radiohead", playlist_name="Radiohead Collection")
```

Full workflows are in [spotify-api/SKILL.md](spotify-api/SKILL.md); the
method map and the Feb 2026 changes are in
[docs/spotify-api-reference.md](docs/spotify-api-reference.md).

## YouTube skill

### 1. Install dependencies

```bash
pip install -r youtube-api/requirements.txt
```

### 2. Get credentials

In the [Google Cloud Console](https://console.cloud.google.com), enable the
YouTube Data API v3 for a project, then:

- **Reads** (search, video and playlist details): create an **API key**
  (APIs & Services, Credentials, Create credentials, API key)
- **Writes** (create playlists, add videos): create an **OAuth client**
  (Desktop app type), run a one-time consent for the scope
  `https://www.googleapis.com/auth/youtube`, and keep the refresh token

An API key cannot write. There is no key-only way to create a playlist.

### 3. Configure credentials

```bash
cp youtube-api/.env.example youtube-api/.env
```

```env
YOUTUBE_API_KEY=your_api_key_here
YOUTUBE_CLIENT_ID=your_oauth_client_id_here
YOUTUBE_CLIENT_SECRET=your_oauth_client_secret_here
YOUTUBE_REFRESH_TOKEN=your_refresh_token_here
```

Only fill in the OAuth lines if you need writes.

### 4. Mind the quota

The default quota is 10,000 units per day. A search costs 100 units, most
reads cost 1, and a playlist insert costs 50. A 100-track mirror costs about
a full day of quota in search alone, so plan big jobs accordingly. Details
are in [youtube-api/SKILL.md](youtube-api/SKILL.md).

### 5. Use it

```python
from youtube_client import create_client_from_env

client = create_client_from_env()
results = client.search_videos("Carl Perkins Blue Suede Shoes", max_results=5)
playlist = client.create_playlist("My DJ set, on video", privacy="private")
client.add_to_playlist(playlist["playlist_id"], results[0]["video_id"])
```

## Mirroring a playlist between platforms

`tools/mirror_playlist.py` matches a playlist's tracks on the other platform
and writes a report (matched, ambiguous, unmatched) instead of guessing.

```bash
# Fully offline: source tracks plus pre-fetched candidates, no credentials
python tools/mirror_playlist.py --from-file tracks.json candidates.json --out report.json

# Live, Spotify to YouTube (needs Spotify credentials and YOUTUBE_API_KEY)
python tools/mirror_playlist.py --direction spotify-to-youtube --source-file tracks.json
```

## Common issues

### "Network access blocked"

The Spotify client detects this and prints the fix: enable network egress
in Claude Desktop and allow `api.spotify.com`, then restart Claude Desktop.

### "Missing credentials"

Check the skill's `.env` file has the values listed above. For Spotify,
`spotify_client.get_validation_errors()` prints exactly what is missing.

### "Token expired" or 401s

For Spotify, re-run `python get_refresh_token.py`. For YouTube writes, redo
the OAuth consent and update `YOUTUBE_REFRESH_TOKEN`.

### Quota errors on YouTube

The client raises `QuotaExceededError`. Stop and resume after the midnight
Pacific reset, or request a quota increase in the Cloud Console.
