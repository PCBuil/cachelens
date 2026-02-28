import ipaddress
import socket
import time
from urllib.parse import urlparse, urlunparse

import httpx

CACHE_POSITIVE = {"HIT", "EXPIRED", "STALE", "REVALIDATED", "UPDATING"}


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _validate_host(hostname: str) -> None:
    if not hostname:
        raise ValueError("Missing hostname")
    lower = hostname.lower().strip(".")
    if lower == "localhost" or lower.endswith(".local"):
        raise ValueError("Local and .local hostnames are not allowed")

    try:
        ipaddress.ip_address(lower)
        ip_candidates = [lower]
    except ValueError:
        try:
            infos = socket.getaddrinfo(lower, None)
        except socket.gaierror as exc:
            raise ValueError(f"DNS resolution failed: {exc}") from exc
        ip_candidates = [info[4][0] for info in infos]

    for ip_str in set(ip_candidates):
        if _is_blocked_ip(ip_str):
            raise ValueError("Private or unsafe network targets are blocked")


def normalize_url(input_url: str) -> str:
    if not input_url or not input_url.strip():
        raise ValueError("URL is required")

    raw = input_url.strip()
    parsed = urlparse(raw)
    if not parsed.scheme:
        raw = f"https://{raw}"
        parsed = urlparse(raw)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http/https URLs are allowed")

    if parsed.username or parsed.password:
        raise ValueError("Credentialed URLs are not allowed")

    _validate_host(parsed.hostname or "")

    normalized = parsed._replace(fragment="")
    return urlunparse(normalized)


def fetch(url: str):
    headers = {"User-Agent": "CacheLens/1.0"}
    start = time.perf_counter()

    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=headers) as client:
            head_resp = None
            try:
                head_resp = client.head(url)
            except Exception:
                head_resp = None

            if head_resp is not None and head_resp.status_code < 500:
                resp = head_resp
            else:
                with client.stream("GET", url) as stream_resp:
                    resp = stream_resp
                    final_url = str(resp.url)
                    status_code = int(resp.status_code)
                    response_headers = {k.lower(): v for k, v in resp.headers.items()}
                    timing_ms = int((time.perf_counter() - start) * 1000)
                    return {
                        "final_url": final_url,
                        "status_code": status_code,
                        "response_headers": response_headers,
                        "timing_ms": timing_ms,
                        "error": None,
                    }

            final_url = str(resp.url)
            status_code = int(resp.status_code)
            response_headers = {k.lower(): v for k, v in resp.headers.items()}
            timing_ms = int((time.perf_counter() - start) * 1000)
            return {
                "final_url": final_url,
                "status_code": status_code,
                "response_headers": response_headers,
                "timing_ms": timing_ms,
                "error": None,
            }
    except Exception as exc:
        timing_ms = int((time.perf_counter() - start) * 1000)
        return {
            "final_url": url,
            "status_code": None,
            "response_headers": {},
            "timing_ms": timing_ms,
            "error": str(exc),
        }


def _parse_cache_control(cache_control: str | None):
    directives = {}
    if not cache_control:
        return directives
    for part in cache_control.split(","):
        piece = part.strip().lower()
        if not piece:
            continue
        if "=" in piece:
            key, value = piece.split("=", 1)
            directives[key.strip()] = value.strip().strip('"')
        else:
            directives[piece] = True
    return directives


def _int_or_none(value):
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def build_report(input_url: str, fetch_result: dict):
    headers = fetch_result.get("response_headers", {}) or {}
    status_code = fetch_result.get("status_code")
    final_url = fetch_result.get("final_url")
    error = fetch_result.get("error")

    cf_cache_status = (headers.get("cf-cache-status") or "").upper() or None
    age = _int_or_none(headers.get("age"))
    cache_control = headers.get("cache-control")
    expires = headers.get("expires")
    etag = headers.get("etag")
    last_modified = headers.get("last-modified")
    vary = headers.get("vary")
    cf_ray = headers.get("cf-ray")
    server = headers.get("server", "")
    accept_ranges = headers.get("accept-ranges")
    cdn_cache_control = headers.get("cdn-cache-control")
    content_type = headers.get("content-type", "")
    set_cookie = headers.get("set-cookie")

    directives = _parse_cache_control(cache_control)
    s_maxage = _int_or_none(directives.get("s-maxage"))
    max_age = _int_or_none(directives.get("max-age"))
    ttl_hint = s_maxage if s_maxage is not None else max_age

    browser_cache = bool(max_age is not None and max_age > 0 and "no-store" not in directives)
    cdn_cached = bool(
        (cf_cache_status in CACHE_POSITIVE)
        or ("cloudflare" in server.lower() and ((ttl_hint or 0) > 0 or cf_cache_status is not None))
    )

    reasons = []
    fixes = []

    if cf_cache_status in {"MISS", "BYPASS", "DYNAMIC"}:
        reasons.append(f"Cloudflare reported {cf_cache_status}, so content was not served from edge cache.")
    if "no-store" in directives or "private" in directives or max_age == 0:
        reasons.append("Cache-Control includes no-store/private/max-age=0, which prevents shared caching.")
    if "no-cache" in directives:
        reasons.append("Cache-Control includes no-cache, so content must be revalidated before reuse.")
    if set_cookie and "text/html" in content_type.lower():
        reasons.append("Set-Cookie on HTML often leads to cache bypass in CDN cache rules.")
    if urlparse(final_url or input_url).query and cf_cache_status in {"MISS", "BYPASS", "DYNAMIC", None}:
        reasons.append("URL has query parameters; without explicit cache rules this can reduce cache hits.")
    if "authorization" in (vary or "").lower() or headers.get("www-authenticate"):
        reasons.append("Authorization-related headers indicate personalized content that is usually not cached.")
    if cf_cache_status is None and "cloudflare" not in server.lower():
        reasons.append("Response does not clearly indicate Cloudflare edge caching headers.")

    path = urlparse(final_url or input_url).path.lower()
    is_static_asset = path.endswith((".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff", ".woff2"))

    if is_static_asset:
        fixes.append("For static assets, use long Cache-Control max-age (e.g., 31536000) with immutable.")
        fixes.append("Use versioned filenames for CSS/JS/images to allow aggressive caching safely.")
    else:
        fixes.append("For HTML, prefer short max-age with revalidation or no-store for personalized pages.")

    fixes.append("Configure Cloudflare Cache Rules/Page Rules to cache eligible paths and bypass dynamic endpoints.")
    fixes.append("Set CDN-Cache-Control or s-maxage for CDN behavior separately from browser max-age.")

    if not reasons:
        reasons.append("Headers indicate caching is configured, but traffic patterns may still affect hit rate.")

    return {
        "input_url": input_url,
        "final_url": final_url,
        "status_code": status_code,
        "timing_ms": fetch_result.get("timing_ms"),
        "error": error,
        "headers": headers,
        "cf_cache_status": cf_cache_status,
        "age": age,
        "cache_control": cache_control,
        "expires": expires,
        "etag": etag,
        "last_modified": last_modified,
        "vary": vary,
        "cf_ray": cf_ray,
        "server": server,
        "accept_ranges": accept_ranges,
        "cdn_cache_control": cdn_cache_control,
        "cdn_cached": cdn_cached,
        "browser_cache": browser_cache,
        "ttl_hint": ttl_hint,
        "reasons": reasons,
        "fixes": fixes,
        "region": "server-location",
    }


def inspect_url(input_url: str):
    normalized = normalize_url(input_url)
    fetched = fetch(normalized)
    report = build_report(normalized, fetched)
    return report