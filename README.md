# 🔭 avisionnaire

> *Avis + visionnaire* : collecter les avis clients des concurrents pour voir plus loin qu'eux.

## Contexte métier

Une plateforme e-commerce veut comprendre ce que les clients de ses concurrents pensent de produits et de services similaires aux siens. avisionnaire parcourt les pages d'avis publics (format Trustpilot), extrait chaque avis avec des sélecteurs CSS, le nettoie et le range dans une base SQLite. Des vues SQL permettent ensuite de comparer les concurrents : note moyenne, part d'avis négatifs, évolution mois par mois.

Concurrents suivis par défaut : Cdiscount, Fnac, Boulanger et Darty (modifiable dans `config/entreprises.yaml`).

## Architecture

```mermaid
flowchart LR
    W[(Pages d'avis<br/>HTML paginé)] -->|robots.txt respecté<br/>délai + AutoThrottle| S[Spider Scrapy<br/>spiders/avis.py]
    S -->|sélecteurs CSS<br/>parsing.py| C[CleaningPipeline<br/>balises, dates, notes]
    C --> D[DuplicatesPipeline]
    D --> Q[SQLitePipeline<br/>upserts]
    Q --> DB[(SQLite<br/>data/avis.db)]
    DB --> V[Vues<br/>v_company_comparison<br/>v_monthly_ratings]
    V --> R[rapport.py]
    V --> DS[Datasette<br/>optionnel]
```

- **Extraction** (`parsing.py`) : tous les sélecteurs CSS sont regroupés dans un seul dictionnaire. Si le site change sa structure HTML, il n'y a qu'un endroit à modifier, et le spider signale une page sans carte d'avis.
- **Nettoyage** (`cleaning.py`) : suppression des balises et entités HTML, des caractères invisibles et des espaces superflus ; dates converties en UTC ; dates d'expérience en français ou en anglais ; note validée entre 1 et 5 ; code pays sur 2 lettres. Un avis sans note, sans date ou sans texte est écarté.
- **Doublons** : un avis peut réapparaître sur deux pages pendant un crawl. Il est écarté dans le run, et la clé primaire `review_id` rend les crawls successifs idempotents : un avis modifié par son auteur est mis à jour, jamais dupliqué.
- **Traçabilité** : chaque crawl est enregistré dans `scrape_runs` avec son statut, le nombre d'avis enregistrés et d'items écartés.

## Modèle de données

```mermaid
erDiagram
    companies ||--o{ reviews : "reçoit"
    scrape_runs ||--o{ reviews : "dernière collecte"

    companies {
        int id PK
        text domain UK
        text name
        text sector
        real trust_score
        int total_reviews
    }
    reviews {
        text review_id PK
        int company_id FK
        text author
        text country
        int rating
        text title
        text body
        text published_at
        text experience_date
        text first_seen_at
        text last_seen_at
    }
    scrape_runs {
        int id PK
        text started_at
        text status
        int reviews_saved
        int items_dropped
    }
```

## Démarrage

### Avec Docker

```bash
docker compose run --rm scraper                                  # crawl de toutes les entreprises
docker compose run --rm scraper python -m avisionnaire.rapport   # rapport comparatif
docker compose --profile explorer up datasette                   # explorer la base sur http://localhost:8001
```

### En local

```bash
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements-dev.txt

scrapy crawl avis                                   # toutes les entreprises, 3 pages chacune
scrapy crawl avis -a entreprises=www.fnac.com       # une seule entreprise
scrapy crawl avis -a max_pages=10                   # plus de pages
python -m avisionnaire.rapport                      # rapport comparatif
```

Variables d'environnement utiles : `AVIS_DB_PATH`, `AVIS_MAX_PAGES`, `AVIS_DOWNLOAD_DELAY`, `AVIS_ENTREPRISES_FILE`, `AVIS_BASE_URL`.

Exemple de rapport :

```text
Comparaison des concurrents
Entreprise        Secteur  TrustScore  Avis  Note moy.  % 4-5  % 1-2  Dernier avis
----------------  -------  ----------  ----  ---------  -----  -----  ------------
Exemple Boutique  mode     4.1         3     3.0        33.3   33.3   2026-11-20
```

## Exemples de requêtes

```sql
-- Qui a la meilleure réputation ?
SELECT company, reviews_collected, avg_rating, pct_negative
FROM v_company_comparison ORDER BY avg_rating DESC;

-- Évolution mensuelle de la note par concurrent
SELECT company, month, reviews, avg_rating
FROM v_monthly_ratings ORDER BY company, month;

-- Sujets qui reviennent dans les avis négatifs
SELECT c.name, COUNT(*) AS avis_livraison
FROM reviews r JOIN companies c ON c.id = r.company_id
WHERE r.rating <= 2 AND (r.body LIKE '%livraison%' OR r.body LIKE '%colis%')
GROUP BY c.name ORDER BY avis_livraison DESC;
```

Connexion : `sqlite3 data/avis.db`

## Tests

```bash
python -m pytest -v                         # 54 tests, dont un vrai crawl contre un serveur local
python -m pytest -m "not integration"       # sans le crawl complet
```

Les tests n'interrogent jamais le vrai site : ils utilisent des pages HTML de test (`tests/fixtures/`). Le test d'intégration lance `scrapy crawl` contre un petit serveur HTTP local, deux fois de suite, et vérifie qu'aucun doublon n'apparaît.

## Collecte responsable

Le spider respecte `robots.txt`, n'envoie qu'une requête à la fois par domaine avec un délai aléatoire, et s'identifie par un User-Agent explicite. Avant toute collecte réelle, vérifie les conditions d'utilisation du site visé. Les données personnelles (noms d'auteurs) ne servent qu'à l'analyse et ne doivent pas être republiées.

## Technologies

| Rôle | Choix |
|------|-------|
| Langage | Python 3.12 |
| Scraping | Scrapy (sélecteurs CSS, pipelines, AutoThrottle) |
| Base de données | SQLite (vues SQL d'analyse) |
| Exploration | Datasette (optionnel) |
| Conteneurs | Docker, Docker Compose |
| Tests | pytest |
