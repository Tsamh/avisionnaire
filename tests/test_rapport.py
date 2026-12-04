from avisionnaire import rapport, storage


def seed(conn):
    a = storage.upsert_company(conn, domain="www.a.com", name="Alpha", sector="mode", trust_score=4.2)
    b = storage.upsert_company(conn, domain="www.b.com", name="Beta", sector="mode")
    run = storage.start_run(conn)
    rows = [("a1", a, 5, "Parfait"), ("a2", a, 4, "Bien"), ("b1", b, 1, "Colis perdu"), ("b2", b, 3, None)]
    for rid, cid, rating, title in rows:
        storage.upsert_review(conn, {
            "review_id": rid, "author": None, "country": None, "rating": rating, "title": title,
            "body": "Texte de l'avis", "published_at": "2026-11-20T10:00:00+00:00", "experience_date": None,
        }, company_id=cid, run_id=run)
    storage.finish_run(conn, run, reviews_saved=4, items_dropped=1, finish_reason="finished")


def test_report_ranks_companies_and_lists_negatives():
    conn = storage.connect(":memory:")
    seed(conn)
    text = rapport.build_report(conn)
    lines = text.splitlines()
    assert lines[0] == "Comparaison des concurrents"
    assert lines[3].startswith("Alpha") and lines[4].startswith("Beta")
    assert "Colis perdu" in text
    assert "success (4 avis, 1 écartés)" in text


def test_report_empty_database():
    assert "Aucun avis" in rapport.build_report(storage.connect(":memory:"))


def test_main_missing_db(tmp_path, capsys):
    assert rapport.main(["--db", str(tmp_path / "absent.db")]) == 1
    assert "introuvable" in capsys.readouterr().err


def test_main_prints_report(tmp_path, capsys):
    db = tmp_path / "avis.db"
    conn = storage.connect(db)
    seed(conn)
    conn.close()
    assert rapport.main(["--db", str(db)]) == 0
    assert "Alpha" in capsys.readouterr().out
