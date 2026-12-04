import logging
import sqlite3

import pytest
from scrapy.exceptions import DropItem

from avisionnaire.pipelines import CleaningPipeline, DuplicatesPipeline, SQLitePipeline


class FakeSpider:
    logger = logging.getLogger("test")


SPIDER = FakeSpider()


def raw_review(**overrides):
    base = {
        "type": "review",
        "company_domain": "www.a.com",
        "review_id": "r1",
        "author": "Awa",
        "country": "SN",
        "rating": "4",
        "published_at": "2026-11-20T10:12:00.000Z",
        "title": ["Bien"],
        "body": ["Très <b>bien</b>"],
        "experience_date": "",
    }
    base.update(overrides)
    return base


def test_cleaning_pipeline_cleans_review():
    item = CleaningPipeline().process_item(raw_review(), SPIDER)
    assert item["type"] == "review" and item["company_domain"] == "www.a.com"
    assert item["rating"] == 4 and item["body"] == "Très bien"


def test_cleaning_pipeline_drops_invalid_review():
    with pytest.raises(DropItem):
        CleaningPipeline().process_item(raw_review(rating=None), SPIDER)


def test_cleaning_pipeline_company():
    item = CleaningPipeline().process_item(
        {"type": "company", "domain": "www.a.com", "name": " A ", "trust_score": "4,1", "total_reviews": "Total 1 234"},
        SPIDER,
    )
    assert (item["name"], item["trust_score"], item["total_reviews"]) == ("A", 4.1, 1234)


def test_duplicates_pipeline():
    pipe = DuplicatesPipeline()
    item = {"type": "review", "review_id": "r1"}
    assert pipe.process_item(item, SPIDER) is item
    with pytest.raises(DropItem):
        pipe.process_item(dict(item), SPIDER)
    company = {"type": "company", "domain": "x"}
    assert pipe.process_item(company, SPIDER) is company


def test_sqlite_pipeline_end_to_end(tmp_path):
    db = tmp_path / "avis.db"
    clean = CleaningPipeline()
    pipe = SQLitePipeline(str(db))
    pipe.open_spider(SPIDER)
    pipe.process_item(clean.process_item(
        {"type": "company", "domain": "www.a.com", "sector": "mode", "name": "A", "trust_score": "4,1",
         "total_reviews": None}, SPIDER), SPIDER)
    pipe.process_item(clean.process_item(raw_review(), SPIDER), SPIDER)
    pipe.process_item(clean.process_item(raw_review(review_id="r2", company_domain="www.b.com"), SPIDER), SPIDER)
    pipe.close_spider(SPIDER)

    conn = sqlite3.connect(db)
    assert conn.execute("SELECT domain, sector, trust_score FROM companies ORDER BY domain").fetchall() == [
        ("www.a.com", "mode", 4.1), ("www.b.com", None, None)]
    assert conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 2
    assert conn.execute("SELECT status, reviews_saved FROM scrape_runs").fetchone() == ("success", 2)
