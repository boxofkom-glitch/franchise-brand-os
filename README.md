# Franchise Brand OS

Turns a 4-question client brief (brand name, cuisine/concept, ambiance, palette)
into a complete, exploitable restaurant franchise brand: concept, market
signal, 3 creative directions, Visual DNA, brand guideline, menu, priced
recipes with a hard food-cost gate, packaging recommendations, an operations
manual, applicable legal documents, 3 financial scenarios, a QA gate, and a
downloadable `MASTER_PACK.zip` export. Demo brand: **Urban Crousty** (crispy
rice bowls / asian street food).

## What's real vs. what's scaffolded

**Fully working, tested, running right now — 18 engines, 34 backend tests, full pipeline verified against a live server:**

- FastAPI backend (`backend/`) — SQLAlchemy models, 18 engines, REST API.
- Deterministic **cost engine** (`app/engines/cost_engine.py`) — the only
  thing allowed to decide food cost/margin. 30% ceiling is hard-enforced.
  When a recipe exceeds it, the engine **automatically attempts a correction**
  (brief section 30) by raising the selling price to hit the 27% target,
  re-evaluates, and only then lets the item through QA — still at status
  `review`, never `approved`, until a human confirms the new price (brief
  section 43). Nothing is silently masked: every correction is logged with
  original vs. corrected price in the workflow detail.
- **Menu/recipe engine** with a mutualised component library (shared
  proteins/bases/sauces across dishes), including unit-priced items
  (drinks/desserts) alongside gram-based ingredients.
- **Visual intelligence engine** — category-specific visual DNA profiles,
  3 scored creative directions, Style Lock, marketplace visual profile.
- **Packaging engine** — category-specific container/lid/bag recommendations
  driven by actual condensation/stacking risk, not a generic box.
- **Operations engine** — builds the manuel opératoire (ouverture/nettoyage/
  fermeture + one production procedure per real recipe + a HACCP/traçabilité
  section) directly from the project's actual recipes and allergens.
- **Compliance engine** — versioned `legal_rules` table (starter French rule
  set: price display, allergens, meat origin, hygiene, alcohol license,
  marketplace T&Cs), an applicability matcher, and generated legal documents
  that are explicitly marked "not a legal validation" pending human review
  (brief sections 37-38).
- **Finance engine** — deterministic CA/food cost/packaging/commissions/
  opex/EBITDA projection, 3 mandated scenarios (conservative/base/ambitious)
  each labeled as a hypothesis, not a forecast guarantee (brief section 39).
- **QA engine** — re-verifies food cost, menu completeness, recipe
  completeness, brand completeness, and legal document coverage at the
  whole-project level before export is allowed to run (brief section 46).
- **Export engine** — builds the `01_BRAND` … `09_FINANCE` `MASTER_PACK`
  folder structure with standardized file naming and zips it. **Blocked at
  the code level** (raises `ExportBlockedError`) if QA has any blocking
  finding — not a UI checkbox, an actual exception (brief sections 46-48).
