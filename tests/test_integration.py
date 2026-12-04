"""Vrai crawl Scrapy (sous-processus) contre un serveur HTTP local qui sert les pages de test."""
import http.server
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"


class FakeSite(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/robots.txt":
            body, ctype = b"User-agent: *\nAllow: /\n", "text/plain"
        elif url.path == "/review/www.exemple-boutique.com":
            page = parse_qs(url.query).get("page", ["1"])[0]
            body, ctype = (FIXTURES / f"avis_page{page}.html").read_bytes(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def site():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeSite)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.mark.integration
def test_full_crawl_into_sqlite(site, tmp_path):
    db = tmp_path / "avis.db"
    companies = tmp_path / "entreprises.yaml"
    companies.write_text("entreprises:\n  - domaine: www.exemple-boutique.com\n    secteur: mode\n", encoding="utf-8")
    env = {
        **os.environ,
        "AVIS_BASE_URL": site,
        "AVIS_DB_PATH": str(db),
        "AVIS_ENTREPRISES_FILE": str(companies),
        "AVIS_DOWNLOAD_DELAY": "0",
    }

    for _ in range(2):  # deux runs : le second ne doit créer aucun doublon
        result = subprocess.run(
            [sys.executable, "-m", "scrapy", "crawl", "avis"],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=120,
        )
        assert result.returncode == 0, result.stderr[-2000:]

    conn = sqlite3.connect(db)
    assert conn.execute("SELECT name, sector, trust_score, total_reviews FROM companies").fetchall() == [
        ("Exemple Boutique", "mode", 4.1, 1234)]
    ratings = dict(conn.execute("SELECT author, rating FROM reviews"))
    assert ratings == {"Awa Diop": 5, "Jean M.": 1, "Moussa K.": 3}
    runs = conn.execute("SELECT status, reviews_saved, items_dropped FROM scrape_runs ORDER BY id").fetchall()
    assert runs == [("success", 3, 2), ("success", 3, 2)]  # 1 avis sans note + 1 doublon écartés
