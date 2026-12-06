"""
Cross-platform playlist mirroring: match a playlist's items on the
other platform (Spotify <-> YouTube) and report what matched.

The tool never guesses. Each source item ends up in exactly one state:

- matched:   one candidate scored at or above MATCH_THRESHOLD and
             clearly ahead of the runner-up; the chosen id/uri is in
             the report.
- ambiguous: two or more candidates scored above the threshold and
             too close to call; all of them are listed for a human.
- unmatched: nothing scored above the threshold; the best near-misses
             are listed so the miss is auditable.

Matching: titles are normalized (lowercased, punctuation dropped,
"(Official Video)" / "[Remastered 2011]" style suffixes removed,
"feat. ..." credits stripped) and scored by token overlap:
score = 0.7 * title-token containment + 0.3 * artist-token containment.

Usage:

  Offline (no credentials, no network):
    python mirror_playlist.py --from-file tracks.json candidates.json \
        [--out report.json]

    tracks.json:     [{"title": "...", "artist": "..."}, ...]
                     ("artist" optional; for YouTube sources the title
                     is the video title)
    candidates.json: a list parallel to tracks.json; element i is the
                     list of candidates for track i:
                     [{"id": "...", "title": "...",
                       "artist": "...", "uri": "..."}, ...]
                     ("artist" and "uri" optional; for YouTube
                     candidates "artist" is the channel title)

  Live (searches the target platform per track; search is the quota
  cost on YouTube, 100 units per track):
    python mirror_playlist.py --direction spotify-to-youtube \
        --source-file tracks.json [--out report.json]
    python mirror_playlist.py --direction youtube-to-spotify \
        --source-file tracks.json [--out report.json]

  Without --out, the JSON report goes to stdout after a short summary
  on stderr. The summary also prints either way.

Platform access goes through the two small adapter functions below
(youtube_search, spotify_search) so tests can stub them.
"""

import argparse
import json
import re
import sys
from pathlib import Path

MATCH_THRESHOLD = 0.8     # minimum score to call anything a match
AMBIGUITY_MARGIN = 0.05   # top-two gap below which a match is ambiguous
NEAR_MISS_LIMIT = 3

# Words that mark a removable suffix segment: "(Official Video)",
# "[Remastered 2011]", "- Live at Wembley", and so on.
_SUFFIX_WORDS = {
    "official", "video", "audio", "lyric", "lyrics", "remaster",
    "remastered", "live", "hd", "hq", "mv", "visualizer", "explicit",
    "clean", "version", "edit", "mono", "stereo",
}

_PAREN_RE = re.compile(r"[\(\[][^\)\]]*[\)\]]")
_FEAT_RE = re.compile(r"\b(?:feat\.?|ft\.?|featuring)\b.*$", re.IGNORECASE)
_NONWORD_RE = re.compile(r"[^a-z0-9 ]+")


def normalize_title(title: str) -> str:
    """Reduce a track or video title to comparable lowercase tokens."""
    text = (title or "").lower()
    # Drop bracketed segments wholesale: "(Official Video)", "[HD]".
    text = _PAREN_RE.sub(" ", text)
    # Drop a trailing "- ..." suffix when it is packaging, not title:
    # "Imagine - Remastered 2010" -> "imagine"; keep "Well - Known".
    if " - " in text:
        head, _, tail = text.partition(" - ")
        tail_words = set(_NONWORD_RE.sub(" ", tail).split())
        if tail_words & _SUFFIX_WORDS or any(
                w.isdigit() for w in tail_words):
            text = head
    # Strip featured-artist credits wherever they appear.
    text = _FEAT_RE.sub(" ", text)
    text = _NONWORD_RE.sub(" ", text)
    return " ".join(text.split())


def _tokens(text: str) -> set:
    return set(normalize_title(text).split())


def _containment(needle: set, haystack: set) -> float:
    if not needle:
        return 1.0
    return len(needle & haystack) / len(needle)


def score_candidate(source: dict, candidate: dict) -> float:
    """Score one candidate against a source item, 0.0 to 1.0."""
    src_title = _tokens(source.get("title", ""))
    src_artist = _tokens(source.get("artist", ""))
    cand_tokens = _tokens(candidate.get("title", "")) | \
        _tokens(candidate.get("artist", ""))
    title_score = _containment(src_title, cand_tokens)
    artist_score = _containment(src_artist, cand_tokens) \
        if src_artist else title_score
    return round(0.7 * title_score + 0.3 * artist_score, 4)


def match_track(source: dict, candidates: list) -> dict:
    """Match one source item against its candidate list."""
    scored = sorted(
        ({"candidate": c, "score": score_candidate(source, c)}
         for c in candidates),
        key=lambda s: -s["score"])
    result = {"source": source, "status": "unmatched", "match": None,
              "near_misses": [
                  {"id": s["candidate"].get("id"),
                   "title": s["candidate"].get("title"),
                   "score": s["score"]}
                  for s in scored[:NEAR_MISS_LIMIT] if s["score"] > 0]}
    if not scored or scored[0]["score"] < MATCH_THRESHOLD:
        return result
    top = scored[0]
    close = [s for s in scored[1:]
             if s["score"] >= MATCH_THRESHOLD
             and top["score"] - s["score"] <= AMBIGUITY_MARGIN]
    if close:
        result["status"] = "ambiguous"
        result["candidates"] = [
            {"id": s["candidate"].get("id"),
             "uri": s["candidate"].get("uri"),
             "title": s["candidate"].get("title"),
             "score": s["score"]} for s in [top] + close]
        return result
    c = top["candidate"]
    result["status"] = "matched"
    result["match"] = {"id": c.get("id"), "uri": c.get("uri"),
                        "title": c.get("title"), "score": top["score"]}
    return result


