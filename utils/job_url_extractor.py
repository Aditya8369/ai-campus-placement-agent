"""
Job Description URL Extractor with Server-Side Request Forgery (SSRF) Protection (#689).
========================================================================================
Enables students to import job posting text directly from a URL instead of copying
and pasting manual page clutter (navigation menus, cookie banners, similar jobs, etc.).

Security & Reliability Controls:
1. SSRF Prevention:
   - Restricts schemes strictly to http and https.
   - Resolves DNS and blocks private (RFC 1918), loopback (127.0.0.0/8, ::1),
     link-local (169.254.0.0/16, fe80::/10), carrier-grade NAT (100.64.0.0/10),
     multicast, reserved, and unspecified addresses.
   - Pins each connection to a validated public IP while preserving HTTP Host and TLS identity.
   - Validates every redirect destination and disables environment-configured proxies.
   - Allows only standard HTTP(S) ports (80 and 443).
2. Resource Limits:
   - Enforces a short connect/read timeout (default 8 seconds total).
   - Enforces a strict maximum download size (default 2 MB) via Content-Length and stream chunks.
   - Enforces a maximum redirect limit (default 5 hops).
3. Lightweight Content Extraction:
   - Strips non-content tags (script, style, noscript, iframe, svg, nav, footer, header, form, modal).
   - Identifies primary job content containers using semantic heuristics and standard job board selectors.
   - Normalizes text formatting (headings, bullet points, paragraph breaks) while discarding clutter.
   - Provides clear, actionable user messages when anti-bot protections or extraction issues occur.
"""

from __future__ import annotations

import ipaddress
import logging
import re
import socket
import threading
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)

# Security and Resource Limits
MAX_DOWNLOAD_SIZE: int = 2 * 1024 * 1024  # 2 MB maximum HTML download size
MAX_REDIRECTS: int = 5
DEFAULT_CONNECT_TIMEOUT: float = 3.0
DEFAULT_READ_TIMEOUT: float = 5.0
DEFAULT_TIMEOUT: Tuple[float, float] = (DEFAULT_CONNECT_TIMEOUT, DEFAULT_READ_TIMEOUT)
MAX_EXTRACTED_CHARS: int = 15000  # Matches platform analysis text length limit
MIN_EXTRACTED_CHARS: int = 50

ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})


class JobURLExtractionError(Exception):
    """Base error raised when fetching or extracting a job posting fails."""
    pass


class SSRFSecurityError(JobURLExtractionError):
    """Raised when a request is blocked due to SSRF safety policies."""
    pass


_LAZY_TRANSPORT_NAMES = frozenset(
    {
        "create_connection",
        "_PinnedHTTPConnection",
        "_PinnedHTTPSConnection",
        "_PinnedHTTPConnectionPool",
        "_PinnedHTTPSConnectionPool",
        "_PinnedAddressAdapter",
    }
)


