"""
Migration tests for the Feb 2026 Spotify Web API changes (2026-12-06).

No credentials or network needed: the client's _make_request is mocked
and each test asserts the exact HTTP method + endpoint a migrated
method issues, that removed methods are gone, that search limits clamp
to Spotify's new cap, and that get_tracks loops single-track fetches.

Run: python3 -m unittest test_migration -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from spotify_client import SpotifyClient
from playlist_creator import PlaylistCreator


class Recorder:
    """Fake _make_request that records calls and returns canned data."""

    def __init__(self, handler=None):
        self.calls = []
        self.handler = handler or (lambda method, endpoint, data, params: {})

    def __call__(self, method, endpoint, data=None, params=None, **kwargs):
        self.calls.append({
            "method": method,
            "endpoint": endpoint,
            "data": data,
            "params": params,
        })
        return self.handler(method, endpoint, data, params)

    @property
    def last(self):
        return self.calls[-1]


def make_client(handler=None):
    client = SpotifyClient("cid", "secret", access_token="token")
    recorder = Recorder(handler)
    client._make_request = recorder
    return client, recorder


class TestPlaylistEndpoints(unittest.TestCase):

    def test_create_playlist_posts_to_me_playlists(self):
        client, rec = make_client(lambda m, e, d, p: {"id": "pl1"})
        client.create_playlist("My Mix", description="d", public=False)
        self.assertEqual(rec.last["method"], "POST")
        self.assertEqual(rec.last["endpoint"], "me/playlists")
        self.assertEqual(rec.last["data"]["name"], "My Mix")
        # No user lookup call should happen anymore
        self.assertEqual(len(rec.calls), 1)

    def test_get_playlist_tracks_uses_items(self):
        client, rec = make_client(lambda m, e, d, p: {"items": [{"item": {"id": "t1"}}]})
        items = client.get_playlist_tracks("pl1")
        self.assertEqual(rec.last["method"], "GET")
        self.assertEqual(rec.last["endpoint"], "playlists/pl1/items")
        self.assertEqual(len(items), 1)

    def test_add_tracks_uses_items(self):
        client, rec = make_client()
        client.add_tracks_to_playlist("pl1", ["t1", "t2"])
        self.assertEqual(rec.last["method"], "POST")
        self.assertEqual(rec.last["endpoint"], "playlists/pl1/items")
        self.assertEqual(
            rec.last["data"]["uris"],
            ["spotify:track:t1", "spotify:track:t2"],
        )

    def test_remove_tracks_uses_items_body_param(self):
        client, rec = make_client()
        client.remove_tracks_from_playlist("pl1", ["t1"])
        self.assertEqual(rec.last["method"], "DELETE")
        self.assertEqual(rec.last["endpoint"], "playlists/pl1/items")
        self.assertEqual(
            rec.last["data"],
            {"items": [{"uri": "spotify:track:t1"}]},
        )


class TestLibraryEndpoints(unittest.TestCase):

    def test_save_tracks_puts_library_with_uris(self):
        client, rec = make_client()
        client.save_tracks(["t1", "t2"])
        self.assertEqual(rec.last["method"], "PUT")
        self.assertEqual(rec.last["endpoint"], "me/library")
        self.assertEqual(
            rec.last["data"],
            {"uris": ["spotify:track:t1", "spotify:track:t2"]},
        )

    def test_remove_saved_tracks_deletes_library(self):
        client, rec = make_client()
        client.remove_saved_tracks(["t1"])
        self.assertEqual(rec.last["method"], "DELETE")
        self.assertEqual(rec.last["endpoint"], "me/library")
        self.assertEqual(rec.last["data"], {"uris": ["spotify:track:t1"]})

    def test_check_saved_tracks_uses_library_contains(self):
        client, rec = make_client(lambda m, e, d, p: [True, False])
        result = client.check_saved_tracks(["t1", "t2"])
        self.assertEqual(rec.last["method"], "GET")
        self.assertEqual(rec.last["endpoint"], "me/library/contains")
        self.assertEqual(
            rec.last["params"], {"uris": "spotify:track:t1,spotify:track:t2"}
        )
        self.assertEqual(result, [True, False])

    def test_get_saved_tracks_read_unchanged(self):
        client, rec = make_client(lambda m, e, d, p: {"items": []})
        client.get_saved_tracks()
        self.assertEqual(rec.last["method"], "GET")
        self.assertEqual(rec.last["endpoint"], "me/tracks")


class TestUnfollowPlaylist(unittest.TestCase):

    def test_unfollow_uses_library_delete_with_playlist_uri(self):
        client, rec = make_client()
        client.unfollow_playlist("pl1")
        self.assertEqual(rec.last["method"], "DELETE")
        self.assertEqual(rec.last["endpoint"], "me/library")
        self.assertEqual(rec.last["data"], {"uris": ["spotify:playlist:pl1"]})

    def test_delete_playlist_is_alias(self):
        client, rec = make_client()
        client.delete_playlist("pl1")
        self.assertEqual(rec.last["method"], "DELETE")
        self.assertEqual(rec.last["endpoint"], "me/library")
        self.assertEqual(rec.last["data"], {"uris": ["spotify:playlist:pl1"]})


class TestRemovedMethods(unittest.TestCase):

    def test_removed_methods_no_longer_exist(self):
        for name in (
            "get_user",
            "get_recommendations",
            "get_available_genres",
            "get_related_artists",
            "get_track_audio_features",
            "get_artist_top_tracks",
        ):
            self.assertFalse(
                hasattr(SpotifyClient, name),
                f"{name} should have been removed",
            )


class TestSearchLimits(unittest.TestCase):

    def test_search_limit_clamps_at_10(self):
        client, rec = make_client(
            lambda m, e, d, p: {"tracks": {"items": []}}
        )
        client.search_tracks("q", limit=50)
        self.assertEqual(rec.last["params"]["limit"], 10)

    def test_search_limit_below_cap_passes_through(self):
        client, rec = make_client(
            lambda m, e, d, p: {"artists": {"items": []}}
        )
        client.search_artists("q", limit=3)
        self.assertEqual(rec.last["params"]["limit"], 3)

    def test_search_default_limit_is_5(self):
        client, rec = make_client(
            lambda m, e, d, p: {"tracks": {"items": []}}
        )
        client.search_tracks("q")
        self.assertEqual(rec.last["params"]["limit"], 5)


class TestGetTracksLoop(unittest.TestCase):

    def test_get_tracks_fetches_each_track_singly(self):
        def handler(method, endpoint, data, params):
            return {"id": endpoint.split("/")[1]}

        client, rec = make_client(handler)
        tracks = client.get_tracks(["a", "b", "c"])
        self.assertEqual([t["id"] for t in tracks], ["a", "b", "c"])
        self.assertEqual(
            [(c["method"], c["endpoint"]) for c in rec.calls],
            [("GET", "tracks/a"), ("GET", "tracks/b"), ("GET", "tracks/c")],
        )


class StubClient:
    """Minimal stand-in for SpotifyClient used by PlaylistCreator tests."""

    def __init__(self):
        self.searches = []
        self.added = []

    def search_artists(self, query, limit=5):
        return [{"id": "a1", "name": "The Testers"}]

    def search_tracks(self, query, limit=5):
        self.searches.append(query)
        if 'artist:"The Testers"' in query:
            return [{"id": "t1"}, {"id": "t2"}]
        if 'track:"Song One"' in query:
            return [{"id": "t2"}, {"id": "t3"}]  # t2 duplicates on purpose
        return [{"id": "t4"}]

    def create_playlist(self, name, description="", public=True):
        return {"id": "newpl", "name": name}

    def add_tracks_to_playlist(self, playlist_id, track_ids):
        self.added.append((playlist_id, list(track_ids)))
        return {}


class TestPlaylistCreatorRedesign(unittest.TestCase):

    def test_create_from_artist_uses_search(self):
        stub = StubClient()
        creator = PlaylistCreator(stub)
        result = creator.create_from_artist("The Testers")
        self.assertIn('artist:"The Testers"', stub.searches)
        self.assertEqual(result["tracks_added"], 2)
        self.assertEqual(stub.added, [("newpl", ["t1", "t2"])])

    def test_create_from_recommendations_is_search_based(self):
        stub = StubClient()
        creator = PlaylistCreator(stub)
        result = creator.create_from_recommendations(
            "Mix",
            seed_artists=["The Testers"],
            seed_tracks=["Song One"],
            seed_genres=["rock"],
        )
        # Merged and deduplicated across the three seed searches
        self.assertEqual(result["tracks_added"], 4)
        self.assertEqual(stub.added, [("newpl", ["t1", "t2", "t3", "t4"])])

    def test_create_from_recommendations_requires_a_seed(self):
        creator = PlaylistCreator(StubClient())
        with self.assertRaises(ValueError):
            creator.create_from_recommendations("Mix")


if __name__ == "__main__":
    unittest.main()
