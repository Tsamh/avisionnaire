"""Configuration Scrapy d'avisionnaire.

Collecte volontairement lente et polie : robots.txt respecté, une requête à la
fois par domaine, délai aléatoire et AutoThrottle.
"""
import os

BOT_NAME = "avisionnaire"
SPIDER_MODULES = ["avisionnaire.spiders"]
NEWSPIDER_MODULE = "avisionnaire.spiders"

USER_AGENT = os.getenv(
    "AVIS_USER_AGENT", "avisionnaire/1.0 (+https://github.com/Tsamh/avisionnaire)"
)
ROBOTSTXT_OBEY = True

CONCURRENT_REQUESTS_PER_DOMAIN = 1
DOWNLOAD_DELAY = float(os.getenv("AVIS_DOWNLOAD_DELAY", "3"))
RANDOMIZE_DOWNLOAD_DELAY = True
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = DOWNLOAD_DELAY
AUTOTHROTTLE_MAX_DELAY = 30
RETRY_TIMES = 3
RETRY_HTTP_CODES = [429, 500, 502, 503, 504, 522, 524, 408]
DOWNLOAD_TIMEOUT = 30

ITEM_PIPELINES = {
    "avisionnaire.pipelines.CleaningPipeline": 100,
    "avisionnaire.pipelines.DuplicatesPipeline": 200,
    "avisionnaire.pipelines.SQLitePipeline": 300,
}

# Paramètres propres au projet (surchargeables par variables d'environnement)
AVIS_DB_PATH = os.getenv("AVIS_DB_PATH", "data/avis.db")
AVIS_ENTREPRISES_FILE = os.getenv("AVIS_ENTREPRISES_FILE", "config/entreprises.yaml")
AVIS_BASE_URL = os.getenv("AVIS_BASE_URL", "https://fr.trustpilot.com")
AVIS_MAX_PAGES = int(os.getenv("AVIS_MAX_PAGES", "3"))

LOG_LEVEL = os.getenv("AVIS_LOG_LEVEL", "INFO")
FEED_EXPORT_ENCODING = "utf-8"