- **Project engine orchestrator** running all 12 pipeline steps and logging
  every one as a `WorkflowRun` row (visible in the dashboard's workflow log).
- **AI provider abstraction** (`app/providers/ai`) — OpenAI implementation
  included; every AI-backed engine (concept, brand, market synthesis) also
  has a deterministic fallback so the whole pipeline runs with zero API
  calls when `OPENAI_API_KEY` is unset (verified: seed script + tests both
  pass with no key configured).
- **Image generation** (`app/engines/asset_engine.py` + OpenAI Images) —
  builds a single centralized prompt from Visual DNA + Style Lock + product
  profile, never ad-hoc prompt strings. Requires `OPENAI_API_KEY`.
- Next.js 15 + TypeScript + Tailwind frontend: 4-step client wizard and a
  dashboard (progress metrics, food-cost gate status, 3-directions picker,
  concept/brand/menu views, "generate hero image" button per dish).
- **34 backend tests, all passing**, including the critical
  `food_cost > 0.30 → REJECT, never approved` regression test, the
  auto-correction regression test, and export-blocked-by-QA tests.

**Deliberately stubbed / next to build:**
- **Live market/visual research** (brief sections 9-10): the query builder
  is real and category-specific (`visual_intelligence.build_trend_research_queries`),
  but there's no live web search API wired in — `SearchProvider` is an
  abstract interface with a `NullSearchProvider` default. Plug in
  Bing/Serp/Tavily behind that interface and `market_intelligence.py`
  starts returning `confidence: "sourced"` reports with real URLs instead
  of `"unverified"`.
- **Real ingredient/packaging prices**: `pricing_seed.py` and
  `packaging_engine.COST_ESTIMATES_EUR` ship rough EUR estimates explicitly
  tagged `source="seed_estimate"` in the DB — never presented as a real
  supplier quote. `suppliers` / `ingredient_prices` tables are ready for
  real CSV import or manual entry.
- **Kiosk-specific visuals, packaging dielines/mockup files**: `asset_engine.py`
  already supports arbitrary `ASSET_FORMATS`; only the kiosk presets and a
  dieline generator are missing.
- **Human approval UI**: the `Approval`/status model exists (`draft →
  generated → needs_review → approved → rejected → published`) and menu
  items already carry real statuses (`approved`/`review`/`needs_review`),
  but there's no frontend screen yet to click through approvals.
- **Postgres via Docker**: `docker-compose.yml` is written and ready, but
  Docker isn't installed in this environment, so local dev defaults to
  SQLite (`DATABASE_URL=sqlite:///./franchise_brand_os.db` in `.env.example`).
  Swapping to Postgres is a one-line env var change — the SQLAlchemy code
  is already Postgres-compatible (tested schema, standard column types).
- **Auth / multi-tenant client accounts**: not built — this MVP is
  single-operator (you, running projects).

## Running it

### Backend
```bash
cd backend
python -m venv .venv
./.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # macOS/Linux
cp .env.example .env   # then fill in OPENAI_API_KEY if you have one
./.venv/Scripts/python -m uvicorn app.main:app --reload
```
API docs at http://localhost:8000/docs · health check at `/api/health`.

Seed the Urban Crousty demo brand through the real pipeline:
```bash
./.venv/Scripts/python -m app.seed.urban_crousty
```

Run tests:
```bash
./.venv/Scripts/python -m pytest -q
```

### Frontend
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```
Wizard at http://localhost:3000 · dashboard at `/dashboard/<project_id>`.

### With Docker (once Docker is available)
```bash
docker compose up --build
```
This runs Postgres + backend + frontend together; set `backend/.env` first.

## Environment variables you need to provide

| Variable | Required for | Notes |
|---|---|---|
| `OPENAI_API_KEY` | Real AI copy (concept/brand text) + image generation | Without it, every AI-backed engine uses its deterministic fallback — the pipeline still runs completely, just with template copy and no images. |
| `DATABASE_URL` | Persistence | Defaults to local SQLite; set to a Postgres URL for docker-compose/production. |
| `SUPABASE_URL` / `SUPABASE_KEY` | Cloud asset storage | Only needed if you switch `ASSET_STORAGE_BACKEND` away from `local` (see `app/providers/storage`). |

Nothing else is required to see the full pipeline run end-to-end.

## Verified working right now (this session)

- `pytest`: **34/34 passed** — cost engine, menu engine, finance engine,
  compliance engine, QA/export engine, and the full workflow, including the
  food-cost rejection gate and the auto-correction regression test.
- Seed script ran the full BRIEF→...→FINANCE pipeline for Urban Crousty
  against a real SQLite DB with **zero** external API calls.
- The pipeline **correctly rejected 2 of 14 recipes** (Garlic Pepper 34%,
  Beef Urban 35%) for exceeding the 30% food-cost ceiling, then
  **automatically corrected both by raising the selling price** to hit the
  27% target — both landed within the ceiling and are visible in the
  dashboard at status `review` (not silently `approved`).
- `GET /api/projects/{id}/qa` returned `{"passed": true, "findings": []}`
  after the correction.
- `POST /api/projects/{id}/export` built a real `UC_MASTER_PACK.zip` — 24
  files: brand guideline, menu master, all 14 recipe cards, packaging spec,
  5 applicable French legal documents, the operations manual (production
  steps pulled from the real recipes + HACCP section), and the 3 finance
  scenarios. Downloaded and inspected — matches the `01_BRAND`...`09_FINANCE`
  structure from brief section 47.
- Frontend wizard and dashboard (Overview / Concept / Directions / Brand /
  Menu tabs) verified rendering correctly in a live browser against the
  running backend, including the 3 auto-scored creative directions and the
  live food-cost gate status.

## Architecture map

```
backend/app/
  providers/ai/        OpenAI text + image providers behind TextGenerationProvider /
                        ImageGenerationProvider interfaces — swap provider without
                        touching any engine.
  providers/search/     SearchProvider interface for live market research (not
                        implemented yet — NullSearchProvider is the safe default).
  providers/storage/    AssetStorage interface — local disk today, Supabase/S3 later.
  engines/
    concept_engine.py       brief -> positioning/audience/promise/differentiation
    market_intelligence.py  category queries -> trend report (sourced or unverified)
    visual_intelligence.py  category visual DNA, 3 directions, trend scoring, Style Lock
    brand_engine.py          logo concept brief, naming, voice & tone, guidelines
    menu_engine.py           mutualised component library, Urban Crousty menu spec
    recipe_engine.py         grammage drafts, allergen mapping, procedure steps
    cost_engine.py           THE authority on food cost — deterministic, tested
    packaging_engine.py      category-specific packaging recommendations
    operations_engine.py     manuel opératoire built from real recipes
    compliance_engine.py     versioned legal rules -> applicable documents
    finance_engine.py        3-scenario CA/EBITDA projection, deterministic
    qa_engine.py             whole-project QA gate before export
    export_engine.py         MASTER_PACK folder + zip builder, blocked by QA
    asset_engine.py          ASSET_SPEC -> centralized prompt builder -> image provider
    project_engine.py        orchestrator: runs every step, logs WorkflowRun rows
  routers/               FastAPI endpoints (projects, dashboard, assets, extras, qa_export)
  seed/urban_crousty.py  runs the real pipeline to build the demo project
frontend/
  app/page.tsx                      4-step client wizard
  app/dashboard/[projectId]/page.tsx  dashboard: overview/concept/directions/brand/menu
  lib/api.ts                        typed fetch client for the backend
```

## Next steps, in priority order

1. Wire a real `SearchProvider` (Tavily/Bing/Serp) so market/visual research
   moves from "unverified AI reasoning" to sourced, dated references.
2. Replace `pricing_seed.py` / packaging cost estimates with real supplier
   price import (CSV/manual entry UI against the existing
   `suppliers`/`ingredient_prices` tables).
3. Frontend screens for: packaging/operations/legal/finance tabs (API
   already returns this data — `/api/projects/{id}/packaging|operations|legal|finance`),
   the QA report, and an "Export MASTER_PACK" button
   (`POST /api/projects/{id}/export` → `GET .../export/download`).
4. Human approval UI clicking through `draft → needs_review → approved`
   for concept/brand/menu items (brief section 43) — the status field
   already exists and is enforced by QA.
5. Kiosk-specific visual presets and packaging dielines — `asset_engine.py`'s
   `ASSET_FORMATS` and `packaging_engine.py`'s profiles are both just dicts,
   extend them.
6. Docker Compose end-to-end run once Docker is available in this
   environment (or on your deployment host) — no code changes needed.
