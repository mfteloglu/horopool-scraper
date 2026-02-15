from __future__ import annotations

import ssl
import time
from dataclasses import dataclass, field
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .utils import canonicalize_url


@dataclass(slots=True)
class HttpClient:
    base_url: str
    timeout: float = 25.0
    retries: int = 3
    backoff_seconds: float = 1.0
    verify_tls: bool = True
    ca_bundle: str | None = None
    user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/121.0.0.0 Safari/537.36 horopool-scraper/0.1"
    )
    ssl_context: ssl.SSLContext = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.ssl_context = self._build_ssl_context()

    def _build_ssl_context(self) -> ssl.SSLContext:
        if not self.verify_tls:
            return ssl._create_unverified_context()
        if self.ca_bundle:
            return ssl.create_default_context(cafile=self.ca_bundle)

        # If certifi exists, prefer its CA bundle in environments missing OS roots.
        try:
            import certifi  # type: ignore

            return ssl.create_default_context(cafile=certifi.where())
        except Exception:
            return ssl.create_default_context()

    def build_url(self, path_or_url: str, params: dict[str, str | int | float | None] | None = None) -> str:
        url = canonicalize_url(self.base_url, path_or_url)
        if not params:
            return url

        cleaned: list[tuple[str, str]] = []
        for key, value in params.items():
            if value is None:
                continue
            cleaned.append((key, str(value)))

        if not cleaned:
            return url

        sep = "&" if "?" in url else "?"
        return f"{url}{sep}{urlencode(cleaned)}"

    def get_text(self, path_or_url: str, params: dict[str, str | int | float | None] | None = None) -> str:
        url = self.build_url(path_or_url, params=params)

        last_exc: Exception | None = None
        for attempt in range(1, self.retries + 1):
            req = Request(
                url,
                headers={
                    "User-Agent": self.user_agent,
                    "Accept": "text/html,application/xhtml+xml",
                    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
                    "Cache-Control": "no-cache",
                },
            )
            try:
                with urlopen(req, timeout=self.timeout, context=self.ssl_context) as response:
                    charset = response.headers.get_content_charset() or "utf-8"
                    return response.read().decode(charset, errors="replace")
            except HTTPError as exc:
                last_exc = exc
                # Retry on transient 5xx and 429; fail quickly for others.
                if exc.code not in {429, 500, 502, 503, 504}:
                    raise
            except URLError as exc:
                if _is_cert_verification_error(exc):
                    raise RuntimeError(
                        "TLS certificate verification failed. "
                        "Either provide a trust store with --ca-bundle /path/to/ca.pem "
                        "or run with --insecure (not recommended for production)."
                    ) from exc
                last_exc = exc

            if attempt < self.retries:
                time.sleep(self.backoff_seconds * attempt)

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("Unexpected HTTP failure")


def _is_cert_verification_error(exc: URLError) -> bool:
    reason = getattr(exc, "reason", None)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return True
    text = str(exc).upper()
    return "CERTIFICATE_VERIFY_FAILED" in text
