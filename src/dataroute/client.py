"""Zero-dependency HTTP client for the DataRoute unified public data API."""

from dataclasses import dataclass
import json
import os
from typing import Any, Dict, Mapping, Optional, Union
import urllib.error
import urllib.parse
import urllib.request

from .exceptions import DataRouteError

DEFAULT_BASE_URL = "https://dataroute.dev"
DEFAULT_USER_AGENT = "dataroute-python/0.1.0"
ENV_API_KEY = "DATAROUTE_API_KEY"


@dataclass(frozen=True)
class Artifact:
    """Binary artifact downloaded from GET /v1/web/artifacts/{sha256}."""

    sha256: str
    content_type: str
    data: bytes


class DataRouteClient:
    """Synchronous zero-dependency client for DataRoute REST endpoints."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 60.0,
        user_agent: str = DEFAULT_USER_AGENT,
    ) -> None:
        resolved_key = (api_key if api_key is not None else os.environ.get(ENV_API_KEY, "")).strip()
        self.api_key: str = resolved_key
        self.base_url: str = base_url.strip().rstrip("/") or DEFAULT_BASE_URL
        self.timeout: float = timeout
        self.user_agent: str = user_agent.strip() or DEFAULT_USER_AGENT

    def __enter__(self) -> "DataRouteClient":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        return None

    # --- Free utility & authenticated artifact endpoints ---

    def catalog(self) -> Dict[str, Any]:
        """Fetch the live public route catalog and pricing (GET /v1/catalog, free)."""
        return self._request_json("GET", "/v1/catalog", require_auth=False)

    def account(self) -> Dict[str, Any]:
        """Fetch authenticated account balance and active key metadata (GET /v1/account, free)."""
        return self._request_json("GET", "/v1/account", require_auth=True)

    def request_receipt(self, request_id: str) -> Dict[str, Any]:
        """Fetch billing and delivery receipt for a prior request ID (GET /v1/requests/{id}, free)."""
        cleaned = request_id.strip()
        if not cleaned:
            raise ValueError("request_id is required")
        path = f"/v1/requests/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json("GET", path, require_auth=True)

    def web_artifact(self, sha256: str) -> Artifact:
        """Download an authenticated binary web capture artifact (GET /v1/web/artifacts/{sha256})."""
        digest = sha256.strip()
        if not digest:
            raise ValueError("sha256 is required")
        path = f"/v1/web/artifacts/{urllib.parse.quote(digest, safe='')}"
        data, content_type = self._request_bytes("GET", path, require_auth=True)
        return Artifact(sha256=digest, content_type=content_type, data=data)

    # --- Social pillar (12 live routes) ---

    def x_tweet(
        self,
        tweet_id: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch a public X post by numeric ID (GET /v1/social/x/tweets/{id})."""
        cleaned = str(tweet_id).strip()
        if not cleaned:
            raise ValueError("tweet_id is required")
        path = f"/v1/social/x/tweets/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def x_user(
        self,
        handle: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Resolve a public X account handle (GET /v1/social/x/users/{handle})."""
        cleaned = handle.strip()
        if not cleaned:
            raise ValueError("handle is required")
        path = f"/v1/social/x/users/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def x_timeline(
        self,
        handle: str,
        *,
        limit: Optional[int] = None,
        include_replies: Optional[bool] = None,
        cursor: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Read recent public posts from an X timeline (GET /v1/social/x/users/{handle}/timeline)."""
        cleaned = handle.strip()
        if not cleaned:
            raise ValueError("handle is required")
        query: Dict[str, Any] = {}
        if limit is not None:
            query["limit"] = limit
        if include_replies is not None:
            query["include_replies"] = "true" if include_replies else "false"
        if cursor:
            query["cursor"] = cursor
        path = f"/v1/social/x/users/{urllib.parse.quote(cleaned, safe='')}/timeline"
        return self._request_json(
            "GET",
            path,
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def x_following(
        self,
        handle: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch accounts followed by an X handle (GET /v1/social/x/users/{handle}/following)."""
        cleaned = handle.strip()
        if not cleaned:
            raise ValueError("handle is required")
        query: Dict[str, Any] = {}
        if limit is not None:
            query["limit"] = limit
        if cursor:
            query["cursor"] = cursor
        path = f"/v1/social/x/users/{urllib.parse.quote(cleaned, safe='')}/following"
        return self._request_json(
            "GET",
            path,
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def x_search(
        self,
        q: str,
        *,
        sort: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Search public X posts by query string (GET /v1/social/x/search)."""
        if not q.strip():
            raise ValueError("q is required")
        query: Dict[str, Any] = {"q": q}
        if sort:
            query["sort"] = sort
        if limit is not None:
            query["limit"] = limit
        if cursor:
            query["cursor"] = cursor
        return self._request_json(
            "GET",
            "/v1/social/x/search",
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def reddit_posts(
        self,
        *,
        subreddit: Optional[str] = None,
        q: Optional[str] = None,
        sort: Optional[str] = None,
        time: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch public Reddit subreddit listings or keyword searches (GET /v1/social/reddit/posts)."""
        if not (subreddit and subreddit.strip()) and not (q and q.strip()):
            raise ValueError("subreddit or q is required")
        query: Dict[str, Any] = {}
        if subreddit:
            query["subreddit"] = subreddit
        if q:
            query["q"] = q
        if sort:
            query["sort"] = sort
        if time:
            query["time"] = time
        if limit is not None:
            query["limit"] = limit
        if cursor:
            query["cursor"] = cursor
        return self._request_json(
            "GET",
            "/v1/social/reddit/posts",
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def reddit_thread(
        self,
        post_id: str,
        *,
        sort: Optional[str] = None,
        depth: Optional[int] = None,
        limit: Optional[int] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch a public Reddit thread and nested comment tree (GET /v1/social/reddit/threads/{id})."""
        cleaned = post_id.strip()
        if not cleaned:
            raise ValueError("post_id is required")
        query: Dict[str, Any] = {}
        if sort:
            query["sort"] = sort
        if depth is not None:
            query["depth"] = depth
        if limit is not None:
            query["limit"] = limit
        path = f"/v1/social/reddit/threads/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def youtube_video(
        self,
        video_id: str,
        *,
        lang: Optional[str] = None,
        include_transcript: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch public YouTube video metadata and optional transcript (GET /v1/social/youtube/videos/{id})."""
        cleaned = video_id.strip()
        if not cleaned:
            raise ValueError("video_id is required")
        query: Dict[str, Any] = {}
        if lang:
            query["lang"] = lang
        if include_transcript is not None:
            query["include_transcript"] = "true" if include_transcript else "false"
        path = f"/v1/social/youtube/videos/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def youtube_channel(
        self,
        handle: str,
        *,
        tab: Optional[str] = None,
        sort: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Resolve a public YouTube handle or UC ID and list uploads (GET /v1/social/youtube/channels/{handle})."""
        cleaned = handle.strip()
        if not cleaned:
            raise ValueError("handle is required")
        query: Dict[str, Any] = {}
        if tab:
            query["tab"] = tab
        if sort:
            query["sort"] = sort
        if limit is not None:
            query["limit"] = limit
        if cursor:
            query["cursor"] = cursor
        path = f"/v1/social/youtube/channels/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def tiktok_profile(
        self,
        handle: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch a public TikTok creator profile by handle (GET /v1/social/tiktok/profiles/{handle})."""
        cleaned = handle.strip()
        if not cleaned:
            raise ValueError("handle is required")
        path = f"/v1/social/tiktok/profiles/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def tiktok_video(
        self,
        video_id: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch a public TikTok video snapshot by numeric ID (GET /v1/social/tiktok/videos/{id})."""
        cleaned = str(video_id).strip()
        if not cleaned:
            raise ValueError("video_id is required")
        path = f"/v1/social/tiktok/videos/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def instagram_profile(
        self,
        handle: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch a public Instagram profile snapshot by handle (GET /v1/social/instagram/profiles/{handle})."""
        cleaned = handle.strip()
        if not cleaned:
            raise ValueError("handle is required")
        path = f"/v1/social/instagram/profiles/{urllib.parse.quote(cleaned, safe='')}"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    # --- Sites pillar (2 live routes) ---

    def site_profile(
        self,
        domain: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Inspect public domain DNS, TLS, and RDAP metadata (GET /v1/sites/{domain}/profile)."""
        cleaned = domain.strip()
        if not cleaned:
            raise ValueError("domain is required")
        path = f"/v1/sites/{urllib.parse.quote(cleaned, safe='')}/profile"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def site_ranks(
        self,
        domain: str,
        *,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Query Tranco and Majestic authority rankings for a domain (GET /v1/sites/{domain}/ranks)."""
        cleaned = domain.strip()
        if not cleaned:
            raise ValueError("domain is required")
        path = f"/v1/sites/{urllib.parse.quote(cleaned, safe='')}/ranks"
        return self._request_json(
            "GET",
            path,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    # --- Web pillar (4 live routes) ---

    def web_markdown(
        self,
        url: str,
        *,
        mode: Optional[str] = None,
        freshness: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Extract clean Markdown from a public web page (POST /v1/web/markdown)."""
        if not url.strip():
            raise ValueError("url is required")
        body: Dict[str, Any] = {"url": url}
        if mode:
            body["mode"] = mode
        if freshness:
            body["freshness"] = freshness
        return self._request_json(
            "POST",
            "/v1/web/markdown",
            body=body,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def web_screenshot(
        self,
        url: str,
        *,
        viewport: Optional[str] = None,
        full_page: Optional[bool] = None,
        freshness: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Capture a desktop or mobile screenshot of a public page (POST /v1/web/screenshot)."""
        if not url.strip():
            raise ValueError("url is required")
        body: Dict[str, Any] = {"url": url}
        if viewport:
            body["viewport"] = viewport
        if full_page is not None:
            body["full_page"] = full_page
        if freshness:
            body["freshness"] = freshness
        return self._request_json(
            "POST",
            "/v1/web/screenshot",
            body=body,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def web_dossier(
        self,
        url: str,
        *,
        depth: Optional[str] = None,
        freshness: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Capture a bounded 4-page public site dossier (POST /v1/web/dossier)."""
        if not url.strip():
            raise ValueError("url is required")
        body: Dict[str, Any] = {"url": url}
        if depth:
            body["depth"] = depth
        if freshness:
            body["freshness"] = freshness
        return self._request_json(
            "POST",
            "/v1/web/dossier",
            body=body,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def web_extract(
        self,
        url: str,
        prompt: str,
        *,
        schema: Optional[Dict[str, Any]] = None,
        mode: Optional[str] = None,
        max_chars: Optional[int] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Extract schema-guided structured JSON from a public page (POST /v1/web/extract)."""
        if not url.strip():
            raise ValueError("url is required")
        if not prompt.strip():
            raise ValueError("prompt is required")
        body: Dict[str, Any] = {"url": url, "prompt": prompt}
        if schema is not None:
            body["schema"] = schema
        if mode:
            body["mode"] = mode
        if max_chars is not None:
            body["max_chars"] = max_chars
        return self._request_json(
            "POST",
            "/v1/web/extract",
            body=body,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    # --- Search pillar (2 live routes) ---

    def search_suggest(
        self,
        q: str,
        *,
        gl: Optional[str] = None,
        hl: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Expand a seed query into regional autocomplete suggestions (GET /v1/search/suggest)."""
        if not q.strip():
            raise ValueError("q is required")
        query: Dict[str, Any] = {"q": q}
        if gl:
            query["gl"] = gl
        if hl:
            query["hl"] = hl
        return self._request_json(
            "GET",
            "/v1/search/suggest",
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    def search_serp(
        self,
        q: str,
        *,
        gl: Optional[str] = None,
        hl: Optional[str] = None,
        num: Optional[int] = None,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Capture organic Google SERP rankings, snippets, and PAA items (GET /v1/search/serp)."""
        if not q.strip():
            raise ValueError("q is required")
        query: Dict[str, Any] = {"q": q}
        if gl:
            query["gl"] = gl
        if hl:
            query["hl"] = hl
        if num is not None:
            query["num"] = num
        return self._request_json(
            "GET",
            "/v1/search/serp",
            query=query,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )

    # --- Internal HTTP helpers ---

    def _build_request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Optional[Dict[str, Any]] = None,
        require_auth: bool = True,
        accept: str = "application/json",
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> urllib.request.Request:
        if require_auth and not self.api_key:
            raise ValueError(
                f"API key is required (pass api_key to DataRouteClient or set {ENV_API_KEY})"
            )

        url = f"{self.base_url}{path}"
        if query:
            encoded_q = urllib.parse.urlencode(
                [(k, str(v)) for k, v in query.items() if v is not None]
            )
            if encoded_q:
                url = f"{url}?{encoded_q}"

        req_headers: Dict[str, str] = {
            "Accept": accept,
            "User-Agent": self.user_agent,
        }
        if self.api_key:
            req_headers["Authorization"] = f"Bearer {self.api_key}"
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        if freshness_mode:
            req_headers["X-Freshness-Mode"] = freshness_mode
        if freshness_max_age_sec is not None:
            req_headers["X-Freshness-Max-Age-Sec"] = str(freshness_max_age_sec)
        if freshness_stale_if_error_sec is not None:
            req_headers["X-Freshness-Stale-If-Error-Sec"] = str(freshness_stale_if_error_sec)
        if headers:
            req_headers.update(headers)

        payload_bytes: Optional[bytes] = None
        if body is not None:
            payload_bytes = json.dumps(body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"

        return urllib.request.Request(
            url,
            data=payload_bytes,
            headers=req_headers,
            method=method,
        )

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Optional[Dict[str, Any]] = None,
        require_auth: bool = True,
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        raw_bytes, _ = self._request_bytes(
            method,
            path,
            query=query,
            body=body,
            require_auth=require_auth,
            accept="application/json",
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )
        decoded: Union[Dict[str, Any], Any] = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(decoded, dict):
            raise DataRouteError(
                "Unexpected non-object JSON response",
                status_code=200,
                raw_body=raw_bytes.decode("utf-8", errors="replace"),
            )
        return decoded

    def _request_bytes(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Optional[Dict[str, Any]] = None,
        require_auth: bool = True,
        accept: str = "*/*",
        idempotency_key: Optional[str] = None,
        freshness_mode: Optional[str] = None,
        freshness_max_age_sec: Optional[int] = None,
        freshness_stale_if_error_sec: Optional[int] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> tuple:
        req = self._build_request(
            method,
            path,
            query=query,
            body=body,
            require_auth=require_auth,
            accept=accept,
            idempotency_key=idempotency_key,
            freshness_mode=freshness_mode,
            freshness_max_age_sec=freshness_max_age_sec,
            freshness_stale_if_error_sec=freshness_stale_if_error_sec,
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = resp.read()
                content_type = resp.headers.get("Content-Type", "application/octet-stream")
                return data, content_type
        except urllib.error.HTTPError as exc:
            raw_bytes = exc.read()
            raw_text = raw_bytes.decode("utf-8", errors="replace")
            raise _parse_api_error(exc.code, raw_text, exc.reason) from exc


def _parse_api_error(status_code: int, raw_text: str, reason: Any) -> DataRouteError:
    message = str(reason or f"HTTP {status_code}")
    request_id: Optional[str] = None
    code: Optional[str] = None
    route: Optional[str] = None
    retryable = False
    billing: Optional[Dict[str, Any]] = None

    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict):
            req_id = parsed.get("request_id")
            if isinstance(req_id, str) and req_id:
                request_id = req_id
            r_val = parsed.get("route")
            if isinstance(r_val, str) and r_val:
                route = r_val
            b_val = parsed.get("billing")
            if isinstance(b_val, dict):
                billing = b_val
            err_obj = parsed.get("error")
            if isinstance(err_obj, dict):
                if isinstance(err_obj.get("code"), str):
                    code = err_obj["code"]
                if isinstance(err_obj.get("message"), str) and err_obj["message"]:
                    message = err_obj["message"]
                if isinstance(err_obj.get("retryable"), bool):
                    retryable = err_obj["retryable"]
    except ValueError:
        if raw_text.strip():
            message = raw_text.strip()

    return DataRouteError(
        message,
        status_code=status_code,
        request_id=request_id,
        code=code,
        route=route,
        retryable=retryable,
        billing=billing,
        raw_body=raw_text,
    )
