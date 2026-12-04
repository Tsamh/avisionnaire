FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 1000 scraper

COPY scrapy.cfg .
COPY avisionnaire ./avisionnaire
COPY config ./config
RUN mkdir -p data && chown scraper:scraper data

USER scraper

CMD ["scrapy", "crawl", "avis"]
