# Spotify Web API Reference

Endpoint reference for the endpoints this skill uses, as of the February 2026
Web API changes for Development Mode apps. For the client method map, see
`docs/spotify-api-reference.md` in the repo root.

## Table of Contents

1. [Rate Limiting](#rate-limiting)
2. [Authentication](#authentication)
3. [Response Format](#response-format)
4. [Common Endpoints](#common-endpoints)
5. [Removed Endpoints](#removed-endpoints)
6. [Error Handling](#error-handling)
7. [Data Types](#data-types)

## Rate Limiting

Spotify enforces rate limiting on a rolling window per app.

- **Response Code**: `429 Too Many Requests`
- **Header**: `Retry-After` indicates seconds to wait before retrying

**Best Practices:**

- Implement exponential backoff for retries
- Cache responses when appropriate
- Use offset/pagination for large result sets
- Prefer several focused searches over repeated broad ones (search results
  are capped at 10 per call since Feb 2026)

## Authentication

### OAuth 2.0 Authorization Code Flow

Spotify uses OAuth 2.0 for user authentication and authorization.

**Endpoints:**

- Authorization: `https://accounts.spotify.com/authorize`
- Token: `https://accounts.spotify.com/api/token`

**Scopes this skill uses:**

```
playlist-read-private
playlist-read-collaborative
playlist-modify-public
playlist-modify-private
user-library-read
user-library-modify
user-read-private
user-top-read
user-read-currently-playing
user-modify-playback-state
user-read-playback-state
ugc-image-upload
```

**Token Expiration:**

- Access tokens expire in 3600 seconds (1 hour)
- Use the refresh token to obtain a new access token without user
  re-authentication
- Refresh tokens do not expire unless revoked; Development Mode apps have a
  180-day refresh token lifetime

Since Feb 2026, Development Mode apps require the app owner to hold a
Spotify Premium account, and the client credentials flow no longer serves
metadata endpoints.

## Response Format

### Standard Response Structure

```json
{
  "href": "https://api.spotify.com/v1/...",
  "items": [...],
  "limit": 20,
  "next": "https://api.spotify.com/v1/...?offset=20",
  "offset": 0,
  "previous": null,
  "total": 100
}
```

### Pagination

- Use `limit` and `offset` parameters to page
- `next` URL provides the next page, `previous` the prior page
- Most list endpoints allow up to 50 per page; search is the exception
  (max 10, see below)

Example:

```
GET /v1/me/playlists?limit=50&offset=0
GET /v1/me/playlists?limit=50&offset=50
```

## Common Endpoints

### Playlists

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/v1/me/playlists` | Get current user's playlists |
| POST | `/v1/me/playlists` | Create playlist for the current user |
| GET | `/v1/playlists/{playlist_id}` | Get playlist details |
| PUT | `/v1/playlists/{playlist_id}` | Update playlist details |
| GET | `/v1/playlists/{playlist_id}/items` | Get playlist items |
| POST | `/v1/playlists/{playlist_id}/items` | Add items to playlist |
| DELETE | `/v1/playlists/{playlist_id}/items` | Remove items from playlist |
| DELETE | `/v1/me/library` | Unfollow a playlist (body takes the playlist URI) |

**Notes:**

- Maximum 100 tracks per add/remove request
- Track order is preserved
- Creating and modifying requires the playlist-modify scopes
- There is no delete-playlist endpoint. Unfollowing is the equivalent
  operation for a playlist in the user's library
- Playlist contents (the `items` object) are returned only for playlists
  the user owns or collaborates on

### Search

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/v1/search` | Search across types |

**Query Parameters:**

- `q`: Search query
- `type`: `track`, `artist`, `album`, `playlist` (comma-separated)
- `limit`: 1-10 (default 5). February 2026 cut the maximum from 50 to 10
- `offset`: For pagination

**Search Query Syntax:**

```
# Basic search
q=The Beatles

# By field
q=artist:The Beatles
q=track:Yesterday
q=album:Abbey Road
q=year:1965
q=genre:rock

# Combined
q=artist:The Beatles track:Yesterday
q=genre:rock year:1970-1979

# Exclude
q=artist:The Beatles -live
```

Field filters: `artist:`, `album:`, `track:`, `genre:`, `year:`, `tag:new`,
`tag:hipster`, `isrc:`, `upc:`. Spaces mean AND; `OR` and `-` (NOT) also work.

### Artists

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/v1/artists/{artist_id}` | Get artist details |
| GET | `/v1/artists/{artist_id}/albums` | Get artist albums |

### Tracks and Albums

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/v1/tracks/{track_id}` | Get one track |
| GET | `/v1/albums/{album_id}` | Get album details |
| GET | `/v1/albums/{album_id}/tracks` | Get album tracks |

### User and Library

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/v1/me` | Get current user profile |
| GET | `/v1/me/top/{type}` | Get user's top tracks or artists |
| GET | `/v1/me/tracks` | Get user's saved tracks |
| PUT | `/v1/me/library` | Save items (body takes Spotify URIs) |
| DELETE | `/v1/me/library` | Remove saved items or unfollow |
| GET | `/v1/me/library/contains` | Check whether items are saved |

**Time Ranges for top items:**

- `short_term`: approximately the last 4 weeks
- `medium_term`: approximately the last 6 months (default)
- `long_term`: several years of listening

### Playback

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/v1/me/player` | Get playback state |
| GET | `/v1/me/player/currently-playing` | Get currently playing |
| GET | `/v1/me/player/devices` | Get available devices |
| PUT | `/v1/me/player/play` | Start/resume playback |
| PUT | `/v1/me/player/pause` | Pause playback |
| POST | `/v1/me/player/next` | Skip to next |
| POST | `/v1/me/player/previous` | Previous track |
| PUT | `/v1/me/player/seek` | Seek to position |
| PUT | `/v1/me/player/repeat` | Set repeat mode |
| PUT | `/v1/me/player/shuffle` | Enable/disable shuffle |
| PUT | `/v1/me/player/volume` | Set volume |

**Playback Context Types:**

- `spotify:playlist:{playlist_id}`
- `spotify:album:{album_id}`
- `spotify:artist:{artist_id}`

## Removed Endpoints

Removed by Spotify in the November 2024 round and the February 2026
changes, with no replacement. Older documentation that lists them is out
of date.

| Endpoint | Removed |
| --- | --- |
| GET `/v1/recommendations` | Nov 2024 round |
| GET `/v1/recommendations/available-genre-seeds` | Nov 2024 round |
| GET `/v1/artists/{id}/related-artists` | Nov 2024 round |
| GET `/v1/audio-features/{track_id}` | Nov 2024 round |
| GET `/v1/artists/{id}/top-tracks` | Feb 2026 |
| GET `/v1/tracks` (batch) | Feb 2026 |
| GET `/v1/users/{user_id}` | Feb 2026 |
| POST `/v1/users/{user_id}/playlists` | Feb 2026, use POST `/v1/me/playlists` |
| `/v1/playlists/{id}/tracks` (all methods) | Feb 2026, renamed to `/items` |
| PUT/DELETE `/v1/me/tracks`, GET `/v1/me/tracks/contains` | Feb 2026, moved to `/v1/me/library` |

Response fields removed in the same changes: `popularity` on tracks,
albums, and artists; `followers` on artists and users; `available_markets`;
album `label`; track `linked_from`; and `email`, `product`, `country`, and
`explicit_content` on the user object.

## Error Handling

### HTTP Status Codes

| Code | Meaning | Action |
| --- | --- | --- |
| 200 | OK | Success |
| 201 | Created | Resource created |
| 204 | No Content | Success (no response body) |
| 400 | Bad Request | Invalid parameters |
| 401 | Unauthorized | Invalid/expired token |
| 403 | Forbidden | Insufficient permissions, or endpoint not available to the app |
| 404 | Not Found | Resource not found |
| 429 | Too Many Requests | Rate limited (see header) |
| 500 | Server Error | Spotify service error |

### Error Response Format

```json
{
  "error": {
    "status": 404,
    "message": "The requested resource was not found"
  }
}
```

### Retry Strategy

1. Always check the `Retry-After` header for 429 responses
2. Implement exponential backoff: wait 1s, 2s, 4s, 8s, etc.
3. Maximum 3-5 retries recommended
4. For 5xx errors, retry with backoff

## Data Types

### Track Object

```json
{
  "id": "11dFghVXANMlKmJXsNCQvb",
  "name": "Yellow",
  "artists": [{
    "id": "frXchxsSQrCQqf5K25zXiA",
    "name": "Coldplay"
  }],
  "album": {
    "id": "0VjIjW4GlUZAMYd2vXMwbU",
    "name": "Parachutes"
  },
  "duration_ms": 269373,
  "external_ids": {
    "isrc": "GBUM71000059",
    "ean": "5099749503584",
    "upc": "5099749503584"
  },
  "uri": "spotify:track:11dFghVXANMlKmJXsNCQvb"
}
```

### Playlist Object

```json
{
  "id": "37i9dQZF1DX",
  "name": "New Music Friday",
  "description": "Your weekly update of new tracks.",
  "public": true,
  "collaborative": false,
  "owner": {
    "id": "spotify",
    "display_name": "Spotify"
  },
  "items": {
    "total": 50,
    "href": "https://api.spotify.com/v1/playlists/37i9dQZF1DX/items"
  },
  "uri": "spotify:playlist:37i9dQZF1DX"
}
```

Playlist items wrap each entry: `items.items[]` entries carry the track
under the `item` key (renamed from `track` in Feb 2026).

### Artist Object

```json
{
  "id": "0TnOYISbd1XYRBk9FJ3x0V",
  "name": "Pitbull",
  "genres": ["reggaeton", "latin"],
  "images": [{
    "url": "https://i.scdn.co/...",
    "height": 640,
    "width": 640
  }],
  "uri": "spotify:artist:0TnOYISbd1XYRBk9FJ3x0V"
}
```

### User Object

```json
{
  "id": "thelinmichael",
  "display_name": "Lín",
  "images": [],
  "external_urls": {
    "spotify": "https://open.spotify.com/user/thelinmichael"
  },
  "uri": "spotify:user:thelinmichael"
}
```
