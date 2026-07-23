from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser


ALLOWED_ACCESS_MODES = {"official_api", "open_license"}
ALLOWED_TERMS_STATUSES = {"public_endpoint_reviewed", "public_domain", "odbl", "approved"}


class CollectionBlocked(RuntimeError):
    """Raised when a source does not satisfy the repository collection policy."""


@dataclass(frozen=True)
class ScrapeDecision:
    allowed: bool
    reason: str


def validate_source_config(source: dict) -> None:
    if not source.get("enabled", False):
        raise CollectionBlocked(f"Source {source.get('id', '<unknown>')} is disabled")
    if source.get("access_mode") not in ALLOWED_ACCESS_MODES:
        raise CollectionBlocked("Source is not an official API or openly licensed")
    if source.get("terms_status") not in ALLOWED_TERMS_STATUSES:
        raise CollectionBlocked("Reuse terms have not been approved")


def evaluate_scrape_url(
    url: str,
    user_agent: str,
    *,
    terms_approved: bool,
    robots_text: str | None = None,
) -> ScrapeDecision:
    """Evaluate a public HTML URL without bypassing access controls.

    `robots_text` is injectable to keep tests deterministic. In production the
    caller may fetch `/robots.txt` and pass it here.
    """

    if not terms_approved:
        return ScrapeDecision(False, "Site terms have not been approved for automated reuse")

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ScrapeDecision(False, "Only absolute HTTP(S) URLs are accepted")

    if robots_text is None:
        return ScrapeDecision(False, "robots.txt has not been checked")

    parser = RobotFileParser()
    parser.set_url(f"{parsed.scheme}://{parsed.netloc}/robots.txt")
    parser.parse(robots_text.splitlines())
    if not parser.can_fetch(user_agent, url):
        return ScrapeDecision(False, "robots.txt disallows this path")
    return ScrapeDecision(True, "Automated access is allowed by configured policy")

