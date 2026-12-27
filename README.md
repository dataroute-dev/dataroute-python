# dataroute-python

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/dataroute-dev/dataroute-python/blob/main/notebooks/dataroute_quickstart.ipynb)
[![CI](https://github.com/dataroute-dev/dataroute-python/actions/workflows/ci.yml/badge.svg)](https://github.com/dataroute-dev/dataroute-python/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Official zero-dependency Python 3.9+ SDK for [DataRoute](https://dataroute.dev) — a unified public data API and MCP gateway covering Social (X, Reddit, YouTube, TikTok, Instagram), Sites (DNS/TLS/RDAP and authority ranks), Web Capture (Markdown, screenshots, dossiers, structured extraction), and Search (autocomplete and Google organic SERP).

## Features

- Pure Python standard library (`urllib.request`, zero external runtime dependencies).
- Typed `DataRouteClient` covering all **20 live V1 data routes** plus free utility endpoints (`/v1/catalog`, `/v1/account`, `/v1/requests/{id}`) and authenticated binary artifact downloads (`/v1/web/artifacts/{sha256}`).
- Structured `DataRouteError` exposing `status_code`, `request_id`, `code`, `route`, `retryable`, and `billing`.
- Full support for `Idempotency-Key`, `X-Freshness-Mode` (`prefer_cache`, `refresh`, `cache_only`), `X-Freshness-Max-Age-Sec`, and `X-Freshness-Stale-If-Error-Sec`.

## Installation

```bash
pip install git+https://github.com/dataroute-dev/dataroute-python.git@v0.1.0
```

Or try it directly in Google Colab using the [Quickstart Notebook](https://colab.research.google.com/github/dataroute-dev/dataroute-python/blob/main/notebooks/dataroute_quickstart.ipynb).

## Quickstart

Set your API key in `DATAROUTE_API_KEY` (or pass `api_key=...` to `DataRouteClient`):

```python
from dataroute import DataRouteClient, DataRouteError

# Reads DATAROUTE_API_KEY automatically when api_key is omitted.
with DataRouteClient() as client:
    # 1. Check prepaid balance (free endpoint)
    account = client.account()
    print("Balance:", account["account"]["balance_display"])

    # 2. Call any live route with optional idempotency & freshness headers
    try:
        res = client.search_suggest(
            "dataroute",
            gl="us",
            hl="en",
            idempotency_key="suggest-demo-001",
            freshness_mode="prefer_cache",
        )
        print("Request ID:", res["request_id"], "| Charged: $" + res["billing"]["charge_usd"])
        print(res["data"])
    except DataRouteError as exc:
        print(f"API error {exc.status_code} (request_id={exc.request_id}): {exc.message}")
```

## Supported Endpoints

### Utility & Artifact Endpoints

| Method | Endpoint | Billing |
| --- | --- | --- |
| `catalog()` | `GET /v1/catalog` | Free (public) |
| `account()` | `GET /v1/account` | Free (Bearer auth) |
| `request_receipt(request_id)` | `GET /v1/requests/{id}` | Free (Bearer auth) |
| `web_artifact(sha256)` | `GET /v1/web/artifacts/{sha256}` | Authenticated binary download |

### Live V1 Data Routes (20 Routes)

| Pillar | Method | Endpoint | Price / HTTP 200 |
| --- | --- | --- | --- |
| Social | `x_tweet(tweet_id, ...)` | `GET /v1/social/x/tweets/{id}` | `$0.00125` |
| Social | `x_user(handle, ...)` | `GET /v1/social/x/users/{handle}` | `$0.00125` |
| Social | `x_timeline(handle, ...)` | `GET /v1/social/x/users/{handle}/timeline` | `$0.003` |
| Social | `x_following(handle, ...)` | `GET /v1/social/x/users/{handle}/following` | `$0.002` |
| Social | `x_search(q, ...)` | `GET /v1/social/x/search` | `$0.0055` |
| Social | `reddit_posts(...)` | `GET /v1/social/reddit/posts` | `$0.0035` |
| Social | `reddit_thread(post_id, ...)` | `GET /v1/social/reddit/threads/{id}` | `$0.0075` |
| Social | `youtube_video(video_id, ...)` | `GET /v1/social/youtube/videos/{id}` | `$0.003` |
| Social | `youtube_channel(handle, ...)` | `GET /v1/social/youtube/channels/{handle}` | `$0.0022` |
| Social | `tiktok_profile(handle, ...)` | `GET /v1/social/tiktok/profiles/{handle}` | `$0.0045` |
| Social | `tiktok_video(video_id, ...)` | `GET /v1/social/tiktok/videos/{id}` | `$0.0045` |
| Social | `instagram_profile(handle, ...)` | `GET /v1/social/instagram/profiles/{handle}` | `$0.0045` |
| Sites | `site_profile(domain, ...)` | `GET /v1/sites/{domain}/profile` | `$0.001` |
| Sites | `site_ranks(domain, ...)` | `GET /v1/sites/{domain}/ranks` | `$0.0008` |
| Web | `web_markdown(url, ...)` | `POST /v1/web/markdown` | `$0.002` |
| Web | `web_screenshot(url, ...)` | `POST /v1/web/screenshot` | `$0.004` |
| Web | `web_dossier(url, ...)` | `POST /v1/web/dossier` | `$0.018` |
| Web | `web_extract(url, prompt, ...)` | `POST /v1/web/extract` | `$0.008` |
| Search | `search_suggest(q, ...)` | `GET /v1/search/suggest` | `$0.0005` |
| Search | `search_serp(q, ...)` | `GET /v1/search/serp` | `$0.008` |

## Pricing & Billing Summary

- **Per-route pricing:** `$0.0005` to `$0.018` per schema-validated HTTP 200 response.
- **HTTP 200-only billing:** Only schema-validated HTTP 200 responses deduct micro-USD credits. All 4xx/5xx or schema validation failures settle at `$0.00`.
- **Starter credit:** New accounts start with `$0.10` starter credit and can top up non-expiring face-value prepaid USD credit packs (`$10 / $25 / $50 / $100 / $250`).

## Links

- Official Site & Console: [https://dataroute.dev](https://dataroute.dev)
- Pricing & Credit Packs: [https://dataroute.dev/pricing](https://dataroute.dev/pricing)
- MCP Documentation: [https://dataroute.dev/mcp-docs](https://dataroute.dev/mcp-docs)
- OpenAPI 3.1 Specification: [https://dataroute.dev/openapi.json](https://dataroute.dev/openapi.json)

## License

MIT — see [LICENSE](LICENSE).
