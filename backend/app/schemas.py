from datetime import datetime

from pydantic import BaseModel, Field


class BriefIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    food_category: str = Field(..., min_length=1, max_length=60)
    ambiance: str = Field(..., min_length=1, max_length=200)
    palette_choice: str = Field("", max_length=60)
    country: str = Field("FR", max_length=5)


class ProjectOut(BaseModel):
    id: str
    name: str
    food_category: str
    ambiance: str
    palette_choice: str
    status: str
    progress: dict
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MenuItemOut(BaseModel):
    id: str
    name: str
    description: str
    selling_price: float
    status: str

    class Config:
        from_attributes = True


class RecipeOut(BaseModel):
    id: str
    menu_item_id: str
    recipe_cost: float
    food_cost_ratio: float
    food_cost_status: str
    allergens: list[str]
    procedure: str

    class Config:
        from_attributes = True


class RecipeSwapIn(BaseModel):
    slot: str = Field(..., min_length=1, max_length=40)
    component_key: str = Field(..., min_length=1, max_length=60)


class CustomizeExtrasIn(BaseModel):
    sides: list[str] = Field(default_factory=list)
    drinks: list[str] = Field(default_factory=list)
    desserts: list[str] = Field(default_factory=list)


class SpendCapIn(BaseModel):
    spend_cap_usd: float = Field(..., gt=0, le=50)


class LogoSelectionIn(BaseModel):
    asset_id: str = Field(..., min_length=1)


class PackagingChoiceIn(BaseModel):
    packaging_style: str = Field(..., min_length=1, max_length=60)


class ThemeSelectionIn(BaseModel):
    ambiance: str | None = None
    cadrage: str | None = None
    fond: str | None = None
    mise_en_scene: str | None = None
    lumiere: str | None = None


class DashboardOut(BaseModel):
    project: ProjectOut
    concept_ready: bool
    menu_items_count: int
    recipes_count: int
    average_food_cost: float | None
    food_cost_max_ok: bool
    rejected_recipes: list[dict]
    visuals_count: int
    workflow_runs: list[dict]
