"""Safe, auditable retrieval of official institutional source pages."""
import hashlib
import http.client
import ipaddress
import json
import logging
import socket
import ssl
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.investigation import enqueue_for_all_editions
from app.models import Conflict, PublicationEditionProfile, ResearchEvidence

logger = logging.getLogger("daily_obstruction.institutional_sources")
router = APIRouter(tags=["institutional sources"])
MAX_SOURCE_BYTES = 512_000
MAX_TEXT_CHARS = 12_000
MAX_SOURCES_PER_REQUEST = 5
ALLOWED_TYPES = {"text/html", "text/plain", "application/json", "application/xml", "text/xml", "application/xhtml+xml"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "noscript", "svg", "iframe"}:
            self.skip_depth += 1
        elif tag.lower() in {"p", "br", "div", "li", "tr", "h1", "h2", "h3"} and not self.skip_depth:
            self.parts.append("\\n")

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "noscript", "svg", "iframe"} and self.skip_depth:
            self.skip_depth -= 1
        elif tag.lower() in {"p", "div", "li", "tr"} and not self.skip_depth:
            self.parts.append("\\n")

    def handle_data(self, data):
        if not self.skip_depth:
            value = " ".join(data.split())
            if value:
                self.parts.append(value)


def extract_text(content: bytes, content_type: str) -> str:
    decoded = content.decode("utf-8", errors="replace")
    if "html" in content_type:
        parser = _TextExtractor()
        parser.feed(decoded)
        text = " ".join(" ".join(parser.parts).split())
    elif "json" in content_type:
        try:
            text = json.dumps(json.loads(decoded), ensure_ascii=False)
        except (ValueError, TypeError):
            text = decoded
    else:
        text = decoded
    return text[:MAX_TEXT_CHARS]


def validate_public_https_url(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only absolute HTTPS institution URLs are allowed")
    if parsed.port not in (None, 443):
        raise ValueError("Institution URL must use HTTPS port 443")
    host = parsed.hostname.rstrip(".").lower()
    try:
        addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})
    except OSError as exc:
        raise ValueError("Institution hostname could not be resolved") from exc
    if not addresses:
        raise ValueError("Institution hostname has no address records")
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise ValueError("Institution hostname resolves to a non-public network address")
    return host, addresses[0]


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connect to the already-validated IP while retaining hostname TLS verification."""
    def __init__(self, host: str, address: str):
        super().__init__(host, 443, timeout=15, context=ssl.create_default_context())
        self.pinned_address = address

    def connect(self):
        raw = socket.create_connection((self.pinned_address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def fetch_official_source(url: str) -> dict:
    """Fetch one public HTTPS page using a DNS-pinned IP and a verified TLS hostname."""
    host, address = validate_public_https_url(url)
    parsed = urlparse(url)
    target = parsed.path or "/"
    if parsed.query:
        target += "?" + parsed.query
    connection = _PinnedHTTPSConnection(host, address)
    try:
        connection.request("GET", target, headers={
            "User-Agent": "TheDailyObstructionResearchBot/1.0 (+source attribution)",
            "Accept": "text/html,text/plain,application/json,application/xml,text/xml",
            "Connection": "close",
        })
        response = connection.getresponse()
        if response.status in {301, 302, 303, 307, 308}:
            raise ValueError("Redirects are not followed; add the final official URL to the institution directory")
        if response.status < 200 or response.status >= 300:
            raise ValueError(f"Institution server returned HTTP {response.status}")
        content_type = response.getheader("content-type", "").split(";")[0].strip().lower()
        if content_type not in ALLOWED_TYPES:
            raise ValueError(f"Unsupported source content type: {content_type or 'unknown'}")
        declared = response.getheader("content-length")
        if declared and int(declared) > MAX_SOURCE_BYTES:
            raise ValueError("Institution page exceeds the retrieval size limit")
        chunks = []
        size = 0
        while True:
            chunk = response.read(65536)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_SOURCE_BYTES:
                raise ValueError("Institution page exceeds the retrieval size limit")
            chunks.append(chunk)
        raw = b"".join(chunks)
        text = extract_text(raw, content_type)
        if len(text.strip()) < 80:
            raise ValueError("Institution page did not contain enough readable text")
        return {"host": host, "content_type": content_type, "http_status": response.status,
                "content": text, "content_hash": hashlib.sha256(raw).hexdigest(),
                "retrieved_at": datetime.now(timezone.utc)}
    finally:
        connection.close()


@router.post("/conflicts/{conflict_id}/research/retrieve")
def retrieve_institutional_sources(conflict_id: int, profile_id: int, db: Session = Depends(get_db)):
    conflict = db.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "Conflict not found")
    profile = db.get(PublicationEditionProfile, profile_id)
    if profile is None or not profile.enabled:
        raise HTTPException(404, "Enabled national edition not found")
    directory = profile.institution_sources or []
    if not directory:
        raise HTTPException(422, "This national edition has no institutional sources configured")
    results = []
    changed = False
    for institution in directory[:MAX_SOURCES_PER_REQUEST]:
        name = str(institution.get("name") or "Unnamed institution")[:200]
        url = str(institution.get("url") or "")[:2048]
        try:
            fetched = fetch_official_source(url)
            existing = db.scalar(select(ResearchEvidence).where(
                ResearchEvidence.conflict_id == conflict_id,
                ResearchEvidence.source_url == url,
                ResearchEvidence.content_hash == fetched["content_hash"],
            ))
            if existing is not None:
                results.append({"institution": name, "status": "unchanged", "evidence_id": existing.id})
                continue
            item = ResearchEvidence(
                conflict_id=conflict_id, category="official_source", claim=fetched["content"],
                source_title=name, source_url=url, publisher=name, reliability=3,
                limitations="Automatically retrieved official-source page. The source's authority does not establish that every statement is complete or correct; inspect date, scope and methodology.",
                source_content=fetched["content"], retrieved_at=fetched["retrieved_at"],
                content_hash=fetched["content_hash"], content_type=fetched["content_type"],
                http_status=fetched["http_status"],
            )
            db.add(item)
            db.flush()
            results.append({"institution": name, "status": "retrieved", "evidence_id": item.id,
                            "content_chars": len(fetched["content"]), "retrieved_at": fetched["retrieved_at"].isoformat()})
            changed = True
        except Exception as exc:
            logger.warning("Institution retrieval failed for conflict_id=%s institution=%s: %s", conflict_id, name, type(exc).__name__)
            results.append({"institution": name, "status": "failed", "reason": str(exc)[:300]})
    if changed:
        db.commit()
        try:
            enqueue_for_all_editions(db, conflict_id)
        except Exception:
            db.rollback()
            logger.exception("Could not queue updated investigation after institutional retrieval")
    else:
        db.rollback()
    return {"conflict_id": conflict_id, "profile_id": profile_id,
            "retrieved": sum(x["status"] == "retrieved" for x in results),
            "unchanged": sum(x["status"] == "unchanged" for x in results),
            "failed": sum(x["status"] == "failed" for x in results), "results": results,
            "note": "Retrieved content is stored with provenance and supplied to AI as untrusted evidence, not treated as verified truth."}
