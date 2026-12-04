"""Rapport comparatif des avis collectés.

    python -m avisionnaire.rapport                 # base par défaut data/avis.db
    python -m avisionnaire.rapport --db autre.db --negatifs 5
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path


def _table(headers: list[str], rows: list[list]) -> str:
    cells = [[("" if v is None else str(v)) for v in row] for row in rows]
    widths = [max(len(h), *(len(r[i]) for r in cells)) if cells else len(h) for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(w) for h, w in zip(headers, widths)).rstrip()
    sep = "  ".join("-" * w for w in widths)
    body = ["  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in cells]
    return "\n".join([line, sep, *body])


def build_report(conn: sqlite3.Connection, negatives: int = 3) -> str:
    comparison = conn.execute(
        """
        SELECT company, sector, trust_score, reviews_collected, avg_rating, pct_positive, pct_negative,
               substr(last_review_at, 1, 10)
        FROM v_company_comparison
        ORDER BY avg_rating DESC, reviews_collected DESC
        """
    ).fetchall()
    if not comparison:
        return "Aucun avis en base : lance d'abord `scrapy crawl avis`."

    parts = [
        "Comparaison des concurrents",
        _table(
            ["Entreprise", "Secteur", "TrustScore", "Avis", "Note moy.", "% 4-5", "% 1-2", "Dernier avis"],
            [list(r) for r in comparison],
        ),
    ]

    recent = conn.execute(
        """
        SELECT c.name, r.rating, substr(r.published_at, 1, 10), COALESCE(r.title, substr(r.body, 1, 80))
        FROM reviews r JOIN companies c ON c.id = r.company_id
        WHERE r.rating <= 2
        ORDER BY r.published_at DESC
        LIMIT ?
        """,
        (negatives,),
    ).fetchall()
    if recent:
        parts += ["", "Derniers avis négatifs", _table(["Entreprise", "Note", "Date", "Titre"], [list(r) for r in recent])]

    run = conn.execute(
        "SELECT id, started_at, status, reviews_saved, items_dropped FROM scrape_runs ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if run:
        parts += ["", f"Dernier crawl : run {run[0]} du {run[1]} - {run[2]} ({run[3]} avis, {run[4]} écartés)"]
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rapport comparatif des avis collectés")
    parser.add_argument("--db", default=os.getenv("AVIS_DB_PATH", "data/avis.db"))
    parser.add_argument("--negatifs", type=int, default=3, help="nombre d'avis négatifs récents à afficher")
    args = parser.parse_args(argv)
    if not Path(args.db).exists():
        print(f"Base introuvable : {args.db}. Lance d'abord `scrapy crawl avis`.", file=sys.stderr)
        return 1
    with sqlite3.connect(args.db) as conn:
        print(build_report(conn, args.negatifs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
