import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String, nullable=False)
    food_category: Mapped[str] = mapped_column(String, nullable=False)
    ambiance: Mapped[str] = mapped_column(String, nullable=False)
    palette_choice: Mapped[str] = mapped_column(String, default="")
    country: Mapped[str] = mapped_column(String, default="FR")
    status: Mapped[str] = mapped_column(String, default="draft")
    # section-by-section completion tracking for the dashboard
    progress: Mapped[dict] = mapped_column(JSON, default=dict)
    # Per-project AI spend cap override in USD. NULL = use the global
    # Settings.ai_max_spend_usd_per_project default (1.00, i.e. ~1€/concept
    # per the user's original rule). Raising this is an explicit, one-off
    # decision for a specific project — never change the global default to
    # raise it for every future concept at once.
    spend_cap_usd: Mapped[float] = mapped_column(Float, nullable=True)
    # The Asset (asset_type="logo") the client picked during onboarding, out
    # of the 2-3 low-cost previews (same preview-before-commit rule as every
    # other visual). NULL until they've chosen one.
    logo_asset_id: Mapped[str] = mapped_column(String, nullable=True)

    concepts: Mapped[list["Concept"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    brand_versions: Mapped[list["BrandVersion"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    menu_categories: Mapped[list["MenuCategory"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    visual_directions: Mapped[list["VisualDirection"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    visual_dna: Mapped[list["VisualDNA"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    assets: Mapped[list["Asset"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    financial_models: Mapped[list["FinancialModel"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    workflow_runs: Mapped[list["WorkflowRun"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    packaging_items: Mapped[list["Packaging"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    procedures: Mapped[list["Procedure"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    legal_documents: Mapped[list["LegalDocument"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    approvals: Mapped[list["Approval"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Concept(Base, TimestampMixin):
    __tablename__ = "concepts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String, default="generated")
    positioning: Mapped[str] = mapped_column(Text, default="")
    target_audience: Mapped[str] = mapped_column(Text, default="")
    promise: Mapped[str] = mapped_column(Text, default="")
    differentiation: Mapped[str] = mapped_column(Text, default="")
    brand_tone: Mapped[str] = mapped_column(Text, default="")
    range_architecture: Mapped[dict] = mapped_column(JSON, default=dict)
    market_research: Mapped[dict] = mapped_column(JSON, default=dict)

    project: Mapped[Project] = relationship(back_populates="concepts")


class VisualDirection(Base, TimestampMixin):
    __tablename__ = "visual_directions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    code: Mapped[str] = mapped_column(String)  # A / B / C
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text, default="")
    palette: Mapped[dict] = mapped_column(JSON, default=dict)
    typography: Mapped[dict] = mapped_column(JSON, default=dict)
    photography: Mapped[dict] = mapped_column(JSON, default=dict)
    trend_score: Mapped[dict] = mapped_column(JSON, default=dict)
    selected: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String, default="generated")

    project: Mapped[Project] = relationship(back_populates="visual_directions")


class VisualDNA(Base, TimestampMixin):
    __tablename__ = "visual_dna"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    source_direction_id: Mapped[str] = mapped_column(String, ForeignKey("visual_directions.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String, default="draft")
    style_lock: Mapped[dict] = mapped_column(JSON, default=dict)
    data: Mapped[dict] = mapped_column(JSON, default=dict)

    project: Mapped[Project] = relationship(back_populates="visual_dna")


class BrandVersion(Base, TimestampMixin):
    __tablename__ = "brand_versions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    version: Mapped[str] = mapped_column(String, default="1.0")
    status: Mapped[str] = mapped_column(String, default="draft")
    logo_concept: Mapped[str] = mapped_column(Text, default="")
    naming_rationale: Mapped[str] = mapped_column(Text, default="")
    voice_and_tone: Mapped[dict] = mapped_column(JSON, default=dict)
    guidelines: Mapped[dict] = mapped_column(JSON, default=dict)

    project: Mapped[Project] = relationship(back_populates="brand_versions")


class MenuCategory(Base, TimestampMixin):
    __tablename__ = "menu_categories"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    name: Mapped[str] = mapped_column(String)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    project: Mapped[Project] = relationship(back_populates="menu_categories")
    items: Mapped[list["MenuItem"]] = relationship(back_populates="category", cascade="all, delete-orphan")


class MenuItem(Base, TimestampMixin):
    __tablename__ = "menu_items"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    category_id: Mapped[str] = mapped_column(String, ForeignKey("menu_categories.id"))
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text, default="")
    selling_price: Mapped[float] = mapped_column(Float, default=0.0)
    tax_rate: Mapped[float] = mapped_column(Float, default=0.10)
    status: Mapped[str] = mapped_column(String, default="draft")
    # client-picked visual packaging style for this item's photos — see
    # packaging_engine.PACKAGING_STYLE_CATALOG. Not applicable to drinks.
    packaging_style: Mapped[str] = mapped_column(String, default="")

    category: Mapped[MenuCategory] = relationship(back_populates="items")
    recipe: Mapped["Recipe"] = relationship(back_populates="menu_item", uselist=False, cascade="all, delete-orphan")


class Ingredient(Base, TimestampMixin):
    __tablename__ = "ingredients"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String, unique=True)
    unit: Mapped[str] = mapped_column(String, default="g")
    allergens: Mapped[list] = mapped_column(JSON, default=list)

    prices: Mapped[list["IngredientPrice"]] = relationship(back_populates="ingredient", cascade="all, delete-orphan")


class Supplier(Base, TimestampMixin):
    __tablename__ = "suppliers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String)
    country: Mapped[str] = mapped_column(String, default="FR")


class IngredientPrice(Base, TimestampMixin):
    __tablename__ = "ingredient_prices"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    ingredient_id: Mapped[str] = mapped_column(String, ForeignKey("ingredients.id"))
    supplier_id: Mapped[str] = mapped_column(String, ForeignKey("suppliers.id"), nullable=True)
    price: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String, default="g")
    source: Mapped[str] = mapped_column(String, default="manual_entry")
    observed_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    valid_until: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="ACTIVE")  # ACTIVE | PRICE_MISSING | EXPIRED

    ingredient: Mapped[Ingredient] = relationship(back_populates="prices")


class Recipe(Base, TimestampMixin):
    __tablename__ = "recipes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    menu_item_id: Mapped[str] = mapped_column(String, ForeignKey("menu_items.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    yield_portions: Mapped[int] = mapped_column(Integer, default=1)
    procedure: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String, default="draft")
    # code-computed fields — never set directly by the AI layer
    recipe_cost: Mapped[float] = mapped_column(Float, default=0.0)
    food_cost_ratio: Mapped[float] = mapped_column(Float, default=0.0)
    food_cost_status: Mapped[str] = mapped_column(String, default="UNCOMPUTED")
    allergens: Mapped[list] = mapped_column(JSON, default=list)

    menu_item: Mapped[MenuItem] = relationship(back_populates="recipe")
    ingredients: Mapped[list["RecipeIngredient"]] = relationship(back_populates="recipe", cascade="all, delete-orphan")


class RecipeIngredient(Base, TimestampMixin):
    __tablename__ = "recipe_ingredients"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    recipe_id: Mapped[str] = mapped_column(String, ForeignKey("recipes.id"))
    ingredient_id: Mapped[str] = mapped_column(String, ForeignKey("ingredients.id"))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String, default="g")
    # component_library slot this line fills (proteins/bases/crunch/sauces/
    # toppings/unit_item) — lets the client swap one component via a picker
    # (dropdown of real alternatives) instead of typing a recipe by hand.
    slot: Mapped[str] = mapped_column(String, default="")

    recipe: Mapped[Recipe] = relationship(back_populates="ingredients")
    ingredient: Mapped[Ingredient] = relationship()


class Asset(Base, TimestampMixin):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    asset_type: Mapped[str] = mapped_column(String)  # food_packshot | marketplace_hero | logo | ...
    menu_item_id: Mapped[str] = mapped_column(String, ForeignKey("menu_items.id"), nullable=True)
    channel: Mapped[str] = mapped_column(String, default="general")
    file_path: Mapped[str] = mapped_column(String, default="")
    prompt: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String, default="")
    model: Mapped[str] = mapped_column(String, default="")
    cost_estimate_usd: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String, default="generated")  # generated|review|approved|rejected|regenerating
    version: Mapped[int] = mapped_column(Integer, default=1)

    project: Mapped[Project] = relationship(back_populates="assets")


class FinancialModel(Base, TimestampMixin):
    __tablename__ = "financial_models"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    scenario: Mapped[str] = mapped_column(String)  # conservative | base | ambitious
    assumptions: Mapped[dict] = mapped_column(JSON, default=dict)
    results: Mapped[dict] = mapped_column(JSON, default=dict)

    project: Mapped[Project] = relationship(back_populates="financial_models")


class Packaging(Base, TimestampMixin):
    __tablename__ = "packaging"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    item_type: Mapped[str] = mapped_column(String)  # bowl | lid | bag | sticker | sleeve | ...
    material: Mapped[str] = mapped_column(String, default="")
    recommendation_reason: Mapped[str] = mapped_column(Text, default="")
    cost_estimate: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String, default="draft")

    project: Mapped[Project] = relationship(back_populates="packaging_items")


class Procedure(Base, TimestampMixin):
    __tablename__ = "procedures"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    section: Mapped[str] = mapped_column(String)  # ouverture|mise_en_place|production|service|nettoyage|fermeture|haccp
    title: Mapped[str] = mapped_column(String)
    steps: Mapped[list] = mapped_column(JSON, default=list)
    source_recipe_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="generated")  # generated|human_review|approved

    project: Mapped[Project] = relationship(back_populates="procedures")


class LegalRule(Base, TimestampMixin):
    __tablename__ = "legal_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    country: Mapped[str] = mapped_column(String, default="FR")
    rule_code: Mapped[str] = mapped_column(String, unique=True)
    description: Mapped[str] = mapped_column(Text)
    applicability: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String, default="")
    effective_date: Mapped[str] = mapped_column(String, default="")
    expiry_date: Mapped[str] = mapped_column(String, default="")
    version: Mapped[str] = mapped_column(String, default="1.0")


class LegalDocument(Base, TimestampMixin):
    __tablename__ = "legal_documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    rule_code: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String, default="generated")  # generated|human_review|approved

    project: Mapped[Project] = relationship(back_populates="legal_documents")


class Approval(Base, TimestampMixin):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    entity_type: Mapped[str] = mapped_column(String)  # concept|brand|menu_item|recipe|visual_dna|legal_document|...
    entity_id: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="draft")  # draft|generated|needs_review|approved|rejected|published
    reviewer: Mapped[str] = mapped_column(String, default="")
    notes: Mapped[str] = mapped_column(Text, default="")

    project: Mapped[Project] = relationship(back_populates="approvals")


class WorkflowRun(Base, TimestampMixin):
    __tablename__ = "workflow_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    step: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="running")  # running|completed|failed|blocked
    detail: Mapped[dict] = mapped_column(JSON, default=dict)

    project: Mapped[Project] = relationship(back_populates="workflow_runs")


class AIGenerationLog(Base, TimestampMixin):
    """Every single OpenAI call (text OR image) for a project, so the
    per-project spend cap has one real, complete ledger to sum — brief
    section 50 (AI cost dashboard: provider/model/type/project/cost/status).
    No AI call may bypass this and go straight to the provider (that gap —
    text calls and ad-hoc test calls spending real money untracked — is
    exactly what broke the 1€/project promise on 2026-08-24)."""

    __tablename__ = "ai_generation_logs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"))
    provider: Mapped[str] = mapped_column(String)
    model: Mapped[str] = mapped_column(String)
    generation_type: Mapped[str] = mapped_column(String)  # text | image
    cost_estimate_usd: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String, default="completed")  # completed|failed

    project: Mapped[Project] = relationship()
