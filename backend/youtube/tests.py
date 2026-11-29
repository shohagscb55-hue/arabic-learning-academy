from unittest import mock

from django.test import override_settings

from core.tests.base import ApiTestCase
from youtube.models import VideoResource, extract_youtube_id


class VideoTests(ApiTestCase):
    def test_extract_youtube_id(self):
        for url in ["https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ?t=3",
                    "https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ",
                    "https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ"]:
            self.assertEqual(extract_youtube_id(url), "dQw4w9WgXcQ", url)
        self.assertIsNone(extract_youtube_id("https://example.com/video"))

    def test_add_private_video_track_and_filter(self):
        self.login()
        r = self.client.post("/api/v1/videos/library/", {"video_url": "https://youtu.be/dQw4w9WgXcQ", "title": "পাঠ ১",
                                                      "channel": "চ্যানেল", "category": "madinah", "level": "beginner",
                                                      "notes_bn": "নোট"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        vid = r.data["id"]
        self.assertEqual(r.data["url"], "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        dup = self.client.post("/api/v1/videos/library/", {"video_url": "dQw4w9WgXcQ", "title": "x", "channel": "y"},
                               format="json")
        self.assertEqual(dup.status_code, 400)
        self.client.post(f"/api/v1/videos/library/{vid}/progress/", {"watched": True, "favorite": True}, format="json")
        self.assertEqual(self.client.get("/api/v1/videos/library/?filter=favorites").data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/videos/library/?filter=unwatched").data["count"], 0)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get("/api/v1/videos/library/").data["count"], 0)

    def test_unwatched_filter_ignores_other_learners(self):
        shared = VideoResource.objects.create(youtube_id="dQw4w9WgXcQ", title="t", channel="c")
        self.client.force_authenticate(self.other)
        self.client.post(f"/api/v1/videos/library/{shared.id}/progress/", {"watched": True}, format="json")
        self.login()
        self.assertEqual(self.client.get("/api/v1/videos/library/?filter=unwatched").data["count"], 1)

    def test_learner_cannot_edit_shared_video(self):
        shared = VideoResource.objects.create(youtube_id="dQw4w9WgXcQ", title="t", channel="c")
        self.login()
        self.assertEqual(self.client.patch(f"/api/v1/videos/library/{shared.id}/", {"title": "x"},
                                           format="json").status_code, 403)

    def test_transcript_words_match_known_vocabulary(self):
        v = VideoResource.objects.create(youtube_id="dQw4w9WgXcQ", title="t", channel="c",
                                         transcript="هَذَا كِتَابٌ. هذا كتاب جديد!", added_by=self.user)
        self.login()
        r = self.client.get(f"/api/v1/videos/library/{v.id}/transcript_words/")
        plains = [w["plain"] for w in r.data["words"]]
        self.assertEqual(plains, ["هذا", "كتاب", "جديد"])
        known = {w["plain"]: w["known"] for w in r.data["words"]}
        self.assertEqual(known["كتاب"]["meaning_bn"], "বই")
        w = self.client.post("/api/v1/videos/words/", {"video": v.id, "arabic": "جديد", "meaning_bn": "নতুন"}, format="json")
        self.assertEqual(w.status_code, 201)

    @override_settings(YOUTUBE_API_KEY="")
    def test_youtube_search_without_key_explains_in_bengali(self):
        self.login()
        r = self.client.get("/api/v1/videos/youtube-search/?q=arabic")
        self.assertEqual(r.status_code, 503)
        self.assertIn("YOUTUBE_API_KEY", r.data["error"]["message_bn"])
        self.assertEqual(r.data["error"]["code"], "youtube_not_configured")

    @override_settings(YOUTUBE_API_KEY="test-key")
    def test_youtube_search_maps_api_response(self):
        self.login()
        fake = {"items": [{"id": {"videoId": "dQw4w9WgXcQ"},
                           "snippet": {"title": "Arabic &amp; you", "channelTitle": "Ch", "description": "",
                                       "thumbnails": {"medium": {"url": "https://i.ytimg.com/x.jpg"}}}}]}
        with mock.patch("youtube.youtube.urllib.request.urlopen") as op:
            op.return_value.__enter__.return_value.read.return_value = __import__("json").dumps(fake).encode()
            r = self.client.get("/api/v1/videos/youtube-search/?q=arabic")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["items"][0]["title"], "Arabic & you")
        self.assertIn("key=test-key", op.call_args.args[0])