def _ensure_pinned_transport_loaded() -> None:
    """Lazily import requests/urllib3 and construct pinned transport classes (#2319)."""
    if "_PinnedAddressAdapter" in globals():
        return

    from requests.adapters import HTTPAdapter
    from requests.packages.urllib3.connection import HTTPConnection, HTTPSConnection
    from requests.packages.urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
    from requests.packages.urllib3.exceptions import NewConnectionError
    from requests.packages.urllib3.util.connection import create_connection as _urllib3_create_connection

    globals().setdefault("create_connection", _urllib3_create_connection)

    def _connect_to_pinned_address(
        connection: Any,
        addresses: Tuple[str, ...],
    ) -> socket.socket:
        """Try validated addresses without resolving the hostname again."""
        conn_factory = globals()["create_connection"]
        last_error: Optional[OSError] = None
        for address in addresses:
            try:
                sock: socket.socket = conn_factory(
                    (address, connection.port),
                    timeout=connection.timeout,
                    source_address=connection.source_address,
                    socket_options=connection.socket_options,
                )
                return sock
            except OSError as exc:
                last_error = exc

        raise NewConnectionError(
            connection, "Could not connect to any validated public address."
        ) from last_error

    class _PinnedHTTPConnection(HTTPConnection):
        """HTTP connection that uses pinned DNS results."""

        def __init__(self, *args: Any, pinned_addresses: Tuple[str, ...], **kwargs: Any) -> None:
            self._pinned_addresses = pinned_addresses
            super().__init__(*args, **kwargs)

        def _new_conn(self) -> socket.socket:
            """Create a socket to a validated IP address."""
            return _connect_to_pinned_address(self, self._pinned_addresses)

    class _PinnedHTTPSConnection(HTTPSConnection):
        """HTTPS connection that uses pinned DNS results and the origin TLS name."""

        def __init__(self, *args: Any, pinned_addresses: Tuple[str, ...], **kwargs: Any) -> None:
            self._pinned_addresses = pinned_addresses
            super().__init__(*args, **kwargs)

        def _new_conn(self) -> socket.socket:
            """Create a socket to a validated IP address."""
            return _connect_to_pinned_address(self, self._pinned_addresses)

    class _PinnedHTTPConnectionPool(HTTPConnectionPool):
        """HTTP pool using the pinned connection implementation."""

        ConnectionCls = _PinnedHTTPConnection

    class _PinnedHTTPSConnectionPool(HTTPSConnectionPool):
        """HTTPS pool using the pinned connection implementation."""

        ConnectionCls = _PinnedHTTPSConnection

    class _PinnedAddressAdapter(HTTPAdapter):
        """Connect only to IP addresses already checked by the URL safety validator."""

        def __init__(self) -> None:
            super().__init__(max_retries=0)
            self._addresses: Dict[Tuple[str, str, int], Tuple[str, ...]] = {}
            self._addresses_lock = threading.Lock()
            self._pools: List[Any] = []

        def pin(self, url: str, addresses: Tuple[str, ...]) -> None:
            """Associate a validated address set with one URL origin."""
            parsed = urllib.parse.urlsplit(url)
            origin = _origin_key(parsed)
            with self._addresses_lock:
                self._addresses[origin] = addresses

        def get_connection(self, url: str, proxies: Optional[Dict[str, str]] = None) -> Any:
            """Build a direct connection pool for the validated origin."""
            if proxies and any(proxies.values()):
                raise SSRFSecurityError("Proxy connections are not supported for URL extraction.")

            parsed = urllib.parse.urlsplit(url)
            origin = _origin_key(parsed)
            with self._addresses_lock:
                addresses = self._addresses.get(origin)

            if not addresses:
                raise SSRFSecurityError("The destination was not validated for this request.")

            scheme, hostname, port = origin
            pool_class = _PinnedHTTPSConnectionPool if scheme == "https" else _PinnedHTTPConnectionPool
            pool_options: Dict[str, Any] = {
                "host": hostname,
                "port": port,
                "pinned_addresses": addresses,
            }
            if scheme == "https":
                pool_options["server_hostname"] = hostname
                pool_options["assert_hostname"] = hostname
            pool = pool_class(**pool_options)
            with self._addresses_lock:
                self._pools.append(pool)
            return pool

        def get_connection_with_tls_context(
            self,
            request: Any,
            verify: Union[bool, str],
            proxies: Optional[Dict[str, str]] = None,
            cert: Optional[Union[str, Tuple[str, str]]] = None,
        ) -> Any:
            """Return the pinned pool through the current Requests adapter API."""
            if not request.url:
                raise SSRFSecurityError("The request URL is missing.")
            return self.get_connection(request.url, proxies)

        def close(self) -> None:
            """Close the per-request connection pools owned by this adapter."""
            with self._addresses_lock:
                pools, self._pools = self._pools, []
            for pool in pools:
                pool.close()
            super().close()

    globals()["_PinnedHTTPConnection"] = _PinnedHTTPConnection
    globals()["_PinnedHTTPSConnection"] = _PinnedHTTPSConnection
    globals()["_PinnedHTTPConnectionPool"] = _PinnedHTTPConnectionPool
    globals()["_PinnedHTTPSConnectionPool"] = _PinnedHTTPSConnectionPool
    globals()["_PinnedAddressAdapter"] = _PinnedAddressAdapter


