"""Extraction des éléments d'une page d'avis avec des sélecteurs CSS.

Fonctions pures : elles prennent un objet parsel/Scrapy (Selector ou Response)
et renvoient des dictionnaires bruts, sans nettoyage. Tous les sélecteurs sont
regroupés dans SELECTORS : si le site change sa structure HTML, c'est le seul
endroit à modifier.
"""
import re

SELECTORS = {
    "review_card": "article[data-service-review-card-paper]",
    "author": "[data-consumer-name-typography] ::text",
    "country": "[data-consumer-country-typography] ::text",
    "rating": "[data-service-review-rating]::attr(data-service-review-rating)",
    "published_at": "time::attr(datetime)",
    "review_link": "a[href*='/reviews/']::attr(href)",
    "title": "[data-service-review-title-typography] ::text",
    "body": "[data-service-review-text-typography] ::text",
    "experience_date": "[data-service-review-date-of-experience-typography] ::text",
    "company_name": "h1 [data-business-unit-name-typography] ::text, h1 ::text",
    "trust_score": "[data-rating-typography]::text",
    "total_reviews": "[data-reviews-count-typography] ::text",
    "next_page": "a[name='pagination-button-next']::attr(href)",
}

_REVIEW_ID = re.compile(r"/reviews/([A-Za-z0-9]+)")


def _join(texts: list[str]) -> str:
    return " ".join(t.strip() for t in texts if t and t.strip())


def parse_company(page) -> dict:
    """Informations de l'entreprise affichées en en-tête de page."""
    return {
        "name": _join(page.css(SELECTORS["company_name"]).getall()[:1]) or None,
        "trust_score": page.css(SELECTORS["trust_score"]).get(),
        "total_reviews": _join(page.css(SELECTORS["total_reviews"]).getall()) or None,
    }


def parse_reviews(page) -> list[dict]:
    """Un dictionnaire brut par carte d'avis présente sur la page."""
    reviews = []
    for card in page.css(SELECTORS["review_card"]):
        link = card.css(SELECTORS["review_link"]).get()
        match = _REVIEW_ID.search(link or "")
        reviews.append(
            {
                "review_id": match.group(1) if match else None,
                "author": _join(card.css(SELECTORS["author"]).getall()),
                "country": _join(card.css(SELECTORS["country"]).getall()),
                "rating": card.css(SELECTORS["rating"]).get(),
                "published_at": card.css(SELECTORS["published_at"]).get(),
                "title": card.css(SELECTORS["title"]).getall(),
                "body": card.css(SELECTORS["body"]).getall(),
                "experience_date": _join(card.css(SELECTORS["experience_date"]).getall()),
            }
        )
    return reviews


def next_page_url(page) -> str | None:
    """Lien relatif ou absolu vers la page suivante, ou None sur la dernière page."""
    return page.css(SELECTORS["next_page"]).get()
