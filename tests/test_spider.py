from pathlib import Path

import pytest
import scrapy
from scrapy.settings import Settings

from avisionnaire.spiders.avis import AvisSpider, load_companies
from conftest import BASE, make_response

ROOT = Path(__file__).resolve().parent.parent


def make_spider(**kwargs):
    spider = AvisSpider(**kwargs)
    spider.settings = Settings({
        "AVIS_BASE_URL": BASE,
        "AVIS_ENTREPRISES_FILE": str(ROOT / "config" / "entreprises.yaml"),
        "AVIS_MAX_PAGES": 3,
    })
    return spider


def test_load_companies_reads_repo_config():
    companies = load_companies(ROOT / "config" / "entreprises.yaml")
    assert {"domain": "www.fnac.com", "sector": "culture et high-tech"} in companies


def test_load_companies_rejects_bad_file(tmp_path):
    f = tmp_path / "e.yaml"
    f.write_text("entreprises:\n  - secteur: mode\n", encoding="utf-8")
    with pytest.raises(ValueError, match="domaine"):
        load_companies(f)


def test_start_requests_one_per_company():
    urls = [r.url for r in make_spider().start_requests()]
    assert f"{BASE}/review/www.cdiscount.com?languages=all" in urls
    assert len(urls) == 4


def test_start_requests_filter():
    reqs = list(make_spider(entreprises="www.fnac.com, www.darty.com").start_requests())
    assert sorted(r.cb_kwargs["company"]["domain"] for r in reqs) == ["www.darty.com", "www.fnac.com"]


def test_parse_first_page_yields_company_reviews_and_next():
    spider = make_spider()
    list(spider.start_requests())  # initialise max_pages
    response = make_response("avis_page1.html", f"{BASE}/review/www.exemple-boutique.com")
    out = list(spider.parse(response, company={"domain": "www.exemple-boutique.com", "sector": "mode"}, page=1))
    company = [o for o in out if isinstance(o, dict) and o["type"] == "company"]
    reviews = [o for o in out if isinstance(o, dict) and o["type"] == "review"]
    requests = [o for o in out if isinstance(o, scrapy.Request)]
    assert company[0]["name"] == "Exemple Boutique" and company[0]["sector"] == "mode"
    assert len(reviews) == 3 and all(r["company_domain"] == "www.exemple-boutique.com" for r in reviews)
    assert requests[0].url == f"{BASE}/review/www.exemple-boutique.com?page=2"
    assert requests[0].cb_kwargs["page"] == 2


def test_parse_stops_at_max_pages():
    spider = make_spider(max_pages="1")
    list(spider.start_requests())
    response = make_response("avis_page1.html", f"{BASE}/review/www.exemple-boutique.com")
    out = list(spider.parse(response, company={"domain": "d", "sector": None}, page=1))
    assert not [o for o in out if isinstance(o, scrapy.Request)]