def __getattr__(name: str) -> Any:
    if name in _LAZY_TRANSPORT_NAMES:
        _ensure_pinned_transport_loaded()
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _normalize_hostname(hostname: str) -> str:
    """Return a canonical IP literal or IDNA hostname for validation and transport."""
    try:
        return ipaddress.ip_address(hostname).compressed.lower()
    except ValueError:
        try:
            normalized = hostname.rstrip(".").encode("idna").decode("ascii").lower()
        except UnicodeError as exc:
            raise JobURLExtractionError("The URL contains an invalid hostname.") from exc
        if not normalized:
            raise JobURLExtractionError("Invalid URL: missing host address.")
        return normalized


def _origin_key(parsed: urllib.parse.SplitResult) -> Tuple[str, str, int]:
    """Normalize a parsed URL into its scheme, host, and effective port."""
    scheme = parsed.scheme.lower()
    hostname = parsed.hostname
    if not hostname:
        raise JobURLExtractionError("Invalid URL: missing host address.")
    normalized_hostname = _normalize_hostname(hostname)
    try:
        port = parsed.port
    except ValueError as exc:
        raise JobURLExtractionError("The URL contains an invalid port.") from exc
    return scheme, normalized_hostname, port or (443 if scheme == "https" else 80)


def _host_header(url: str) -> str:
    """Build the Host header from the normalized origin, including non-default ports."""
    parsed = urllib.parse.urlsplit(url)
    scheme, hostname, port = _origin_key(parsed)
    host_value = f"[{hostname}]" if ":" in hostname else hostname
    default_port = 443 if scheme == "https" else 80
    return host_value if port == default_port else f"{host_value}:{port}"


def is_ip_blocked(ip: Union[ipaddress.IPv4Address, ipaddress.IPv6Address]) -> Tuple[bool, str]:
    """
    Evaluates whether an IP address belongs to a restricted, private, loopback,
    or link-local address range.

    Returns:
        (is_blocked: bool, reason: str)
    """
    if ip.is_loopback:
        return True, "Loopback addresses (e.g. 127.0.0.1, ::1) are not allowed."
    if ip.is_private:
        return True, "Private internal network addresses are not allowed."
    if ip.is_link_local:
        return True, "Link-local addresses (e.g. 169.254.x.x, fe80::) are not allowed."
    if ip.is_multicast:
        return True, "Multicast addresses are not allowed."
    if ip.is_reserved:
        return True, "Reserved network addresses are not allowed."
    if ip.is_unspecified:
        return True, "Unspecified network addresses (0.0.0.0, ::) are not allowed."

    # In IPv6, unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return is_ip_blocked(ip.ipv4_mapped)

    # Global reachability check
    if hasattr(ip, "is_global") and not ip.is_global:
        return True, "Non-global internet addresses are not allowed."

    return False, ""


