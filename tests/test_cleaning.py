import pytest

from avisionnaire import cleaning


def raw(**overrides):
    base = {
        "review_id": "abc123",
        "author": " Awa  Diop ",
        "country": "sn",
        "rating": "5",
        "published_at": "2026-11-20T10:12:00.000Z",
        "title": ["Livraison rapide & soignée"],
        "body": ["Commande reçue en 48\xa0h.", "Colis   bien protégé​ !"],
        "experience_date": "Date de l'expérience: 18 novembre 2026",
    }
    base.update(overrides)
    return base


def test_clean_review_normalises_all_fields():
    assert cleaning.clean_review(raw()) == {
        "review_id": "abc123",
        "author": "Awa Diop",
        "country": "SN",
        "rating": 5,
        "title": "Livraison rapide & soignée",
        "body": "Commande reçue en 48 h. Colis bien protégé !",
        "published_at": "2026-11-20T10:12:00+00:00",
        "experience_date": "2026-11-18",
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"rating": None},
        {"rating": "0"},
        {"rating": "6"},
        {"rating": "cinq"},
        {"published_at": None},
        {"published_at": "hier"},
        {"title": [], "body": ["   "]},
    ],
)
def test_clean_review_rejects_invalid(overrides):
    assert cleaning.clean_review(raw(**overrides)) is None


def test_clean_text_strips_html_and_entities():
    assert cleaning.clean_text("Produit <b>jamais</b>&nbsp;arrivé &amp; perdu") == "Produit jamais arrivé & perdu"
    assert cleaning.clean_text(["  ", None]) is None


def test_country_must_be_two_letters():
    assert cleaning.clean_review(raw(country="France"))["country"] is None
    assert cleaning.clean_review(raw(country=""))["country"] is None


def test_published_at_converted_to_utc():
    rec = cleaning.clean_review(raw(published_at="2026-10-05T19:30:00+02:00"))
    assert rec["published_at"] == "2026-10-05T17:30:00+00:00"


@pytest.mark.parametrize(
    "value, expected",
    [
        ("Date de l'expérience: 18 novembre 2026", "2026-11-18"),
        ("Date de l'expérience : 1 août 2026", "2026-08-01"),
        ("Date of experience: October 1, 2026", "2026-10-01"),
        ("31 février 2026", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_experience_date(value, expected):
    assert cleaning.parse_experience_date(value) == expected


def test_missing_id_gets_stable_fallback():
    a = cleaning.clean_review(raw(review_id=None))
    b = cleaning.clean_review(raw(review_id=None))
    assert a["review_id"] == b["review_id"]
    assert a["review_id"].startswith("h") and len(a["review_id"]) == 24
    c = cleaning.clean_review(raw(review_id=None, body=["autre texte"]))
    assert c["review_id"] != a["review_id"]


@pytest.mark.parametrize("value, expected", [("4,1", 4.1), ("4.5", 4.5), ("7", None), (None, None)])
def test_parse_score(value, expected):
    assert cleaning.parse_score(value) == expected


@pytest.mark.parametrize("value, expected", [("Total 1 234", 1234), ("12,345 avis", 12345), (None, None)])
def test_parse_count(value, expected):
    assert cleaning.parse_count(value) == expected
