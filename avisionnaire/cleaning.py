"""Nettoyage et normalisation d'un avis brut issu de parsing.py."""
import hashlib
import html
import re
import unicodedata
from datetime import date, datetime, timezone

_SPACES = re.compile(r"\s+")
_TAGS = re.compile(r"<[^>]+>")
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)

MONTHS = {
    # français
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12, "decembre": 12,
    # anglais
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_FR_DATE = re.compile(r"(\d{1,2})\s+([^\W\d_]+)\s+(\d{4})")
_EN_DATE = re.compile(r"([^\W\d_]+)\s+(\d{1,2}),?\s+(\d{4})")


def clean_text(value) -> str | None:
    """Texte sans balises, entités HTML, caractères invisibles ni espaces superflus."""
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        value = " ".join(v for v in value if v)
    text = html.unescape(_TAGS.sub(" ", str(value)))
    text = unicodedata.normalize("NFC", text).translate(_INVISIBLE)
    text = _SPACES.sub(" ", text).strip()
    return text or None


def parse_rating(value) -> int | None:
    try:
        rating = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None
    return rating if 1 <= rating <= 5 else None


def parse_datetime_utc(value) -> str | None:
    """Date ISO 8601 (ex. 2026-11-20T10:12:00.000Z) -> 'YYYY-MM-DDTHH:MM:SS+00:00'."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def parse_experience_date(value) -> str | None:
    """'Date de l'expérience: 18 novembre 2026' ou 'November 18, 2026' -> '2026-11-18'."""
    text = clean_text(value)
    if not text:
        return None
    text = text.lower()
    for pattern, order in ((_FR_DATE, "dmy"), (_EN_DATE, "mdy")):
        for m in pattern.finditer(text):
            if order == "dmy":
                day, month_name, year = m.groups()
            else:
                month_name, day, year = m.groups()
            month = MONTHS.get(month_name)
            if month:
                try:
                    return date(int(year), month, int(day)).isoformat()
                except ValueError:
                    return None
    return None


def parse_count(value) -> int | None:
    """'12 345 avis' ou 'Total 12,345' -> 12345."""
    digits = re.sub(r"[^\d]", "", clean_text(value) or "")
    return int(digits) if digits else None


def parse_score(value) -> float | None:
    """'4,2' ou '4.2' -> 4.2 (note TrustScore entre 0 et 5)."""
    text = (clean_text(value) or "").replace(",", ".")
    m = re.search(r"\d+(\.\d+)?", text)
    if not m:
        return None
    score = float(m.group())
    return score if 0 <= score <= 5 else None


def fallback_id(author, published_at, body) -> str:
    raw = "|".join(str(v or "") for v in (author, published_at, body))
    return "h" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:23]


def clean_review(raw: dict) -> dict | None:
    """Avis normalisé, ou None si un champ obligatoire est absent ou invalide.

    Obligatoires : note (1 à 5), date de publication, et un titre ou un texte.
    """
    rating = parse_rating(raw.get("rating"))
    published_at = parse_datetime_utc(raw.get("published_at"))
    title = clean_text(raw.get("title"))
    body = clean_text(raw.get("body"))
    if rating is None or published_at is None or not (title or body):
        return None
    author = clean_text(raw.get("author"))
    country = clean_text(raw.get("country"))
    country = country.upper() if country and len(country) == 2 and country.isalpha() else None
    review_id = clean_text(raw.get("review_id")) or fallback_id(author, published_at, body)
    return {
        "review_id": review_id,
        "author": author,
        "country": country,
        "rating": rating,
        "title": title,
        "body": body,
        "published_at": published_at,
        "experience_date": parse_experience_date(raw.get("experience_date")),
    }
