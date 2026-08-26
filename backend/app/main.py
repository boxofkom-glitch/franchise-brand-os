import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.database import Base, engine
from app.routers import assets, dashboard, extras, projects, qa_export

# MVP: create tables directly from the ORM models. Swap for Alembic
# migrations once the schema needs controlled, versioned changes in
# production (see backend/README section on migrations).
Base.metadata.create_all(bind=engine)

# One-off lightweight column migrations (pre-Alembic MVP): columns added
# after their table already existed in dev DBs. Each is a safe no-op if the
# column is already there — swap for real Alembic migrations once the
# schema needs controlled, versioned changes in production.
# Catches DBAPIError broadly since "duplicate column" surfaces as
# OperationalError on SQLite but ProgrammingError on Postgres (fresh DBs
# where create_all already added the column via the ORM model).
_LIGHTWEIGHT_MIGRATIONS = [
    "ALTER TABLE recipe_ingredients ADD COLUMN slot VARCHAR DEFAULT ''",
    "ALTER TABLE menu_items ADD COLUMN packaging_style VARCHAR DEFAULT ''",
    "ALTER TABLE projects ADD COLUMN spend_cap_usd FLOAT",
    "ALTER TABLE projects ADD COLUMN logo_asset_id VARCHAR",
]
for _stmt in _LIGHTWEIGHT_MIGRATIONS:
    try:
        with engine.begin() as conn:
            conn.execute(text(_stmt))
    except DBAPIError:
        pass

app = FastAPI(title="Franchise Brand OS API", version="0.1.0")

# FRONTEND_ORIGIN: the deployed frontend's URL (e.g. Vercel), comma-separated
# if there's more than one. Falls back to localhost for local dev.
_frontend_origins = [o.strip() for o in os.environ.get("FRONTEND_ORIGIN", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", *_frontend_origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router)
app.include_router(dashboard.router)
app.include_router(assets.router)
app.include_router(extras.router)
app.include_router(qa_export.router)

# Curated reference-library photos (see app/engines/reference_library.py) —
# static, checked into the repo, no upload endpoint needed.
_static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")


@app.get("/api/health")
def health():
    return {"status": "ok"}
