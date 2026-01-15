import pytest
from pydantic import ValidationError

from libs.schemas.ingest import RssFeedIn, RssItemIn


def test_rss_item_requires_title_and_url():
    with pytest.raises(ValidationError):
        RssItemIn(
            title="",
            url="not-a-url",
            source_name="s",
            source_type="media",
        )


def test_feed_requires_items():
    with pytest.raises(ValidationError):
        RssFeedIn(items=[])
