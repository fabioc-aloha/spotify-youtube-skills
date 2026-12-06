"""
Tests for youtube_client.py. No network, no credentials: the requests
module inside youtube_client is replaced with a recording fake.

Run: python3 -m unittest test_youtube_client -v
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))

import youtube_client
from youtube_client import (YouTubeClient, QuotaExceededError,
                            MissingCredentialsError, OAuthRequiredError)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text if text is not None else "{}"

    def json(self):
        return self._payload


class FakeRequests:
    """Stands in for the requests module; records every call."""

    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def request(self, method, url, params=None, json=None, headers=None):
        call = {"method": method, "url": url, "params": params or {},
                "json": json, "headers": headers or {}}
        self.calls.append(call)
        return self.handler(call)

    def post(self, url, data=None):
        call = {"method": "POST", "url": url, "data": data or {}}
        self.calls.append(call)
        return self.handler(call)


SEARCH_PAYLOAD = {"items": [{
    "id": {"videoId": "abc123"},
    "snippet": {"title": "Carl Perkins - Blue Suede Shoes",
                "channelTitle": "CarlPerkinsVEVO"},
}]}


def ok_handler(payload):
    return lambda call: FakeResponse(200, payload)


class SearchTests(unittest.TestCase):
    def test_search_request_shape_and_parsing(self):
        fake = FakeRequests(ok_handler(SEARCH_PAYLOAD))
        with mock.patch.object(youtube_client, "requests", fake):
            client = YouTubeClient(api_key="KEY")
            results = client.search_videos("blue suede shoes",
                                           max_results=7)
        self.assertEqual(len(fake.calls), 1)
        call = fake.calls[0]
        self.assertEqual(call["method"], "GET")
        self.assertTrue(call["url"].endswith("/youtube/v3/search"))
        self.assertEqual(call["params"]["part"], "snippet")
        self.assertEqual(call["params"]["type"], "video")
        self.assertEqual(call["params"]["q"], "blue suede shoes")
        self.assertEqual(call["params"]["maxResults"], 7)
        self.assertEqual(call["params"]["key"], "KEY")
        self.assertEqual(results, [{
            "video_id": "abc123",
            "title": "Carl Perkins - Blue Suede Shoes",
            "channel_title": "CarlPerkinsVEVO",
        }])

    def test_search_without_api_key_raises_helpful_error(self):
        client = YouTubeClient()
        with self.assertRaises(MissingCredentialsError) as ctx:
            client.search_videos("anything")
        self.assertIn("YOUTUBE_API_KEY", str(ctx.exception))

    def test_quota_error_maps_to_quota_exception(self):
        payload = {"error": {"message": "quota exceeded", "errors": [
            {"reason": "quotaExceeded"}]}}
        fake = FakeRequests(lambda call: FakeResponse(403, payload))
        with mock.patch.object(youtube_client, "requests", fake):
            client = YouTubeClient(api_key="KEY")
            with self.assertRaises(QuotaExceededError):
                client.search_videos("anything")

    def test_other_errors_are_plain_youtube_errors(self):
        payload = {"error": {"message": "bad request", "errors": [
            {"reason": "badRequest"}]}}
        fake = FakeRequests(lambda call: FakeResponse(400, payload))
        with mock.patch.object(youtube_client, "requests", fake):
            client = YouTubeClient(api_key="KEY")
            with self.assertRaises(youtube_client.YouTubeError) as ctx:
                client.get_video("x")
        self.assertNotIsInstance(ctx.exception, QuotaExceededError)


class ReadTests(unittest.TestCase):
    def test_get_video(self):
        payload = {"items": [{
            "id": "abc123",
            "snippet": {"title": "T", "channelTitle": "C"},
            "contentDetails": {"duration": "PT2M30S"},
        }]}
        fake = FakeRequests(ok_handler(payload))
        with mock.patch.object(youtube_client, "requests", fake):
            video = YouTubeClient(api_key="K").get_video("abc123")
        self.assertEqual(video["duration"], "PT2M30S")
        self.assertEqual(fake.calls[0]["params"]["id"], "abc123")

    def test_get_video_missing_returns_none(self):
        fake = FakeRequests(ok_handler({"items": []}))
        with mock.patch.object(youtube_client, "requests", fake):
            self.assertIsNone(YouTubeClient(api_key="K").get_video("nope"))

    def test_get_playlist_items(self):
        payload = {"items": [{
            "snippet": {"title": "Song One",
                        "videoOwnerChannelTitle": "Chan",
                        "resourceId": {"videoId": "v1"}},
        }]}
        fake = FakeRequests(ok_handler(payload))
        with mock.patch.object(youtube_client, "requests", fake):
            items = YouTubeClient(api_key="K").get_playlist_items("PL1")
        self.assertEqual(items, [{"video_id": "v1", "title": "Song One",
                                  "channel_title": "Chan"}])
        self.assertTrue(
            fake.calls[0]["url"].endswith("/youtube/v3/playlistItems"))


class WriteTests(unittest.TestCase):
    def test_create_playlist_without_oauth_raises(self):
        client = YouTubeClient(api_key="KEY")  # key alone cannot write
        with self.assertRaises(OAuthRequiredError) as ctx:
            client.create_playlist("Nope")
        self.assertIn("YOUTUBE_REFRESH_TOKEN", str(ctx.exception))

    def test_add_to_playlist_without_oauth_raises(self):
        client = YouTubeClient()
        with self.assertRaises(OAuthRequiredError):
            client.add_to_playlist("PL1", "v1")

    def test_create_playlist_with_access_token(self):
        fake = FakeRequests(ok_handler({"id": "PLnew"}))
        with mock.patch.object(youtube_client, "requests", fake):
            client = YouTubeClient(client_id="i", client_secret="s",
                                   refresh_token="r", access_token="tok")
            client.token_expires_at = 9999999999  # skip token exchange
            result = client.create_playlist("My List", "desc", "unlisted")
        self.assertEqual(result, {"playlist_id": "PLnew",
                                  "title": "My List"})
        call = fake.calls[0]
        self.assertEqual(call["method"], "POST")
        self.assertTrue(call["url"].endswith("/youtube/v3/playlists"))
        self.assertEqual(call["json"]["snippet"]["title"], "My List")
        self.assertEqual(call["json"]["status"]["privacyStatus"],
                         "unlisted")
        self.assertEqual(call["headers"]["Authorization"], "Bearer tok")
        self.assertNotIn("key", call["params"])

    def test_add_to_playlist_body_shape(self):
        fake = FakeRequests(ok_handler({"id": "item1"}))
        with mock.patch.object(youtube_client, "requests", fake):
            client = YouTubeClient(client_id="i", client_secret="s",
                                   refresh_token="r", access_token="tok")
            client.token_expires_at = 9999999999
            result = client.add_to_playlist("PL1", "v9")
        self.assertEqual(result["playlist_item_id"], "item1")
        body = fake.calls[0]["json"]
        self.assertEqual(body["snippet"]["playlistId"], "PL1")
        self.assertEqual(body["snippet"]["resourceId"],
                         {"kind": "youtube#video", "videoId": "v9"})

    def test_refresh_token_exchange(self):
        def handler(call):
            if "oauth2.googleapis.com" in call["url"]:
                return FakeResponse(200, {"access_token": "fresh",
                                          "expires_in": 3600})
            return FakeResponse(200, {"id": "PLnew"})

        fake = FakeRequests(handler)
        with mock.patch.object(youtube_client, "requests", fake):
            client = YouTubeClient(client_id="i", client_secret="s",
                                   refresh_token="r")
            client.create_playlist("List")
        token_call = fake.calls[0]
        self.assertEqual(token_call["data"]["grant_type"], "refresh_token")
        self.assertEqual(token_call["data"]["refresh_token"], "r")
        self.assertEqual(fake.calls[1]["headers"]["Authorization"],
                         "Bearer fresh")

    def test_invalid_privacy_rejected_before_http(self):
        client = YouTubeClient(client_id="i", client_secret="s",
                               refresh_token="r", access_token="t")
        with self.assertRaises(ValueError):
            client.create_playlist("X", privacy="friends-only")


if __name__ == "__main__":
    unittest.main()
