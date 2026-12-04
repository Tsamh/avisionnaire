from avisionnaire import parsing


def test_parse_reviews_extracts_every_card(page1):
    reviews = parsing.parse_reviews(page1)
    assert len(reviews) == 3
    first = reviews[0]
    assert first["review_id"] == "6741a0b1c2d3e4f5a6b7c8d9"
    assert first["author"] == "Awa Diop"
    assert first["country"] == "SN"
    assert first["rating"] == "5"
    assert first["published_at"] == "2026-11-20T10:12:00.000Z"
    assert "Livraison rapide & soignée" in " ".join(first["title"])
    assert "Colis" in " ".join(first["body"])
    assert "18 novembre 2026" in first["experience_date"]


def test_parse_reviews_missing_fields_are_none_or_empty(page1, page2):
    no_rating = parsing.parse_reviews(page1)[2]
    assert no_rating["rating"] is None
    assert no_rating["country"] == ""
    no_title = parsing.parse_reviews(page2)[1]
    assert no_title["title"] == []
    assert no_title["review_id"] is None


def test_parse_company_header(page1):
    company = parsing.parse_company(page1)
    assert company == {"name": "Exemple Boutique", "trust_score": "4,1", "total_reviews": "Total 1 234"}


def test_next_page_url(page1, page2):
    assert parsing.next_page_url(page1) == "/review/www.exemple-boutique.com?page=2"
    assert parsing.next_page_url(page2) is None
