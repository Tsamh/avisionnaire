"""Spider qui parcourt les pages d'avis des entreprises listées dans config/entreprises.yaml.

    scrapy crawl avis                                  # toutes les entreprises
    scrapy crawl avis -a entreprises=www.fnac.com      # une seule (liste séparée par des virgules)
    scrapy crawl avis -a max_pages=10                  # plus de pages par entreprise
"""
from pathlib import Path

import scrapy
import yaml

from avisionnaire import parsing


def load_companies(path: str | Path) -> list[dict]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    companies = data.get("entreprises") or []
    if not companies or not all(isinstance(c, dict) and c.get("domaine") for c in companies):
        raise ValueError(f"{path} : chaque entreprise doit avoir un champ 'domaine'")
    return [{"domain": c["domaine"].strip(), "sector": c.get("secteur")} for c in companies]


class AvisSpider(scrapy.Spider):
    name = "avis"

    def __init__(self, entreprises: str | None = None, max_pages: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.only = {d.strip() for d in entreprises.split(",") if d.strip()} if entreprises else None
        self.max_pages_arg = int(max_pages) if max_pages else None

    async def start(self):
        for request in self.start_requests():
            yield request

    def start_requests(self):
        settings = self.settings
        base_url = settings.get("AVIS_BASE_URL").rstrip("/")
        self.max_pages = self.max_pages_arg or settings.getint("AVIS_MAX_PAGES", 3)
        companies = load_companies(settings.get("AVIS_ENTREPRISES_FILE"))
        if self.only:
            companies = [c for c in companies if c["domain"] in self.only]
            if not companies:
                self.logger.error("Aucune entreprise du fichier ne correspond à %s", sorted(self.only))
        for company in companies:
            yield scrapy.Request(
                f"{base_url}/review/{company['domain']}?languages=all",
                callback=self.parse,
                cb_kwargs={"company": company, "page": 1},
            )

    def parse(self, response, company: dict, page: int):
        if page == 1:
            yield {"type": "company", "domain": company["domain"], "sector": company["sector"],
                   **parsing.parse_company(response)}

        reviews = parsing.parse_reviews(response)
        if not reviews:
            self.logger.warning(
                "%s page %d : aucune carte d'avis trouvée (structure HTML modifiée ?)", company["domain"], page
            )
        for raw in reviews:
            yield {"type": "review", "company_domain": company["domain"], **raw}

        next_url = parsing.next_page_url(response)
        if next_url and page < self.max_pages:
            yield response.follow(next_url, callback=self.parse, cb_kwargs={"company": company, "page": page + 1})
