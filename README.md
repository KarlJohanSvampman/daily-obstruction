# The Daily Obstruction

AI-assisted news monitoring and editorial analysis. The platform collects real-world reporting, groups coverage into persistent conflicts, researches parties and stakes, measures media attention separately from newsworthiness, and produces sourced contextual analysis.

## Editorial principles

- Newsworthiness and media attention are separate measurements.
- Preserve original source attribution and links.
- Distinguish repeated coverage from genuinely new developments.
- Store dated assessments rather than overwriting history.
- Attach sources and confidence to factual claims.
- Treat missing information and uncertainty explicitly.
- Clearly label AI-generated analysis and distinguish it from original reporting.

## Stack

- Python 3.12, FastAPI, SQLAlchemy 2 and Alembic
- PostgreSQL 16
- Redis 7
- React, TypeScript and Vite
- Docker Compose and Nginx

## Run locally

1. Install Docker Desktop with Docker Compose.
2. Copy `.env.example` to `.env`.
3. Change the example database password before exposing the service beyond localhost.
4. Run `docker compose up --build`.
5. Apply database migrations: `docker compose exec backend alembic upgrade head`.
6. Open `http://localhost:8080` and select **Sources → All sources** to connect RSS/Atom feeds. Use **Import feed list** to add the 93-feed catalogue supplied with the project or paste a list of feed URLs (one per line). Imported feeds are enabled and picked up automatically by the RSS worker; individual failures are reported without blocking other feeds.
7. API liveness: `http://localhost:8080/api/health/live`.
8. API readiness: `http://localhost:8080/api/health/ready`.

The **Dashboard** shows live operational counts and the RSS worker heartbeat. The **Research → AI investigations** workspace shows queued and completed AI analyses, their source references, and the provider configuration state. The worker records a heartbeat and the outcome of each polling/edition cycle; the dashboard marks it online when the last heartbeat is no older than 90 seconds and stale otherwise. The status endpoint is available at `/api/operations/status`.

The Compose stack exposes only Nginx. PostgreSQL and Redis remain on the internal Docker network. The dedicated `rss-worker` checks enabled feeds every 30 seconds and refreshes each source when its configured polling interval has elapsed. After each polling cycle it uses the configured AI provider to compare new articles semantically with existing active/review conflicts and with one another. High-confidence matches are attached to existing conflicts; credible new disputes reported by multiple publishers become provisional review candidates and are queued for edition-specific AI investigation. If no AI provider is configured, transparent shared-term grouping remains available as a fallback; it is explicitly labelled as a topic candidate, not AI-confirmed conflict detection. It also creates missing daily editions after 06:00 local time and the previous complete Monday–Sunday edition after 06:00 on Mondays (with catch-up for the previous seven daily periods). Scheduled editions are saved as drafts for editorial review, never published automatically. Set `EDITION_TIMEZONE` to an IANA timezone if the default `Europe/Stockholm` is not appropriate. Bulk import is available at `POST /api/sources/bulk` (up to 200 items per request); duplicate URLs are skipped and invalid/private-network URLs are reported per item. AI discovery can match differently worded coverage to an existing conflict and only creates new conflict candidates when it identifies a substantive dispute across at least two publishers. Confidence thresholds and human-review status prevent automatic confirmation. Without AI configuration, shared-term fallback is used. Manual refresh remains available from the Sources screen.

## Development checks

Backend:

```bash
cd backend
pip install -r requirements-dev.txt
alembic upgrade head
pytest -q
```

Frontend:

```bash
cd frontend
npm install
npm run typecheck
npm run build
```

GitHub Actions runs the backend migration/tests and frontend checks on pull requests and pushes to `main`.

## Milestones

1. Foundation
2. RSS source management and ingestion
3. Keyword, tag and semantic filtering
4. Conflict detection and article association
5. Conflict intelligence and sourced research
6. Newsworthiness assessment
7. Media attention monitoring
8. Editorial generation and contextual compensation
9. Editorial review and publication
10. Daily and weekly editions
11. Public newspaper
12. Evaluation and optimisation

See `docs/PRODUCT_AND_TECHNICAL_PLAN.md`, `docs/ARCHITECTURE_DECISIONS.md` and `docs/M1_ACCEPTANCE.md`.

## Isolated demo environment (preloaded content)

The demo uses a **separate Docker Compose project, database and named volumes**. It does not seed or overwrite your normal development database.

In PowerShell, from the repository root:

```powershell
Copy-Item .env.demo.example .env.demo
docker compose --env-file .env.demo -p daily-obstruction-demo up --build -d
docker compose --env-file .env.demo -p daily-obstruction-demo exec backend alembic upgrade head
docker compose --env-file .env.demo -p daily-obstruction-demo exec backend python -m app.seed_demo
```

Open the demo newspaper at **http://localhost:8081/paper** and the editorial workspace at **http://localhost:8081/**. The demo seeds three fictional conflicts, nine sample monitored articles from three clearly labelled demo outlets, three published stories with source registers and editorial history, and published daily and weekly editions. It uses reserved `example.test` links and every story and edition is marked as illustrative demo material; none of it is real reporting. Demo RSS sources are disabled so the worker will not attempt to poll placeholder feeds.

The seed command is idempotent: running it again does not duplicate the sample dataset. To reset **only the demo database and its data**, stop the demo stack and remove its volumes:

```powershell
docker compose --env-file .env.demo -p daily-obstruction-demo down -v
```

Then repeat the launch, migration and seed commands. The separate project name is important: do not use `-p daily-obstruction-demo` for your normal development stack.


### Official institutional evidence retrieval

For a conflict and enabled national edition, request retrieval from up to five configured institutional directory entries with `POST /api/conflicts/{conflict_id}/research/retrieve?profile_id={profile_id}`. The service fetches only HTTPS pages, rejects non-public DNS addresses, does not follow redirects or use environment proxies, accepts bounded text/HTML/JSON/XML responses, and stores the retrieved text with timestamp, content hash, content type, HTTP status and source attribution. Unchanged content is not duplicated. A fresh AI investigation is queued when new evidence is saved. Retrieved pages are supplied to the model as untrusted source material; official status alone does not make a claim verified. Configure the institution directory with direct final HTTPS URLs; redirects are deliberately not followed.


### Conflict development timelines

Each tracked conflict can maintain a dated timeline of distinct developments—such as events, decisions, statements, impacts and negotiations—separately from the articles reporting them. Editors can record a development, link only articles already attached to that conflict, and mark the entry proposed, confirmed or rejected. This keeps repeated coverage from being mistaken for multiple real-world developments. Entries are editorially reviewed; the current workflow does not claim that developments are automatically extracted or verified.

### Automatic institutional source refresh

The RSS worker automatically checks configured institutional pages when an edition-specific investigation is queued, and refreshes previously used sources periodically. Per conflict, edition and URL, successful retrievals are refreshed after `INSTITUTIONAL_SOURCE_REFRESH_HOURS` (default 24); failed requests use `INSTITUTIONAL_SOURCE_RETRY_HOURS` backoff (default 6). The worker limits retrieval to `INSTITUTIONAL_SOURCE_FETCHES_PER_CYCLE` attempts per cycle (default 10). New content supersedes stale queued investigation snapshots and queues fresh analyses. Unchanged content is not duplicated. Manual retrieval in the Research workspace remains available and forces a refresh of the configured sources.
