"""
Tests for mirror_playlist.py. Fully offline: no network, no
credentials, platform adapters are never called (the offline report
mode is exercised end to end on a small fixture).

Run: python3 -m unittest test_mirror -v
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import mirror_playlist as mp


class NormalizeTests(unittest.TestCase):
    def test_strips_official_video_suffix(self):
        self.assertEqual(
            mp.normalize_title("Blue Suede Shoes (Official Video)"),
            "blue suede shoes")

    def test_strips_bracketed_remaster(self):
        self.assertEqual(mp.normalize_title("Imagine [Remastered 2011]"),
                         "imagine")

    def test_strips_dash_remaster_suffix(self):
        self.assertEqual(mp.normalize_title("Imagine - Remastered 2010"),
                         "imagine")

    def test_keeps_dash_when_suffix_is_title(self):
        self.assertEqual(mp.normalize_title("Well - Known"),
                         "well known")

    def test_strips_featuring_credit(self):
        self.assertEqual(mp.normalize_title("Uptown Funk feat. Bruno Mars"),
                         "uptown funk")
        self.assertEqual(mp.normalize_title("Song (feat. Someone)"),
                         "song")

    def test_lowercase_and_punctuation(self):
        self.assertEqual(mp.normalize_title("Don't Stop Me Now!"),
                         "don t stop me now")


class ScoreTests(unittest.TestCase):
    def test_exact_match_scores_one(self):
        src = {"title": "Blue Suede Shoes", "artist": "Carl Perkins"}
        cand = {"id": "v1", "title": "Carl Perkins - Blue Suede Shoes",
                "artist": "CarlPerkinsVEVO"}
        self.assertEqual(mp.score_candidate(src, cand), 1.0)

    def test_featuring_artist_variant_matches(self):
        src = {"title": "Uptown Funk",
               "artist": "Mark Ronson feat. Bruno Mars"}
        cand = {"id": "v2",
                "title": "Mark Ronson - Uptown Funk (Official Video) "
                         "ft. Bruno Mars",
                "artist": "MarkRonsonVEVO"}
        result = mp.match_track(src, [cand])
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["match"]["id"], "v2")

    def test_remaster_suffix_matches(self):
        src = {"title": "Imagine", "artist": "John Lennon"}
        cand = {"id": "v3", "title": "John Lennon - Imagine "
                                    "(Remastered 2010)",
                "artist": "John Lennon"}
        self.assertEqual(mp.match_track(src, [cand])["status"], "matched")

    def test_clear_non_match_below_threshold(self):
        # Same word in the title, different song and artist entirely.
        src = {"title": "Imagine", "artist": "John Lennon"}
        cand = {"id": "v4", "title": "Believer", "artist": "Imagine Dragons"}
        self.assertLess(mp.score_candidate(src, cand), mp.MATCH_THRESHOLD)
        result = mp.match_track(src, [cand])
        self.assertEqual(result["status"], "unmatched")
        self.assertIsNone(result["match"])

    def test_two_equal_candidates_are_ambiguous(self):
        src = {"title": "Imagine", "artist": "John Lennon"}
        cands = [{"id": "a", "title": "John Lennon - Imagine",
                  "artist": "John Lennon"},
                 {"id": "b", "title": "John Lennon - Imagine",
                  "artist": "John Lennon"}]
        result = mp.match_track(src, cands)
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(len(result["candidates"]), 2)


FIXTURE_TRACKS = [
    {"title": "Blue Suede Shoes", "artist": "Carl Perkins"},
    {"title": "Imagine", "artist": "John Lennon"},
    {"title": "Obscure Song Nobody Uploaded", "artist": "Ghost Band"},
]
FIXTURE_CANDIDATES = [
    [{"id": "v1", "title": "Carl Perkins - Blue Suede Shoes",
      "artist": "CarlPerkinsVEVO",
      "uri": "https://www.youtube.com/watch?v=v1"}],
    [{"id": "v2", "title": "John Lennon - Imagine (Remastered 2010)",
      "artist": "John Lennon",
      "uri": "https://www.youtube.com/watch?v=v2"}],
    [{"id": "v9", "title": "Something Else Entirely",
      "artist": "Other Band",
      "uri": "https://www.youtube.com/watch?v=v9"}],
]


class OfflineReportTests(unittest.TestCase):
    def test_build_report_counts(self):
        report = mp.build_report(FIXTURE_TRACKS, FIXTURE_CANDIDATES,
                                 "offline")
        self.assertEqual(report["counts"],
                         {"matched": 2, "ambiguous": 0, "unmatched": 1})
        self.assertEqual(report["results"][0]["match"]["id"], "v1")
        self.assertEqual(report["results"][2]["status"], "unmatched")

    def test_cli_from_file_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracks = Path(tmp) / "tracks.json"
            cands = Path(tmp) / "candidates.json"
            out = Path(tmp) / "report.json"
            tracks.write_text(json.dumps(FIXTURE_TRACKS))
            cands.write_text(json.dumps(FIXTURE_CANDIDATES))
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).parent /
                                     "mirror_playlist.py"),
                 "--from-file", str(tracks), str(cands),
                 "--out", str(out)],
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(out.read_text())
            self.assertEqual(report["total"], 3)
            self.assertEqual(report["counts"]["matched"], 2)
            self.assertIn("2 matched", proc.stderr)

    def test_cli_rejects_misaligned_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracks = Path(tmp) / "tracks.json"
            cands = Path(tmp) / "candidates.json"
            tracks.write_text(json.dumps(FIXTURE_TRACKS))
            cands.write_text(json.dumps([[]]))  # 1 list for 3 tracks
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).parent /
                                     "mirror_playlist.py"),
                 "--from-file", str(tracks), str(cands)],
                capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
