"""Pipelines Scrapy : nettoyage -> dédoublonnage -> stockage SQLite.

Le spider produit deux types d'items (dictionnaires) :
- {"type": "company", "domain", "sector", "name", "trust_score", "total_reviews"}
- {"type": "review", "company_domain", ...champs bruts de parsing.parse_reviews}
"""
from scrapy.exceptions import DropItem

from avisionnaire import cleaning, storage


class CleaningPipeline:
    def process_item(self, item, spider):
        if item.get("type") == "company":
            return {
                **item,
                "name": cleaning.clean_text(item.get("name")),
                "trust_score": cleaning.parse_score(item.get("trust_score")),
                "total_reviews": cleaning.parse_count(item.get("total_reviews")),
            }
        clean = cleaning.clean_review(item)
        if clean is None:
            raise DropItem(f"Avis incomplet ignoré ({item.get('company_domain')}, id={item.get('review_id')})")
        return {"type": "review", "company_domain": item["company_domain"], **clean}


class DuplicatesPipeline:
    """Un même avis peut réapparaître sur deux pages pendant un crawl (nouveaux avis publiés)."""

    def __init__(self):
        self.seen: set[str] = set()

    def process_item(self, item, spider):
        if item.get("type") != "review":
            return item
        if item["review_id"] in self.seen:
            raise DropItem(f"Doublon ignoré : {item['review_id']}")
        self.seen.add(item["review_id"])
        return item


class SQLitePipeline:
    def __init__(self, db_path: str, stats=None):
        self.db_path = db_path
        self.stats = stats
        self.conn = None
        self.run_id = None
        self.company_ids: dict[str, int] = {}
        self.reviews_saved = 0
        self.reviews_new = 0

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings.get("AVIS_DB_PATH"), crawler.stats)

    def open_spider(self, spider):
        self.conn = storage.connect(self.db_path)
        self.run_id = storage.start_run(self.conn)
        spider.logger.info("Run %s : écriture dans %s", self.run_id, self.db_path)

    def _company_id(self, domain: str) -> int:
        if domain not in self.company_ids:
            self.company_ids[domain] = storage.upsert_company(self.conn, domain=domain)
        return self.company_ids[domain]

    def process_item(self, item, spider):
        if item.get("type") == "company":
            self.company_ids[item["domain"]] = storage.upsert_company(
                self.conn,
                domain=item["domain"],
                name=item.get("name"),
                sector=item.get("sector"),
                trust_score=item.get("trust_score"),
                total_reviews=item.get("total_reviews"),
            )
            return item
        review = {k: v for k, v in item.items() if k not in ("type", "company_domain")}
        is_new = storage.upsert_review(
            self.conn, review, company_id=self._company_id(item["company_domain"]), run_id=self.run_id
        )
        self.reviews_saved += 1
        self.reviews_new += is_new
        return item

    def close_spider(self, spider, reason: str = "finished"):
        dropped = self.stats.get_value("item_dropped_count", 0) if self.stats else 0
        reason = (self.stats.get_value("finish_reason") if self.stats else None) or reason
        status = storage.finish_run(
            self.conn, self.run_id,
            reviews_saved=self.reviews_saved, items_dropped=dropped, finish_reason=reason,
        )
        spider.logger.info(
            "Run %s terminé (%s) : %d avis enregistrés dont %d nouveaux, %d items écartés",
            self.run_id, status, self.reviews_saved, self.reviews_new, dropped,
        )
        self.conn.close()
