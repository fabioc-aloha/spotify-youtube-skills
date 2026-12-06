# Spotify API Reference

Reference for the `spotify-api` skill in this repo: the `SpotifyClient` Python
wrapper in `spotify-api/scripts/spotify_client.py`, the `PlaylistCreator`
helpers, and the state of the Spotify Web API after the February 2026 changes
for Development Mode apps.

For endpoint-level detail (response shapes, error formats), see
`spotify-api/references/api_reference.md`. For OAuth setup, see
`spotify-api/references/authentication_guide.md`.

## Requirements (February 2026 rules)

- A Spotify app in Development Mode. Since February 2026, the app owner must
  hold a Spotify Premium account.
- The client credentials flow no longer serves metadata endpoints. This client
  uses the authorization code flow with a refresh token.
- Redirect URI used by `get_refresh_token.py`: `http://127.0.0.1:8888/callback`.

## SpotifyClient methods

### Playlists

| Method | Endpoint | Notes |
| --- | --- | --- |
| `get_user_playlists(limit, offset)` | GET `/me/playlists` | Paginate with limit/offset |
| `create_playlist(name, description, public)` | POST `/me/playlists` | Moved from `/users/{id}/playlists` in Feb 2026 |
| `get_playlist(playlist_id)` | GET `/playlists/{id}` | Contents returned only for playlists the user owns or collaborates on |
| `update_playlist(playlist_id, name, description, public)` | PUT `/playlists/{id}` | |
| `unfollow_playlist(playlist_id)` | DELETE `/me/library` | There is no delete-playlist endpoint; unfollow is the real operation. `delete_playlist` remains as an alias |
| `get_playlist_tracks(playlist_id, limit, offset)` | GET `/playlists/{id}/items` | Was `/tracks` before Feb 2026 |
| `add_tracks_to_playlist(playlist_id, track_ids)` | POST `/playlists/{id}/items` | Max 100 tracks per request |
| `remove_tracks_from_playlist(playlist_id, track_ids)` | DELETE `/playlists/{id}/items` | Body parameter renamed from `tracks` to `items` |

Playlist objects renamed their contents field: read `playlist["items"]["total"]`,
not `playlist["tracks"]["total"]`. Playlist items wrap each track as
`items.items[].item`.

### Search

`search_tracks`, `search_artists`, `search_albums`, `search_playlists`, and
`search(query, types)` all call GET `/search`.

February 2026 caps: maximum limit is 10 (down from 50), default is 5 (down
from 20). The client clamps every limit to 10. To gather more than 10 results
for a theme, run several focused queries and merge the results; that is what
`PlaylistCreator` does.

Search field filters that still work: `artist:`, `album:`, `track:`, `genre:`,
`year:`, `tag:new`, `tag:hipster`, `isrc:`, `upc:`. Combine with spaces (AND),
`OR`, and `-` (NOT). Example: `artist:"Radiohead" -live year:1990-1999`.

### Artists, tracks, albums

| Method | Endpoint |
| --- | --- |
| `get_artist(artist_id)` | GET `/artists/{id}` |
| `get_artist_albums(artist_id, limit, offset)` | GET `/artists/{id}/albums` |
| `get_track(track_id)` | GET `/tracks/{id}` |
| `get_tracks(track_ids)` | Loops single GET `/tracks/{id}`; the batch endpoint was removed |
| `get_album(album_id)` | GET `/albums/{id}` |
| `get_album_tracks(album_id, limit, offset)` | GET `/albums/{id}/tracks` |

### User and library

| Method | Endpoint | Notes |
| --- | --- | --- |
| `get_current_user()` | GET `/me` | Only the authorized user's profile exists now |
| `get_top_items(item_type, limit, offset, time_range)` | GET `/me/top/{type}` | `time_range`: `short_term` (about 4 weeks), `medium_term` (about 6 months), `long_term` (several years) |
| `get_saved_tracks(limit, offset)` | GET `/me/tracks` | The read endpoint survived Feb 2026 |
| `save_tracks(track_ids)` | PUT `/me/library` | Body takes Spotify URIs |
| `remove_saved_tracks(track_ids)` | DELETE `/me/library` | |
| `check_saved_tracks(track_ids)` | GET `/me/library/contains` | |

### Playback

`get_currently_playing`, `get_available_devices`, `start_playback`,
`pause_playback`, `next_track`, `previous_track`, `seek_to_position`,
`set_repeat_mode`, `set_shuffle`, `set_volume`. These endpoints were not
changed in Feb 2026. Playback control requires a Premium account on the
user side as well.

