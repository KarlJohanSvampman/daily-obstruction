"""Normalize article identity and publisher identity for source-independence checks."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}
_MULTI_LABEL_PUBLIC_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au",
    "co.nz", "org.nz", "co.jp", "co.in", "com.br", "com.cn", "com.sg",
}


def normalized_article_url(value: str | None) -> str | None:
    """Return a stable URL identity, ignoring fragments and common tracking parameters."""
    if not value:
        return None
    try:
        parts = urlsplit(value.strip())
        if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
            return None
        host = parts.hostname.casefold().removeprefix("www.")
        port = parts.port
        netloc = host if port is None or (parts.scheme.casefold() == "https" and port == 443) or (parts.scheme.casefold() == "http" and port == 80) else f"{host}:{port}"
        query = [
            (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
            if not key.casefold().startswith("utm_") and key.casefold() not in _TRACKING_KEYS
        ]
        path = parts.path.rstrip("/") or "/"
        return urlunsplit((parts.scheme.casefold(), netloc, path, urlencode(sorted(query)), ""))
    except ValueError:
        return None


def publisher_identity(article_url: str | None, publisher: str | None, source_name: str | None) -> str | None:
    """Prefer the article's registrable domain over feed/category display labels."""
    normalized = normalized_article_url(article_url)
    if normalized:
        host = urlsplit(normalized).hostname or ""
        labels = host.split(".")
        if len(labels) >= 3 and ".".join(labels[-2:]) in _MULTI_LABEL_PUBLIC_SUFFIXES:
            return ".".join(labels[-3:])
        if len(labels) >= 2:
            return ".".join(labels[-2:])
        if labels:
            return labels[0]
    fallback = (publisher or source_name or "").strip().casefold()
    return " ".join(fallback.split()) or None


def independent_source_counts(rows: list[tuple[str | None, str | None, str | None]]) -> tuple[int, int]:
    """Count distinct normalized article URLs and publisher identities."""
    article_ids = set()
    publishers = set()
    for article_url, publisher, source_name in rows:
        article_identity = normalized_article_url(article_url)
        publisher_key = publisher_identity(article_url, publisher, source_name)
        if article_identity:
            article_ids.add(article_identity)
        if publisher_key:
            publishers.add(publisher_key)
    return len(article_ids), len(publishers)
