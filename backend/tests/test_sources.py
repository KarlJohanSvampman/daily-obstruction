from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.api import _assert_public_feed_url


def test_rejects_non_http_feed_urls():
    with pytest.raises(HTTPException) as exc_info:
        _assert_public_feed_url("file:///etc/passwd")
    assert exc_info.value.status_code == 422


def test_rejects_localhost_feed_urls():
    with patch("app.api.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 80))]):
        with pytest.raises(HTTPException) as exc_info:
            _assert_public_feed_url("http://localhost/feed.xml")
    assert exc_info.value.status_code == 422
