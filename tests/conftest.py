from pathlib import Path

import pytest
from scrapy.http import HtmlResponse, Request

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://fr.trustpilot.com"


def make_response(fixture: str, url: str, meta: dict | None = None) -> HtmlResponse:
    request = Request(url=url, meta=meta or {})
    return HtmlResponse(
        url=url, request=request, body=(FIXTURES / fixture).read_bytes(), encoding="utf-8"
    )


@pytest.fixture
def page1():
    return make_response("avis_page1.html", f"{BASE}/review/www.exemple-boutique.com")


@pytest.fixture
def page2():
    return make_response("avis_page2.html", f"{BASE}/review/www.exemple-boutique.com?page=2")
