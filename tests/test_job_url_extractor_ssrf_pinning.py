import io
import socket
from unittest.mock import MagicMock, patch

import pytest
import requests
from requests.packages.urllib3 import HTTPResponse
from requests.adapters import HTTPAdapter

from utils.job_url_extractor import (
    JobURLExtractionError,
    SSRFSecurityError,
    _PinnedAddressAdapter,
    _PinnedHTTPConnectionPool,
    _PinnedHTTPSConnectionPool,
    fetch_job_page_html,
    validate_url_safety,
)


def test_rejects_local_and_non_web_destinations():
    for url in (
        "http://localhost/",
        "http://127.0.0.1/",
        "http://10.0.0.1/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[fe80::1]/",
        "file:///etc/passwd",
        "http://user@public.example/",
    ):
        with pytest.raises(SSRFSecurityError):
            validate_url_safety(url)

    for url in ("http://public.example:0/", "http://public.example:not-a-port/"):
        with pytest.raises(JobURLExtractionError):
            validate_url_safety(url)


def test_rejects_nonstandard_ports_and_accepts_standard_web_ports():
    public_answer = (
        socket.AF_INET,
        socket.SOCK_STREAM,
        socket.IPPROTO_TCP,
        "",
        ("93.184.216.34", 80),
    )
    with patch("utils.job_url_extractor.socket.getaddrinfo", return_value=[public_answer]):
        for url in (
            "http://public.example:8080/",
            "http://public.example:8443/",
            "https://public.example:5000/",
        ):
            with pytest.raises(SSRFSecurityError):
                validate_url_safety(url)

        assert validate_url_safety("http://public.example/") == ("93.184.216.34",)
        assert validate_url_safety("https://public.example:443/") == ("93.184.216.34",)


def test_rejects_dns_answers_containing_a_private_address():
    answers = [
        (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 80)),
        (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("127.0.0.1", 80)),
    ]

    with patch("utils.job_url_extractor.socket.getaddrinfo", return_value=answers):
        with pytest.raises(SSRFSecurityError):
            validate_url_safety("http://public.example/")


def test_fetch_connects_to_the_validated_ip_without_a_second_dns_lookup():
    answers = [
        (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 80))
    ]
    request_pool_hosts = []

    def fake_urlopen(pool, method, url, **kwargs):
        request_pool_hosts.append(
            (pool.host, pool.conn_kw["pinned_addresses"], kwargs["headers"]["Host"])
        )
        return HTTPResponse(
            body=io.BytesIO(b"<html>public job page</html>"),
            status=200,
            headers={"Content-Type": "text/html"},
            preload_content=False,
        )

    with patch("utils.job_url_extractor.socket.getaddrinfo", return_value=answers) as resolver:
        with patch.object(_PinnedHTTPConnectionPool, "urlopen", fake_urlopen):
            body = fetch_job_page_html("http://public.example/jobs/1")

    assert body == "<html>public job page</html>"
    assert resolver.call_count == 1
    assert request_pool_hosts == [
        ("public.example", ("93.184.216.34",), "public.example")
    ]


def test_https_pool_preserves_hostname_for_tls_and_pins_public_ip():
    adapter = _PinnedAddressAdapter()
    adapter.pin("https://careers.example/jobs", ("93.184.216.34",))

    pool = adapter.get_connection("https://careers.example/jobs")

    assert isinstance(pool, _PinnedHTTPSConnectionPool)
    assert pool.host == "careers.example"
    assert pool.conn_kw["pinned_addresses"] == ("93.184.216.34",)
    assert pool.conn_kw["server_hostname"] == "careers.example"
    assert pool.assert_hostname == "careers.example"


def test_adapter_rejects_proxies():
    adapter = _PinnedAddressAdapter()
    adapter.pin("http://careers.example/jobs", ("93.184.216.34",))

    with pytest.raises(SSRFSecurityError):
        adapter.get_connection(
            "http://careers.example/jobs",
            proxies={"http": "http://127.0.0.1:8080"},
        )


def test_connection_socket_targets_only_a_validated_ip():
    adapter = _PinnedAddressAdapter()
    adapter.pin("http://careers.example/jobs", ("93.184.216.34",))
    pool = adapter.get_connection("http://careers.example/jobs")

    with patch("utils.job_url_extractor.create_connection", return_value=MagicMock()) as connect:
        connection = pool._new_conn()
        connection._new_conn()

    assert connect.call_args.args[0] == ("93.184.216.34", 80)


def test_supplied_session_cannot_use_a_more_specific_unpinned_adapter():
    url = "http://careers.example/jobs"
    session = requests.Session()
    custom_adapter = HTTPAdapter()
    session.mount("http://careers.example/", custom_adapter)

    response = MagicMock()
    response.status_code = 200
    response.headers = {"Content-Type": "text/html"}
    response.encoding = "utf-8"
    response.iter_content.return_value = [b"<html>public job page</html>"]
    selected_adapters = []

    def fake_request(active_session, *args):
        selected_adapters.append(active_session.get_adapter(url))
        return response

    with patch(
        "utils.job_url_extractor.validate_url_safety",
        return_value=("93.184.216.34",),
    ):
        with patch(
            "utils.job_url_extractor._request_final_response",
            side_effect=fake_request,
        ):
            assert fetch_job_page_html(url, session=session) == "<html>public job page</html>"

    assert len(selected_adapters) == 1
    assert isinstance(selected_adapters[0], _PinnedAddressAdapter)
    assert session.get_adapter(url) is custom_adapter


def test_fetch_revalidates_redirect_destination_before_connecting():
    session = requests.Session()
    redirect = MagicMock()
    redirect.status_code = 302
    redirect.is_redirect = True
    redirect.headers = {"Location": "http://internal.example/admin"}
    session.get = MagicMock(return_value=redirect)

    public_answer = (
        socket.AF_INET,
        socket.SOCK_STREAM,
        socket.IPPROTO_TCP,
        "",
        ("93.184.216.34", 80),
    )
    private_answer = (
        socket.AF_INET,
        socket.SOCK_STREAM,
        socket.IPPROTO_TCP,
        "",
        ("127.0.0.1", 80),
    )
    with patch(
        "utils.job_url_extractor.socket.getaddrinfo",
        side_effect=[[public_answer], [private_answer]],
    ) as resolver:
        with pytest.raises(SSRFSecurityError):
            fetch_job_page_html("http://public.example/start", session=session)

    assert session.get.call_count == 1
    assert resolver.call_count == 2
    redirect.close.assert_called_once()


def test_rejects_non_requests_session_objects():
    with pytest.raises(JobURLExtractionError, match="requests.Session is required"):
        fetch_job_page_html("http://public.example/jobs", session=MagicMock())