## Removed by Spotify, removed from this client

These endpoints are gone with no replacement, and the client methods went
with them. Any older guide or example that uses them is out of date.

| Removed endpoint | Was used for |
| --- | --- |
| GET `/recommendations` | Recommendation engine |
| GET `/recommendations/available-genre-seeds` | Genre seed list |
| GET `/artists/{id}/top-tracks` | Artist top tracks |
| GET `/artists/{id}/related-artists` | Related artists |
| GET `/audio-features/{id}` | Tempo, energy, and other audio features |
| GET `/tracks` (batch) | Fetching many tracks at once |
| GET `/users/{user_id}` | Other users' public profiles |

Response fields also removed: `popularity` (track, album, artist),
`followers` (artist, user), `available_markets`, album `label`, `linked_from`,
and user `email`, `product`, `country`, `explicit_content`. Code reading those
fields now gets nothing back.

What replaced the workflows:

- Artist collections: `PlaylistCreator.create_from_artist` searches with the
  `artist:` filter instead of calling top tracks. Results are capped at 10
  per query, so collections are smaller than the old flow produced.
- Seed-based discovery: `PlaylistCreator.create_from_recommendations` is now
  a search-based approximation. Seeds are artist names, track names, and
  genre or mood keywords (not Spotify IDs); each seed becomes a search,
  results are merged and deduplicated. It is not Spotify's recommendation
  engine, and results differ from what the removed endpoint returned.
- Tempo or BPM filtering is no longer possible: it depended on audio
  features. Search by genre and mood keywords instead.

## PlaylistCreator

`spotify-api/scripts/playlist_creator.py`. Higher-level flows built on the
client, each returning the playlist plus counts of what was added:

- `create_from_artist(artist_name, playlist_name, playlist_description, public, limit)`
- `create_from_theme(theme_keywords, playlist_name, ...)`
- `create_from_lyrics(lyric_keywords, playlist_name, ...)` (matches titles and
  metadata; Spotify search does not index full lyrics)
- `create_from_song_list(song_list, playlist_name, ...)`
- `create_from_recommendations(playlist_name, seed_artists, seed_tracks, seed_genres, ...)` (search-based, see above)
- `get_playlist_stats(playlist_id)`

## SpotifyAPIWrapper and data export

For application development rather than interactive use, `spotify_client.py`
also provides:

- `validate_credentials()` and `get_validation_errors()`: check which of
  client ID, client secret, refresh token, and redirect URI are configured
  before making calls.
- `SpotifyAPIWrapper(use_fallback=True)`: wraps a client with graceful
  degradation. `get_user_profile()`, `get_user_playlists(limit)`,
  `search_tracks(query, limit)`, and `create_playlist(...)` return empty or
  mock data instead of raising when the API is unavailable;
  `is_available()` and `get_error()` report the state. See
  `example_wrapper_usage.py` at the repo root.
- `check_network_access()`: raises `NetworkAccessError` with Claude Desktop
  egress instructions when `api.spotify.com` cannot be resolved.

`spotify-api/scripts/export_data.py` exports JSON snapshots (user profile,
playlists, top artists, top tracks) for static apps that should not call the
API at runtime:

```bash
python spotify-api/scripts/export_data.py
```

## Scopes

The client requests, through `get_refresh_token.py`, the scopes its features
need. The working set:

```
playlist-read-private playlist-read-collaborative
playlist-modify-public playlist-modify-private
user-library-read user-library-modify
user-read-private user-top-read
user-read-playback-state user-modify-playback-state
user-read-currently-playing
ugc-image-upload
```

Notes:

- `ugc-image-upload` is required only for uploading playlist cover art.
- `user-read-email` is still in the token helper's list, but the Feb 2026 API
  no longer returns the user's email address, so the scope buys nothing.
- Authorization code flow is the right choice for this client. PKCE suits
  public clients that cannot hold a secret. The implicit grant flow is gone
  and client credentials no longer serve metadata endpoints.

## YouTube side

The `youtube-api` skill has its own client (`youtube-api/scripts/youtube_client.py`)
with `search_videos`, `get_video`, `get_playlist_items`, `create_playlist`,
and `add_to_playlist`. Its SKILL.md documents auth and quota. The
cross-platform matcher is `tools/mirror_playlist.py`; see the root README.
