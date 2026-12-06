<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset=".github/banner-light.svg">
  <img alt="Spotify and YouTube Skills for Claude Banner" src=".github/banner-dark.svg" width="800">
</picture>

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Release](https://img.shields.io/badge/release-v1.0.0-brightgreen.svg)](https://github.com/fabioc-aloha/spotify-youtube-skills/releases/tag/v1.0.0)

</div>

# Spotify + YouTube Skills for Claude

Two Claude skills for music work, plus a tool that copies playlists between
the platforms:

- **`spotify-api/`** - A Spotify skill: create and manage playlists, search,
  save tracks to the library, control playback, and generate playlist cover
  art. Updated for Spotify's February 2026 API changes.
- **`youtube-api/`** - A YouTube skill: search videos, read video and
  playlist details, and (with OAuth) create playlists and add videos, using
  the YouTube Data API v3.
- **`tools/mirror_playlist.py`** - Matches a Spotify playlist's tracks to
  YouTube videos, or the reverse, and reports each item as matched,
  ambiguous, or unmatched. It never guesses below its match threshold.

## Requirements

**Spotify**

- A Spotify app in Development Mode. Since February 2026, the app owner must
  hold Spotify Premium, playlist contents live under `/playlists/{id}/items`,
  library writes go through `/me/library`, and search returns at most 10
  results per call. This client follows those rules.
- Credentials: app client ID and secret, plus a refresh token from a
  one-time OAuth consent (`get_refresh_token.py` at the repo root).
- Spotify removed its recommendations, genre seeds, related artists, artist
  top tracks, and audio features endpoints. Neither skill offers them;
  discovery here is search-based.

**YouTube**

- Reads need an API key. Writes (create playlist, add videos) need OAuth 2.0
  credentials and a refresh token. An API key cannot write.
- Quota: the default budget is 10,000 units per day. Search costs 100 units
  per call, most reads cost 1, playlist inserts cost 50. A 100-track mirror
  costs roughly a full day of quota in search alone.

**Host**

- Python 3.8+, and network egress to `api.spotify.com` and
  `www.googleapis.com` (in Claude Desktop: Settings, Developer, Allow
  network egress).

## Quick start

```bash
# Spotify skill
pip install -r spotify-api/requirements.txt
cp spotify-api/.env.example spotify-api/.env   # add client ID and secret
python get_refresh_token.py                    # one-time OAuth, prints a refresh token
# add SPOTIFY_REFRESH_TOKEN to spotify-api/.env, then:
python spotify-api/scripts/test_credentials.py

# YouTube skill
pip install -r youtube-api/requirements.txt
cp youtube-api/.env.example youtube-api/.env   # add API key; OAuth values only for writes
```

Then load either skill folder in your Agent Skills host and ask in plain
language ("make a playlist of Radiohead songs", "find the video for this
track"). Full setup walkthrough: [GETTING_STARTED.md](GETTING_STARTED.md).

Mirror a playlist, fully offline (source tracks plus pre-fetched
candidates, no credentials):

```bash
python tools/mirror_playlist.py --from-file tracks.json candidates.json --out report.json
```

## What changed in 1.0

- **Spotify client migrated to the February 2026 API.** Playlist creation
  moved to `POST /me/playlists`, playlist contents to `/items`, library
  writes to `/me/library`, search clamped to the new 10-result cap.
  Methods for removed endpoints (recommendations, genre seeds, related
  artists, top tracks, audio features, batch track fetch, other-user
  profiles) are gone; the playlist flows that used them are now
  search-based. Response fields Spotify dropped (popularity, follower
  counts, available markets, user email) are no longer read.
- **YouTube skill added**, with the API key / OAuth split and quota
  discipline documented in its SKILL.md.
- **Mirror tool added** (`tools/mirror_playlist.py`), report-only by design:
  acting on ambiguous matches stays a human decision.
- **Documentation consolidated.** One getting-started guide, one Spotify
  reference in `docs/`, one skill-authoring guide, and endpoint detail in
  `spotify-api/references/`. The old guide folder, the duplicate platform
  documentation, and the process files from the 0.9 era are gone. The
  ChatGPT variant moved to `extras/customgpt/` as a legacy reference.

## Documentation

| Document | What it covers |
| --- | --- |
| [GETTING_STARTED.md](GETTING_STARTED.md) | Setup for both skills, troubleshooting |
| [spotify-api/SKILL.md](spotify-api/SKILL.md) | Spotify workflows, cover art |
| [youtube-api/SKILL.md](youtube-api/SKILL.md) | YouTube workflows, auth, quota |
| [docs/spotify-api-reference.md](docs/spotify-api-reference.md) | Client method map, removed endpoints, scopes, wrapper and export |
| [spotify-api/references/api_reference.md](spotify-api/references/api_reference.md) | Endpoint reference as of Feb 2026 |
| [spotify-api/references/authentication_guide.md](spotify-api/references/authentication_guide.md) | Spotify OAuth walkthrough |
| [spotify-api/references/COVER_ART_LLM_GUIDE.md](spotify-api/references/COVER_ART_LLM_GUIDE.md) | Cover art execution guide (read before generating art) |
| [docs/skill-authoring.md](docs/skill-authoring.md) | How to write your own skill, condensed |
| [docs/agent-skills-spec.md](docs/agent-skills-spec.md) | Agent Skills specification |
| [examples/](examples/) | Pattern write-ups for common skill shapes |
| [tools/README.md](tools/README.md) | Skill development tools |
| [CHANGELOG.md](CHANGELOG.md) | Release history |

## Development tools

```bash
python tools/init_skill.py my-new-skill --path ./   # scaffold a skill
python tools/validate_skill.py ./spotify-api        # check structure and frontmatter
python tools/package_skill.py ./spotify-api ./dist  # build a distributable package
```

Tests (no credentials or network needed):

```bash
python -m unittest discover -s spotify-api/scripts -p "test_*.py"
python -m unittest discover -s youtube-api/scripts -p "test_*.py"
python -m unittest discover -s tools -p "test_*.py"
```

## Roadmap

Carried forward from the old roadmap, trimmed to what still makes sense
after the 1.0 migration:

- Live smoke test of both clients against real accounts (the 1.0 test
  suites are fully mocked)
- Optional mirror-to-playlist step: create the target playlist from a
  reviewed mirror report
- Extended playlist analytics in the export tool
- CI running the three test suites on push
- More example skills alongside the two production ones

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and feature requests
use the templates in `.github/ISSUE_TEMPLATE/`.

## License

Apache License 2.0. See [LICENSE](LICENSE). The development tools and the
Agent Skills specification derive from Anthropic's open-source skills
repository, also Apache 2.0.