def _parse_and_validate_url(url: str) -> Tuple[str, str, int]:
    """Validate URL syntax and return the hostname and effective port."""
    if not url or not isinstance(url, str):
        raise JobURLExtractionError("Please provide a valid URL string.")

    cleaned_url = url.strip()
    if not cleaned_url:
        raise JobURLExtractionError("URL cannot be empty.")
    if any(ord(char) < 32 or ord(char) == 127 for char in cleaned_url) or "\\" in cleaned_url:
        raise JobURLExtractionError("The URL contains invalid characters.")

    try:
        parsed = urllib.parse.urlsplit(cleaned_url)
    except ValueError as exc:
        raise JobURLExtractionError("Malformed URL.") from exc

    scheme = (parsed.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise SSRFSecurityError(
            f"Only HTTP and HTTPS links are allowed (received '{scheme}://'). "
            "Please provide a public web URL."
        )

    if parsed.username is not None or parsed.password is not None:
        raise SSRFSecurityError("URLs containing user information are not allowed.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise JobURLExtractionError("Invalid URL: missing host address.")

    clean_host = _normalize_hostname(hostname)

    # Explicit hostname blocklist
    if clean_host in ("localhost", "metadata.google.internal", "instance-data") or clean_host.endswith(
        (".localhost", ".local", ".internal")
    ):
        raise SSRFSecurityError(f"Access to '{hostname}' is blocked for security reasons.")

    # Check for port restrictions
    try:
        port = parsed.port
    except ValueError as exc:
        raise JobURLExtractionError("The URL contains an invalid port.") from exc
    if port == 0:
        raise JobURLExtractionError("The URL contains an invalid port.")
    if port is not None and port not in (80, 443):
        raise SSRFSecurityError(
            f"Access to port {port} is blocked for security reasons. "
            "Only standard web ports are permitted."
        )

    return hostname, clean_host, port or (443 if scheme == "https" else 80)


def _check_integer_ip_notation(hostname: str, clean_host: str) -> None:
    """Reject legacy integer and hexadecimal representations of blocked IPv4s."""
    try:
        int_ip = int(clean_host, 0)
        parsed_from_int = ipaddress.IPv4Address(int_ip)
    except (ValueError, OverflowError):
        return

    blocked, reason = is_ip_blocked(parsed_from_int)
    if blocked:
        raise SSRFSecurityError(f"Access to '{hostname}' ({parsed_from_int}) is blocked: {reason}")


def _validate_resolved_addresses(hostname: str, addr_info: List[Tuple[Any, ...]]) -> Tuple[str, ...]:
    """Reject unsafe DNS answers and return deduplicated public IP literals."""
    validated_addresses: List[str] = []
    for entry in addr_info:
        ip_str = entry[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise SSRFSecurityError(f"Invalid resolved IP address: {ip_str}") from exc
        blocked, reason = is_ip_blocked(ip)
        if blocked:
            raise SSRFSecurityError(
                f"Host '{hostname}' resolves to a restricted address ({ip_str}): {reason}"
            )
        normalized_ip = ip.compressed
        if normalized_ip not in validated_addresses:
            validated_addresses.append(normalized_ip)

    if not validated_addresses:
        raise JobURLExtractionError(f"No IP address found for host '{hostname}'.")
    return tuple(validated_addresses)


def _resolve_public_addresses(hostname: str, clean_host: str, port: int) -> Tuple[str, ...]:
    """Resolve a host once and validate every resulting address."""
    _check_integer_ip_notation(hostname, clean_host)
    try:
        direct_ip = ipaddress.ip_address(clean_host)
    except ValueError:
        direct_ip = None
    if direct_ip is not None:
        blocked, reason = is_ip_blocked(direct_ip)
        if blocked:
            raise SSRFSecurityError(f"Access to IP address '{hostname}' is blocked: {reason}")
        return (direct_ip.compressed,)

    try:
        addr_info = socket.getaddrinfo(
            clean_host,
            port,
            type=socket.SOCK_STREAM,
            proto=socket.IPPROTO_TCP,
        )
    except socket.gaierror as exc:
        raise JobURLExtractionError(
            f"Could not resolve host '{hostname}'. Please verify the URL or copy and paste the job description text manually."
        ) from exc
    except OSError as exc:
        raise JobURLExtractionError(
            f"DNS lookup failed for '{hostname}'. Please verify the URL or copy and paste the job description text manually."
        ) from exc

    if not addr_info:
        raise JobURLExtractionError(f"No IP address found for host '{hostname}'.")
    return _validate_resolved_addresses(hostname, addr_info)


def validate_url_safety(url: str) -> Tuple[str, ...]:
    """
    Validate the URL and return only public IPs, which the transport pins to.

    Raises:
        SSRFSecurityError: If the URL or its resolved target is blocked.
        JobURLExtractionError: If URL format or DNS resolution is invalid.
    """
    hostname, clean_host, port = _parse_and_validate_url(url)
    return _resolve_public_addresses(hostname, clean_host, port)


def _send_validated_request(
    session: requests.Session,
    adapter: Optional[_PinnedAddressAdapter],
    url: str,
    headers: Dict[str, str],
    timeout: Union[float, Tuple[float, float]],
) -> requests.Response:
    """Validate and perform one request using the pinned transport."""
    import requests

    addresses = validate_url_safety(url)
    if adapter is not None:
        adapter.pin(url, addresses)

    request_headers = dict(headers)
    request_headers["Host"] = _host_header(url)
    try:
        return session.get(
            url,
            headers=request_headers,
            timeout=timeout,
            stream=True,
            allow_redirects=False,
            verify=True,
        )
    except requests.exceptions.Timeout as exc:
        raise JobURLExtractionError(
            "Connection timed out while fetching the job page. The website might be slow or blocking automated access. "
            "Please copy and paste the job description text manually."
        ) from exc
    except requests.exceptions.SSLError as exc:
        raise JobURLExtractionError(
            f"Secure connection (SSL/TLS) failed: {exc}. Please copy and paste the job description text manually."
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise JobURLExtractionError(
            f"Failed to connect to the job site: {exc}. Please copy and paste the job description text manually."
        ) from exc


def _redirect_target(
    response: requests.Response,
    current_url: str,
    redirect_count: int,
    max_redirects: int,
) -> Tuple[Optional[str], int]:
    """Close a redirect response and return its next URL, if present."""
    if not (response.is_redirect or response.status_code in (301, 302, 303, 307, 308)):
        return None, redirect_count

    redirect_count += 1
    if redirect_count > max_redirects:
        response.close()
        raise JobURLExtractionError(
            f"Too many redirects encountered (maximum allowed is {max_redirects}). "
            "Please copy and paste the job description text manually."
        )

    location = response.headers.get("Location")
    if not location:
        response.close()
        raise JobURLExtractionError(
            "Redirect encountered without a Location header. "
            "Please copy and paste the job description text manually."
        )

    try:
        target_url = urllib.parse.urljoin(current_url, location)
    except ValueError as exc:
        response.close()
        raise JobURLExtractionError("The redirect contains an invalid URL.") from exc
    response.close()
    return target_url, redirect_count


def _request_final_response(
    session: requests.Session,
    adapter: Optional[_PinnedAddressAdapter],
    url: str,
    headers: Dict[str, str],
    timeout: Union[float, Tuple[float, float]],
    max_redirects: int,
) -> requests.Response:
    """Follow redirects manually, validating and pinning every destination."""
    current_url = url.strip()
    redirect_count = 0
    while True:
        response = _send_validated_request(session, adapter, current_url, headers, timeout)
        target_url, redirect_count = _redirect_target(
            response, current_url, redirect_count, max_redirects
        )
        if target_url is None:
            return response
        current_url = target_url


def _read_html_response(response: requests.Response, max_download_size: int) -> str:
    """Validate response metadata and read HTML within the configured byte limit."""
    if response.status_code in (401, 403, 429):
        raise JobURLExtractionError(
            f"The job posting site restricted automated access (HTTP {response.status_code}). "
            "Please copy and paste the job description text manually."
        )
    if response.status_code != 200:
        raise JobURLExtractionError(
            f"Failed to fetch job page (HTTP {response.status_code}). "
            "Please check the URL or copy and paste the job description text manually."
        )

    content_type = (response.headers.get("Content-Type") or "").lower()
    if not ("text/html" in content_type or "application/xhtml+xml" in content_type):
        raise JobURLExtractionError(
            f"The URL did not return an HTML web page (received '{content_type or 'unknown format'}'). "
            "Please copy and paste the job description text manually."
        )

    content_length = response.headers.get("Content-Length")
    if content_length:
        try:
            length_int = int(content_length)
            if length_int > max_download_size:
                raise JobURLExtractionError(
                    f"The webpage is too large ({length_int // 1024} KB exceeds limit of "
                    f"{max_download_size // 1024} KB). Please copy and paste the job description "
                    "text manually."
                )
        except ValueError:
            pass

    chunks: List[bytes] = []
    total_downloaded = 0
    for chunk in response.iter_content(chunk_size=8192):
        if not chunk:
            continue
        total_downloaded += len(chunk)
        if total_downloaded > max_download_size:
            raise JobURLExtractionError(
                f"The webpage exceeded the maximum download size ({max_download_size // 1024} KB). "
                "Please copy and paste the job description text manually."
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    encoding = response.encoding or "utf-8"
    try:
        return raw_bytes.decode(encoding, errors="replace")
    except (LookupError, UnicodeError):
        return raw_bytes.decode("utf-8", errors="replace")


def fetch_job_page_html(
    url: str,
    timeout: Union[float, Tuple[float, float]] = DEFAULT_TIMEOUT,
    max_download_size: int = MAX_DOWNLOAD_SIZE,
    max_redirects: int = MAX_REDIRECTS,
    session: Optional[requests.Session] = None,
) -> str:
    """
    Fetches the HTML of a job posting URL while strictly enforcing SSRF defenses,
    short timeouts, download byte ceilings, and redirect IP verification.

    Returns:
        Decoded HTML string of the webpage.
    """
    import requests

    adapter_cls = globals().get("_PinnedAddressAdapter") or __getattr__("_PinnedAddressAdapter")

    if session is not None and not isinstance(session, requests.Session):
        raise JobURLExtractionError(
            "A requests.Session is required to fetch URLs with SSRF protection."
        )

    owns_session = session is None
    active_session = session if session is not None else requests.Session()
    pinned_adapter: Optional[_PinnedAddressAdapter] = None
    old_adapters: Optional[Dict[str, Any]] = None
    old_trust_env: Optional[bool] = None

    if isinstance(active_session, requests.Session):
        pinned_adapter = adapter_cls()
        old_adapters = active_session.adapters.copy()
        old_trust_env = active_session.trust_env
        active_session.trust_env = False
        active_session.adapters.clear()
        active_session.mount("http://", pinned_adapter)
        active_session.mount("https://", pinned_adapter)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate",
    }

    response: Optional[requests.Response] = None
    try:
        response = _request_final_response(
            active_session,
            pinned_adapter,
            url,
            headers,
            timeout,
            max_redirects,
        )
        return _read_html_response(response, max_download_size)
    finally:
        if response is not None:
            response.close()
        if pinned_adapter is not None:
            if owns_session:
                active_session.close()
            else:
                active_session.adapters.clear()
                active_session.adapters.update(old_adapters or {})
                active_session.trust_env = bool(old_trust_env)
                pinned_adapter.close()


def extract_job_text_from_html(html_content: str, max_length: int = MAX_EXTRACTED_CHARS) -> Dict[str, Any]:
    """
    Extracts and normalizes the core job description from an HTML document using
    a lightweight readability approach:
    - Strips scripts, styles, forms, navigation bars, headers, footers, and cookie banners.
    - Locates the main job content container using semantic tags and common job selectors.
    - Preserves headings, bulleted lists, and paragraph formatting.
    - Returns structured output with text and extracted title/company hints.
    """
    if not html_content or not isinstance(html_content, str):
        raise JobURLExtractionError(
            "Received empty HTML content. Please copy and paste the job description text manually."
        )

    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html_content, "html.parser")

    # Extract preliminary metadata hints before stripping tags
    page_title = (soup.title.string or "").strip() if soup.title else ""
    first_h1 = soup.find("h1")
    role_hint = first_h1.get_text(strip=True) if first_h1 else ""

    company_hint = ""
    if page_title:
        # Heuristic: titles often formatted like "Software Engineer - Google | Careers"
        parts = re.split(r"[-–|•:]", page_title)
        if len(parts) >= 2:
            p0 = parts[0].strip()
            p1 = parts[1].strip()
            if not role_hint:
                role_hint = p0
            # Common company position in title
            if "job" not in p1.lower() and "career" not in p1.lower() and len(p1) < 40:
                company_hint = p1

    # Remove non-content and clutter tags
    clutter_tags = [
        "script", "style", "noscript", "iframe", "svg", "canvas", "header",
        "footer", "nav", "form", "aside", "menu", "template", "dialog",
        "button", "input", "textarea", "select", "meta", "link"
    ]
    for tag_name in clutter_tags:
        for element in list(soup.find_all(tag_name)):
            element.decompose()

    # Remove banner and cookie notice clutter elements
    clutter_pattern = re.compile(
        r"(cookie|consent|banner|sidebar|navbar|site-header|site-footer|modal|popup|social|share|advertisement|promo)",
        re.I,
    )
    job_safelist = re.compile(
        r"(job|posting|description|detail|requirement|qualification|responsibilit)",
        re.I,
    )
    for element in list(soup.find_all(True)):
        if not hasattr(element, "attrs") or element.attrs is None:
            continue
        if element.name in ("body", "html", "main"):
            continue
        classes_raw = element.attrs.get("class", "")
        classes = " ".join(classes_raw) if isinstance(classes_raw, list) else str(classes_raw)
        element_id = str(element.attrs.get("id", ""))
        combined = f"{classes} {element_id}"
        if clutter_pattern.search(combined) and not job_safelist.search(combined):
            element.decompose()

    # Search for job description container
    job_container = (
        soup.find(attrs={"id": re.compile(r"job[-_]?(description|details|post|overview|content)", re.I)})
        or soup.find(class_=re.compile(r"job[-_]?(description|details|post|overview|content)|description__text|jobsearch-JobComponent-description", re.I))
        or soup.find("main")
        or soup.find("article")
        or soup.find(attrs={"role": "main"})
        or soup.body
        or soup
    )

    # Format semantic blocks inside container for readable text representation
    for h in list(job_container.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])):
        h.insert_before("\n\n")
        h.insert_after("\n")

    for li in list(job_container.find_all("li")):
        li.insert_before("\n• ")
        li.insert_after("\n")

    for p in list(job_container.find_all(["p", "div", "section", "article", "blockquote"])):
        p.insert_before("\n")
        p.insert_after("\n")

    for br in list(job_container.find_all("br")):
        br.replace_with("\n")

    # Extract text and normalize line breaks and spacing
    raw_text = job_container.get_text()
    raw_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")

    cleaned_lines: List[str] = []
    consecutive_empty = 0
    for line in raw_text.splitlines():
        trimmed = line.strip()
        if trimmed:
            consecutive_empty = 0
            cleaned_lines.append(trimmed)
        else:
            consecutive_empty += 1
            if consecutive_empty <= 1 and cleaned_lines:
                cleaned_lines.append("")

    extracted_text = "\n".join(cleaned_lines).strip()

    # Verify extracted text meets minimum threshold
    if len(extracted_text) < MIN_EXTRACTED_CHARS:
        raise JobURLExtractionError(
            "Could not extract sufficient job description text from this page (the site may load content dynamically with JavaScript). "
            "Please copy and paste the job description text manually."
        )

    # Enforce maximum text length
    if len(extracted_text) > max_length:
        extracted_text = extracted_text[:max_length].rstrip() + "\n\n[... truncated to maximum length ...]"

    return {
        "status": "success",
        "job_description": extracted_text,
        "character_count": len(extracted_text),
        "title": role_hint,
        "company": company_hint,
    }


def extract_job_description_from_url(
    url: str,
    timeout: Union[float, Tuple[float, float]] = DEFAULT_TIMEOUT,
    max_download_size: int = MAX_DOWNLOAD_SIZE,
    max_redirects: int = MAX_REDIRECTS,
    session: Optional[requests.Session] = None,
) -> Dict[str, Any]:
    """
    High-level entry point:
    1. Validates URL safety and SSRF restrictions.
    2. Fetches public HTML content safely.
    3. Extracts and cleans main job description text.

    Returns dict containing status, job_description, character_count, and metadata hints.
    """
    html = fetch_job_page_html(
        url=url,
        timeout=timeout,
        max_download_size=max_download_size,
        max_redirects=max_redirects,
        session=session,
    )
    result = extract_job_text_from_html(html)
    result["url"] = url.strip()
    return result
