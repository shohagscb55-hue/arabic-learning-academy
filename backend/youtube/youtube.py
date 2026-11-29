"""Thin client for the official YouTube Data API v3 (search.list). No scraping, no downloads."""
import html
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


class YouTubeNotConfigured(Exception):
    pass


class YouTubeError(Exception):
    pass


def search(query: str, *, max_results: int = 12, page_token: str = "") -> dict:
    if not settings.YOUTUBE_API_KEY:
        raise YouTubeNotConfigured()
    params = {
        "part": "snippet",
        "type": "video",
        "q": query,
        "maxResults": max(1, min(max_results, 25)),
        "safeSearch": "strict",
        "relevanceLanguage": "ar",
        "key": settings.YOUTUBE_API_KEY,
    }
    if page_token:
        params["pageToken"] = page_token
    url = f"{SEARCH_URL}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310 - fixed https host
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        logger.warning("YouTube API HTTP %s", exc.code)
        raise YouTubeError(f"YouTube API returned {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        logger.warning("YouTube API unreachable: %s", exc)
        raise YouTubeError("YouTube API unreachable") from exc

    items = []
    for item in data.get("items", []):
        vid = item.get("id", {}).get("videoId")
        sn = item.get("snippet", {})
        if not vid:
            continue
        items.append({
            "youtube_id": vid,
            "title": html.unescape(sn.get("title", "")),
            "channel": html.unescape(sn.get("channelTitle", "")),
            "description": html.unescape(sn.get("description", "")),
            "thumbnail_url": sn.get("thumbnails", {}).get("medium", {}).get("url", ""),
            "published_at": sn.get("publishedAt", ""),
        })
    return {"items": items, "next_page_token": data.get("nextPageToken", "")}
