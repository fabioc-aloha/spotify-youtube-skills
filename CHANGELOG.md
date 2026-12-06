# Changelog

All notable changes to the Spotify Skills project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

- Live smoke tests against real Spotify and YouTube accounts
- Optional mirror-to-playlist step from a reviewed mirror report
- Extended playlist analytics in the export tool

## [1.0.0] - 2026-12-06

First stable release. The Spotify client was migrated to Spotify's
February 2026 Web API, a YouTube skill was added, and the documentation
was consolidated.

### Spotify API migration (February 2026 changes)

Development Mode apps were migrated by Spotify on March 9, 2026. The
client now follows the current API:

#### Changed

- **Playlist creation** moved from `POST /users/{user_id}/playlists` to
  `POST /me/playlists`
- **Playlist contents** moved from `/playlists/{id}/tracks` to
  `/playlists/{id}/items`; playlist objects expose `items` (with each
  entry's track under the `item` key) instead of `tracks`
- **Library writes** moved from `PUT`/`DELETE /me/tracks` and
  `GET /me/tracks/contains` to `PUT`/`DELETE /me/library` and
  `GET /me/library/contains` (bodies take Spotify URIs). The saved-tracks
  read, `GET /me/tracks`, is unchanged
- **Search** clamped to the new limits: maximum 10 results per call
  (was 50), default 5 (was 20)
- **Playlist deletion**: there is no delete endpoint. `unfollow_playlist`
  (via `DELETE /me/library`) is the operation; `delete_playlist` remains
  as an alias

#### Removed (endpoints Spotify removed, no replacement)

- Recommendations (`GET /recommendations`) and genre seeds
- Artist top tracks (`GET /artists/{id}/top-tracks`)
- Related artists (`GET /artists/{id}/related-artists`)
- Audio features (`GET /audio-features/{id}`), so tempo/BPM filtering is
  no longer possible
- Batch track fetch (`GET /tracks`); `get_tracks` now loops single fetches
- Other-user profiles (`GET /users/{user_id}`); only `GET /me` remains

#### Reworked

- `PlaylistCreator.create_from_artist` finds tracks with the `artist:`
  search filter instead of the removed top-tracks endpoint
- `PlaylistCreator.create_from_recommendations` is now a search-based
  approximation: seeds are artist names, track names, and genre or mood
  keywords (not Spotify IDs), results are merged and deduplicated. It is
  not Spotify's recommendation engine
- Response fields Spotify dropped are no longer read or exported:
  `popularity`, artist and user `followers`, `available_markets`, album
  `label`, and user `email`, `product`, `country`
- Requirements note: Development Mode apps now require the app owner to
  hold Spotify Premium

### Added

- **YouTube skill** (`youtube-api/`): search, video and playlist reads via
  API key; playlist creation and item adds via OAuth 2.0; quota discipline
  documented (10,000 units/day default, search costs 100)
- **Mirror tool** (`tools/mirror_playlist.py`): matches a playlist between
  Spotify and YouTube and reports matched, ambiguous, and unmatched items.
  Report-only; it does not create the target playlist
- Mocked test suites for the migrated client, the YouTube client, and the
  mirror tool (45 tests, no credentials or network needed)

### Documentation

- Consolidated to one getting-started guide, `docs/spotify-api-reference.md`,
  `docs/skill-authoring.md` (condensed from the old Guide folder), and the
  in-skill references. Removed the Guide folder, USER_GUIDE.md, the two
  platform documentation files, and spotify-api/ADVANCED_USAGE.md; their
  still-accurate content was folded into the files above
- `spotify-api/SKILL.md` capability list now matches the migrated client
  exactly; the cover art section no longer claims image generation is
  something the host cannot do
- Moved the legacy ChatGPT variant from `CustomGPT/` to
  `extras/customgpt/`, marked as reference-only
- Removed 0.9-era process files (session notes, verification summary,
  pre-release checklist, old release notes, and two superseded copies of
  the cover art guide)

### Security

- One removed process file contained live example credentials in
  plaintext. Rotate any Spotify app credentials that were ever committed
  to a repository, and keep credentials in `.env` files only

## [0.9.1] - 2025-10-22

### 🔧 Documentation Improvements

#### Restructured COVER_ART_LLM_GUIDE.md
- **Reduced file size** from 1,129 to 653 lines (55% reduction)
- **Fixed confusing numbering** - Changed nested numbering (1.6, 5.11) to clean sequential (1→2→3→4→5)
- **Eliminated duplicates** - Removed all duplicate sections (vague requests, typography, colors)
- **Examples first** - Moved complete workflow examples to top for better LLM pattern matching
- **Single primary method** - Unified content-driven approach with template fallback only when needed
- **Consistent terminology** - Standardized parameter names (gradient_start, gradient_end, text_color)
- **Added decision tree** - Clear flowchart showing when to use which approach
- **Enhanced troubleshooting** - Added common issues and solutions section

#### API Documentation Fixes
- Fixed `get_artist_top_tracks()` signature in USER_GUIDE.md (removed invalid limit parameter)
- Updated spotify_client.py to match official Spotify API (limit parameter removed)
- Added pagination examples for listing all playlists (not just first 50)

#### Other Documentation Updates
- Updated CHANGELOG.md and FUTURE_ROADMAP.md to reference "design patterns" instead of "animations"
- Fixed emoji rendering issues in SKILL.md

### 📦 Package
- Repackaged skill with improved documentation (49KB)

---

## [0.9.0] - 2025-10-22

### 🎉 Initial Public Release

First public release of the Spotify Skills development toolkit!

### ✨ Features

#### Spotify API Skill
- **🎨 Cover Art Generation** - Generate custom playlist cover art (SVG → PNG conversion)
  - 20+ mood themes (summer, chill, energetic, romantic, nostalgic, etc.)
  - 15+ genre color schemes (rock, jazz, electronic, blues, indie, etc.)
  - 10 artist-specific palettes (Beatles, Queen, Pink Floyd, Nirvana, etc.)
  - Automatic text wrapping for long playlist titles
  - Large typography (60-96px) optimized for thumbnail readability
  - WCAG 2.1 accessibility compliance with high contrast ratios
  - Comprehensive LLM execution guide for AI-powered generation
- **🎵 Intelligent Playlist Creation** - 5 different creation strategies
  - By artist/band name
  - By theme/mood keywords
  - By lyrical content
  - From specific song lists
  - From AI recommendations
- **📡 Complete Spotify API Coverage** - 40+ methods
  - OAuth 2.0 with automatic token refresh
  - Playlist management (CRUD operations)
  - Search & discovery
  - Playback control
  - User library access
- **🔒 Security Best Practices**
  - Environment variable management
  - OAuth 2.0 authorization code flow
  - Automatic credential validation
  - Network access detection and guidance

#### Development Tools
- **🚀 init_skill.py** - Create new skills from template
- **✅ validate_skill.py** - Validate skill structure and content
- **📦 package_skill.py** - Package skills for distribution

#### Documentation & Learning
- **📚 Complete Guides**
  - Getting Started (5-step setup)
  - Complete User Guide with examples
  - Skill Creation Guide (comprehensive tutorial)
  - Interactive Skill Creation Workbook
  - Advanced Skill Examples (5 patterns)
- **📋 Official Specifications**
  - Agent Skills Spec v1.0
  - Cover Art LLM Execution Guide
- **🎨 6 Curated Examples**
  - Pattern comparison and selection guide
  - Detailed analysis of each pattern
  - From minimal to advanced complexity

### 📖 Documentation
- Comprehensive README with banners and badges
- Step-by-step getting started guide
- Complete user guide (1000+ lines)
- API reference documentation
- Authentication guide with OAuth setup
- Cover art troubleshooting guide
- Contributing guidelines
- Issue templates (bug reports, feature requests)

### 🛠️ Infrastructure
- Apache 2.0 License
- GitHub Discussions enabled
- Issue templates configured
- Comprehensive .gitignore
- Python package requirements

### 🎯 Repository Setup
- 12 relevant topics for discoverability
- Public visibility
- Wiki enabled
- Issues enabled with templates
- Discussions enabled

### 📦 Distribution
- Production-ready packaged skill (spotify-api.skill)
- Clean 50KB package with all essentials
- No test files or credentials in distribution

### 🙏 Acknowledgments
- Anthropic PBC for Agent Skills system and examples
- Spotify for comprehensive Web API
- Claude AI platform

---

[1.0.0]: https://github.com/fabioc-aloha/spotify-youtube-skills/releases/tag/v1.0.0
[0.9.0]: https://github.com/fabioc-aloha/spotify-skill/releases/tag/v0.9.0
