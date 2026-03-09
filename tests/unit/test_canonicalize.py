from libs.data_services_domain.canonicalize import canonicalize_url, get_domain_from_url


def test_canonicalize_strips_tracking_and_sorts():
    url = "https://Example.com/path?b=2&utm_source=ads&a=1&gclid=123"
    canon = canonicalize_url(url)
    assert canon == "https://example.com/path?a=1&b=2"


def test_get_domain_from_url_lowercases():
    url = "HTTPS://Sub.Example.COM/news?id=1"
    assert get_domain_from_url(url) == "sub.example.com"


def test_json_adapter_infers_domain_from_url():
    from libs.data_services_domain.parsing.json_adapter import JsonAdapter

    adapter = JsonAdapter(source_name="test")
    items = [
        {
            "title": "sample",
            "url": "https://NEWS.example.com/path?utm_campaign=x",
            "published_at": "2026-01-01T00:00:00Z",
            "source_name": "src",
            "source_type": "media",
        }
    ]
    parsed = adapter.parse(items)
    assert parsed[0].evidences[0].domain == "news.example.com"


def test_canonicalize_strips_fragment_and_port_default():
    url = "https://example.com:443/path/page?z=9#section"
    canon = canonicalize_url(url)
    assert canon == "https://example.com/path/page?z=9"


def test_canonicalize_keeps_nondefault_port():
    url = "http://example.com:8080/path?a=1"
    canon = canonicalize_url(url)
    assert canon == "http://example.com:8080/path?a=1"


def test_canonicalize_handles_missing_scheme_and_invalid():
    assert canonicalize_url("Example.com/path") == "https://example.com/path"
    assert canonicalize_url("not a url") == ""


def test_canonicalize_strips_http_default_port():
    url = "http://example.com:80/path?a=1"
    canon = canonicalize_url(url)
    assert canon == "http://example.com/path?a=1"
