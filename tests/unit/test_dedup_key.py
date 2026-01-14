from libs.data_services_domain.dedup import build_dedup_key


def test_guid_beats_url_and_title():
    k1 = build_dedup_key("Title", "https://example.com/path", "2026-01-01", "src", guid="ABC123")
    k2 = build_dedup_key("Different", "https://example.com/other", "2026-02-02", "src", guid="ABC123")
    assert k1 == k2


def test_url_fallback_when_no_guid():
    k1 = build_dedup_key("Title", "https://example.com/path", "2026-01-01", "src")
    k2 = build_dedup_key("Title", "https://example.com/path", "2026-02-02", "src")
    assert k1 == k2


def test_title_date_bucket_when_no_url():
    k1 = build_dedup_key("Title", None, "2026-01-01", "src")
    k2 = build_dedup_key("Title", None, "2026-01-01", "src")
    assert k1 == k2


def test_missing_published_at_uses_missing_bucket():
    key = build_dedup_key("Title", None, None, "src")
    assert key == "467dc35375ac5532b2a477c133ef8159ef843bba990bdf3b6d2596ac5a67eac2"


def test_guid_normalization_strips_and_lowercases():
    k1 = build_dedup_key("Title", "https://example.com/path", "2026-01-01", "src", guid="  ABC123 ")
    k2 = build_dedup_key("Title", "https://example.com/other", "2026-02-02", "src", guid="abc123")
    assert k1 == k2
