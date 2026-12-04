import sqlite3

import pytest

from avisionnaire import storage


@pytest.fixture
def conn():
    c = storage.connect(":memory:")
    yield c
    c.close()


def review(**overrides):
    base = {
        "review_id": "r1",
        "author": "Awa Diop",
        "country": "SN",
        "rating": 5,
        "title": "Top",
        "body": "Très bien",
        "published_at": "2026-11-20T10:12:00+00:00",
        "experience_date": "2026-11-18",
    }
    base.update(overrides)
    return base


def test_connect_creates_file_and_parent_dir(tmp_path):
    db = tmp_path / "sous" / "avis.db"
    storage.connect(db).close()
    assert db.exists()


def test_upsert_company_keeps_known_values(conn):
    cid = storage.upsert_company(conn, domain="www.a.com", sector="mode", trust_score=4.1)
    same = storage.upsert_company(conn, domain="www.a.com", name="A", trust_score=None)
    assert cid == same
    row = conn.execute("SELECT * FROM companies").fetchone()
    assert (row["name"], row["sector"], row["trust_score"]) == ("A", "mode", 4.1)


def test_upsert_review_is_idempotent_and_updates_content(conn):
    cid = storage.upsert_company(conn, domain="www.a.com")
    run = storage.start_run(conn)
    assert storage.upsert_review(conn, review(), company_id=cid, run_id=run) is True
    assert storage.upsert_review(conn, review(rating=4, body="Modifié"), company_id=cid, run_id=run) is False
    rows = conn.execute("SELECT rating, body, first_seen_at FROM reviews").fetchall()
    assert len(rows) == 1
    assert (rows[0]["rating"], rows[0]["body"]) == (4, "Modifié")


def test_constraints_reject_bad_rating(conn):
    cid = storage.upsert_company(conn, domain="www.a.com")
    with pytest.raises(sqlite3.IntegrityError):
        storage.upsert_review(conn, review(rating=9), company_id=cid, run_id=None)


def test_comparison_view(conn):
    a = storage.upsert_company(conn, domain="www.a.com", name="A")
    b = storage.upsert_company(conn, domain="www.b.com", name="B")
    for i, rating in enumerate([5, 4, 1, 2]):
        storage.upsert_review(conn, review(review_id=f"a{i}", rating=rating), company_id=a, run_id=None)
    storage.upsert_review(conn, review(review_id="b0", rating=3), company_id=b, run_id=None)
    rows = {r["company"]: dict(r) for r in conn.execute("SELECT * FROM v_company_comparison")}
    assert rows["A"]["reviews_collected"] == 4
    assert rows["A"]["avg_rating"] == 3.0
    assert rows["A"]["pct_negative"] == 50.0
    assert rows["A"]["pct_positive"] == 50.0
    assert rows["B"]["pct_negative"] == 0.0


def test_monthly_view(conn):
    a = storage.upsert_company(conn, domain="www.a.com", name="A")
    storage.upsert_review(conn, review(review_id="1", rating=5), company_id=a, run_id=None)
    storage.upsert_review(conn, review(review_id="2", rating=3, published_at="2026-10-01T00:00:00+00:00"),
                          company_id=a, run_id=None)
    months = [tuple(r) for r in conn.execute("SELECT month, reviews, avg_rating FROM v_monthly_ratings ORDER BY month")]
    assert months == [("2026-10", 1, 3.0), ("2026-11", 1, 5.0)]


@pytest.mark.parametrize(
    "reason, saved, expected",
    [("finished", 3, "success"), ("shutdown", 3, "partial"), ("shutdown", 0, "failed")],
)
def test_finish_run_status(conn, reason, saved, expected):
    run = storage.start_run(conn)
    assert storage.finish_run(conn, run, reviews_saved=saved, items_dropped=1, finish_reason=reason) == expected
    row = conn.execute("SELECT status, finished_at FROM scrape_runs WHERE id = ?", (run,)).fetchone()
    assert row["status"] == expected and row["finished_at"]