def build_report(source_items: list, candidates_per_item: list,
                 direction: str) -> dict:
    """Match every source item and assemble the full report dict."""
    results = [match_track(src, cands) for src, cands
               in zip(source_items, candidates_per_item)]
    counts = {"matched": 0, "ambiguous": 0, "unmatched": 0}
    for r in results:
        counts[r["status"]] += 1
    return {"direction": direction, "total": len(results),
            "counts": counts, "results": results}


def summarize(report: dict) -> str:
    """One-screen readable summary of a report."""
    lines = [f"Mirror report ({report['direction']}): "
             f"{report['counts']['matched']} matched, "
             f"{report['counts']['ambiguous']} ambiguous, "
             f"{report['counts']['unmatched']} unmatched "
             f"of {report['total']}."]
    for r in report["results"]:
        src = r["source"]
        label = src.get("title", "?")
        if src.get("artist"):
            label += f" - {src['artist']}"
        if r["status"] == "matched":
            lines.append(f"  OK        {label} -> "
                         f"{r['match']['title']} "
                         f"(score {r['match']['score']})")
        elif r["status"] == "ambiguous":
            lines.append(f"  AMBIGUOUS {label} "
                         f"({len(r['candidates'])} close candidates)")
        else:
            lines.append(f"  UNMATCHED {label}")
    return "\n".join(lines)


# -- platform adapters (stub these in tests) ---------------------------

def youtube_search(query: str, max_results: int = 5) -> list:
    """Search YouTube via the youtube-api skill client.

    Returns candidates in the shared shape {id, title, artist, uri}.
    Raises RuntimeError with setup guidance when the API key is unset.
    """
    scripts = Path(__file__).resolve().parent.parent / "youtube-api" / "scripts"
    sys.path.insert(0, str(scripts))
    from youtube_client import create_client_from_env, MissingCredentialsError
    client = create_client_from_env()
    try:
        results = client.search_videos(query, max_results=max_results)
    except MissingCredentialsError as e:
        raise RuntimeError(str(e)) from e
    return [{"id": r["video_id"], "title": r["title"],
             "artist": r["channel_title"],
             "uri": f"https://www.youtube.com/watch?v={r['video_id']}"}
            for r in results]


def spotify_search(query: str, max_results: int = 5) -> list:
    """Search Spotify via the spotify-api skill client.

    Returns candidates in the shared shape {id, title, artist, uri}.
    Raises RuntimeError with setup guidance when credentials are unset.
    """
    scripts = Path(__file__).resolve().parent.parent / "spotify-api" / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        from spotify_client import create_client_from_env
        client = create_client_from_env()
    except Exception as e:
        raise RuntimeError(
            "Spotify search unavailable (credentials missing?). Set "
            "SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET, or use "
            f"--from-file mode. Detail: {e}") from e
    tracks = client.search_tracks(query, limit=max_results)
    return [{"id": t.get("id"), "title": t.get("name", ""),
             "artist": ", ".join(a.get("name", "")
                                  for a in t.get("artists", [])),
             "uri": t.get("uri")} for t in tracks]


_ADAPTERS = {"youtube": youtube_search, "spotify": spotify_search}


def search_candidates(source_items: list, target: str) -> list:
    """Run the target platform's search once per source item."""
    search = _ADAPTERS[target]
    per_item = []
    for item in source_items:
        query = " ".join(p for p in (item.get("artist", ""),
                                     item.get("title", "")) if p).strip()
        per_item.append(search(query))
    return per_item


# -- CLI -----------------------------------------------------------------

def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Mirror a playlist across Spotify and YouTube "
                    "with a match report.")
    parser.add_argument("--from-file", nargs=2,
                        metavar=("TRACKS", "CANDIDATES"),
                        help="offline mode: source tracks JSON and a "
                             "parallel candidates JSON; no credentials")
    parser.add_argument("--direction",
                        choices=["spotify-to-youtube", "youtube-to-spotify"],
                        help="live mode direction")
    parser.add_argument("--source-file",
                        help="live mode: source tracks JSON")
    parser.add_argument("--out", help="write the JSON report here")
    args = parser.parse_args(argv)

    if args.from_file:
        source_items = _load_json(args.from_file[0])
        candidates = _load_json(args.from_file[1])
        if len(candidates) != len(source_items):
            parser.error("candidates file must be a list parallel to "
                         "the tracks file (one candidate list per track)")
        direction = "offline"
    elif args.direction and args.source_file:
        source_items = _load_json(args.source_file)
        target = args.direction.split("-to-")[1]
        direction = args.direction
        try:
            candidates = search_candidates(source_items, target)
        except RuntimeError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
    else:
        parser.error("give either --from-file TRACKS CANDIDATES or "
                     "--direction plus --source-file")

    report = build_report(source_items, candidates, direction)
    print(summarize(report), file=sys.stderr)
    payload = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
