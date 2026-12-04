"""Base SQLite : schéma, vues d'analyse et écritures idempotentes."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS companies (
    id            INTEGER PRIMARY KEY,
    domain        TEXT NOT NULL UNIQUE,
    name          TEXT,
    sector        TEXT,
    trust_score   REAL CHECK (trust_score BETWEEN 0 AND 5),
    total_reviews INTEGER CHECK (total_reviews >= 0),
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scrape_runs (
    id            INTEGER PRIMARY KEY,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,
    status        TEXT NOT NULL DEFAULT 'running'
                  CHECK (status IN ('running', 'success', 'partial', 'failed')),
    reviews_saved INTEGER NOT NULL DEFAULT 0,
    items_dropped INTEGER NOT NULL DEFAULT 0,
    finish_reason TEXT
);

CREATE TABLE IF NOT EXISTS reviews (
    review_id       TEXT PRIMARY KEY,
    company_id      INTEGER NOT NULL REFERENCES companies(id),
    author          TEXT,
    country         TEXT CHECK (country IS NULL OR length(country) = 2),
    rating          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title           TEXT,
    body            TEXT,
    published_at    TEXT NOT NULL,
    experience_date TEXT,
    first_seen_at   TEXT NOT NULL,
    last_seen_at    TEXT NOT NULL,
    run_id          INTEGER REFERENCES scrape_runs(id)
);

CREATE INDEX IF NOT EXISTS idx_reviews_company_date ON reviews (company_id, published_at);

CREATE VIEW IF NOT EXISTS v_company_comparison AS
SELECT
    c.name                                                    AS company,
    c.domain,
    c.sector,
    c.trust_score,
    COUNT(r.review_id)                                        AS reviews_collected,
    ROUND(AVG(r.rating), 2)                                   AS avg_rating,
    ROUND(100.0 * SUM(r.rating <= 2) / COUNT(r.review_id), 1) AS pct_negative,
    ROUND(100.0 * SUM(r.rating >= 4) / COUNT(r.review_id), 1) AS pct_positive,
    MAX(r.published_at)                                       AS last_review_at
FROM companies c
JOIN reviews r ON r.company_id = c.id
GROUP BY c.id;

CREATE VIEW IF NOT EXISTS v_monthly_ratings AS
SELECT
    c.name                     AS company,
    substr(r.published_at, 1, 7) AS month,
    COUNT(*)                   AS reviews,
    ROUND(AVG(r.rating), 2)    AS avg_rating
FROM reviews r
JOIN companies c ON c.id = r.company_id
GROUP BY c.id, month;
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(path: str | Path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert_company(conn, *, domain: str, name=None, sector=None, trust_score=None, total_reviews=None) -> int:
    """Crée ou met à jour l'entreprise ; une valeur None ne remplace pas une valeur connue."""
    conn.execute(
        """
        INSERT INTO companies (domain, name, sector, trust_score, total_reviews, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (domain) DO UPDATE SET
            name          = COALESCE(excluded.name, companies.name),
            sector        = COALESCE(excluded.sector, companies.sector),
            trust_score   = COALESCE(excluded.trust_score, companies.trust_score),
            total_reviews = COALESCE(excluded.total_reviews, companies.total_reviews),
            updated_at    = excluded.updated_at
        """,
        (domain, name, sector, trust_score, total_reviews, utcnow()),
    )
    conn.commit()
    return conn.execute("SELECT id FROM companies WHERE domain = ?", (domain,)).fetchone()["id"]


def upsert_review(conn, review: dict, *, company_id: int, run_id: int | None) -> bool:
    """Insère l'avis ou met à jour son contenu s'il a été modifié. Renvoie True si nouveau."""
    now = utcnow()
    is_new = conn.execute(
        "SELECT 1 FROM reviews WHERE review_id = ?", (review["review_id"],)
    ).fetchone() is None
    conn.execute(
        """
        INSERT INTO reviews (review_id, company_id, author, country, rating, title, body,
                             published_at, experience_date, first_seen_at, last_seen_at, run_id)
        VALUES (:review_id, :company_id, :author, :country, :rating, :title, :body,
                :published_at, :experience_date, :now, :now, :run_id)
        ON CONFLICT (review_id) DO UPDATE SET
            rating          = excluded.rating,
            title           = excluded.title,
            body            = excluded.body,
            experience_date = COALESCE(excluded.experience_date, reviews.experience_date),
            last_seen_at    = excluded.last_seen_at,
            run_id          = excluded.run_id
        """,
        {**review, "company_id": company_id, "run_id": run_id, "now": now},
    )
    conn.commit()
    return is_new


def start_run(conn) -> int:
    cur = conn.execute("INSERT INTO scrape_runs (started_at) VALUES (?)", (utcnow(),))
    conn.commit()
    return cur.lastrowid


def finish_run(conn, run_id: int, *, reviews_saved: int, items_dropped: int, finish_reason: str) -> str:
    if finish_reason != "finished":
        status = "failed" if reviews_saved == 0 else "partial"
    else:
        status = "success"
    conn.execute(
        """
        UPDATE scrape_runs
        SET finished_at = ?, status = ?, reviews_saved = ?, items_dropped = ?, finish_reason = ?
        WHERE id = ?
        """,
        (utcnow(), status, reviews_saved, items_dropped, finish_reason, run_id),
    )
    conn.commit()
    return status
