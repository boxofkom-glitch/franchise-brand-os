"""Asset engine: builds an ASSET_SPEC (brief section 24), turns it into a
prompt via a template builder (Visual DNA + Product Visual Profile + asset
type + channel — never ad-hoc strings scattered through the codebase), and
calls the configured ImageGenerationProvider. Persists status through the
generated -> review -> approved/rejected -> regenerating lifecycle (brief
section 26) — callers decide when to move past "generated".
"""

from dataclasses import dataclass, field

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.providers.ai import ImageGenerationProvider, ImageGenerationResult
from app.providers.storage import AssetStorage


class BudgetExceededError(Exception):
    def __init__(self, current_spend: float, next_cost: float, max_spend: float):
        self.current_spend = current_spend
        self.next_cost = next_cost
        self.max_spend = max_spend
        super().__init__(
            f"Generating this asset (~${next_cost:.2f}) would push project spend to "
            f"${current_spend + next_cost:.2f}, over the ${max_spend:.2f} per-project cap."
        )


def get_project_spend_usd(db: Session, project_id: str) -> float:
    """Sums the APPEND-ONLY AIGenerationLog ledger — every OpenAI call ever
    made for this project (text or image), regardless of whether the asset
    it produced was later deleted. Deleting an Asset row removes the file/
    DB row but does NOT undo the real charge already incurred — summing
    live Asset rows instead of this ledger is exactly the bug that let real
    spend silently exceed the user's 1€/project cap on 2026-08-24."""
    from app import models  # local import: avoids a circular import with models.py

    total = db.query(func.coalesce(func.sum(models.AIGenerationLog.cost_estimate_usd), 0.0)).filter(
        models.AIGenerationLog.project_id == project_id
    ).scalar()
    return round(float(total or 0.0), 4)


def log_ai_generation(db: Session, project_id: str, provider: str, model: str, generation_type: str, cost_estimate_usd: float) -> None:
    """Every single AI call — text or image — must go through this, no
    exceptions and no bypassing straight to a provider client. This is the
    ledger get_project_spend_usd sums; skipping it is how the cap broke."""
    from app import models

    db.add(
        models.AIGenerationLog(
            project_id=project_id, provider=provider, model=model,
            generation_type=generation_type, cost_estimate_usd=cost_estimate_usd, status="completed",
        )
    )
    db.commit()


def get_project_spend_cap_usd(db: Session, project_id: str) -> float:
    """The project's own cap if explicitly raised (Project.spend_cap_usd),
    otherwise the global default (~1€/concept). Raising the cap is always a
    deliberate per-project decision, never a silent global change."""
    from app import models

    settings = get_settings()
    project = db.get(models.Project, project_id)
    if project is not None and project.spend_cap_usd is not None:
        return project.spend_cap_usd
    return settings.ai_max_spend_usd_per_project


def assert_within_budget(db: Session, project_id: str, next_cost_usd: float) -> None:
    """Hard stop, not a soft warning — brief section 50 (avoid an API cost
    explosion) plus an explicit user-set ceiling of 1 EUR/project. Call this
    BEFORE every AI call (text or image); call log_ai_generation right
    after it succeeds so the next check sees the real running total."""
    cap = get_project_spend_cap_usd(db, project_id)
    current = get_project_spend_usd(db, project_id)
    if current + next_cost_usd > cap:
        raise BudgetExceededError(current, next_cost_usd, cap)

# Format presets kept as data, not hardcoded per-call (brief section 25).
# food_packshot uses an OPAQUE, real background — not a transparent cutout.
# Real Uber Eats photo guidance: a consistent, simple background repeated
# across every menu item photo reads as professional; mixed/inconsistent
# backgrounds erode trust. See visual_intelligence.MARKETPLACE_VISUAL_PROFILE
# and Style Lock's `background` field, which every product photo must reuse
# identically (explicit user instruction, grounded via Uber Eats' own docs).
ASSET_FORMATS: dict[str, dict] = {
    "food_packshot": {"size": "1024x1024", "background": "opaque"},
    "marketplace_hero": {"size": "1536x1024", "background": "opaque"},
    "marketplace_thumbnail": {"size": "1024x1024", "background": "opaque"},
    "social_post": {"size": "1024x1024", "background": "opaque"},
    "kiosk_tile": {"size": "1024x1024", "background": "opaque"},
    "logo": {"size": "1024x1024", "background": "transparent"},
    # One low-cost preview per creative direction, shown to the client
    # BEFORE committing to full menu production — avoids generating the
    # whole catalog in a direction nobody picks (explicit user request).
    "direction_preview": {"size": "1024x1024", "background": "opaque"},
}


@dataclass
class AssetSpec:
    asset_type: str
    brand_name: str
    product_name: str | None
    visual_dna: dict
    style_lock: dict
    product_visual_profile: dict = field(default_factory=dict)
    channel: str = "general"
    background: str | None = None
    # Client-picked, click-only refinements (never typed) — see
    # packaging_engine.PACKAGING_STYLE_CATALOG and
    # visual_intelligence.THEME_FUNNEL. Both are plain prompt fragments so
    # this function stays the ONLY place prompts are assembled.
    packaging_prompt_fragment: str = ""
    theme_prompt_fragment: str = ""
    # What's ACTUALLY in the dish, built from the real recipe (see
    # recipe_engine.build_dish_visual_description). Without this the image
    # model has no idea a "bowl" item is a rice bowl at all — it generates
    # generic fried-food shots instead of the real composition.
    dish_visual_description: str = ""
    # Ad-key-visual mode (user-provided "Prompt Maître — Direction
    # Artistique Crousty", 2026-08-24): text IS wanted as a deliberate
    # design element, but must be verbatim-accurate — never invented,
    # never a garbled price/slogan. price_text is optional (e.g. "10,90€").
    price_text: str | None = None
    include_typography: bool = True
    # "low" (~$0.03) by default everywhere. Only raised per-call for an
    # explicit, budget-approved client test — never a standing default.
    quality: str = "low"


# Transcribed from the user's master brief ("Prompt Maître — Direction
# Artistique Crousty"), which is the authoritative creative charter for
# this brand: role, objective, forbidden list, and instruction-priority
# order when directives conflict. Kept verbatim in spirit (translated to
# English for the image model) rather than paraphrased loosely, since the
# user wrote this precisely on purpose.
_MASTER_AD_ROLE = (
    "You are a senior art director specialized in food branding, premium fast-food/street-food "
    "advertising, and social-media campaign visuals. Your mission is NOT to create a generic "
    "fast-food image — reproduce the precise visual grammar described below (an ORIGINAL "
    "composition in that spirit, never a copy of any specific real brand's proprietary logo, "
    "mascot, or packaging design), applied to this exact product."
)

_MASTER_AD_OBJECTIVE = (
    "Goal: an ultra-professional food ad key visual, usable as-is on Instagram, TikTok, a digital "
    "screen, a menu board, or in-store display — it must read as a professional creative studio "
    "campaign, never a generic AI image. The image must be: premium, urban, young, highly "
    "graphic, energetic, appetizing, photorealistic, slightly visually aggressive, and "
    "immediately recognizable as the same brand identity across every visual."
)

_MASTER_AD_FOOD_TREATMENT = (
    "The food is the absolute HERO, shot like a high-end food ad campaign: extremely detailed "
    "texture, genuinely crispy chicken with visible breading, generous pieces, glossy sauces, "
    "melted cheese where present. The rice base MUST remain a clearly visible, unmistakable white "
    "layer — leave real gaps between protein pieces so rice shows through repeatedly across the "
    "surface, never a fully solid topping blanket that hides it. Subtle steam/heat cues where "
    "relevant, small visible herbs/toppings, sauce that drips or flows naturally (never "
    "impossibly), substantial volume, professional studio lighting, controlled depth of field, "
    "realistic micro-detail. The food must look delicious, hot, generous, and immediately edible "
    "— never plastic, rubbery, artificial, or unnaturally "
    "uniform; pieces need small natural irregularities like real food photography."
)

_MASTER_AD_COMPOSITION = (
    "Dynamic ad composition: the product occupies a large part of the frame, placed slightly "
    "off-center, in 3/4 perspective, with a slight low angle or a dynamic diagonal composition — "
    "a sense of movement and energy. Graphic splashes, particles, textures, geometric shapes, "
    "light halos, and strong shadows may support the product, but never overload the image — "
    "every graphic element must earn its place. The product must read as MORE realistic/sharp "
    "than the surrounding graphic elements, which can sit slightly softer/behind it."
)

_MASTER_AD_FORBIDDEN = (
    "Never produce: a generic fast-food ad, a basic template look, a corporate composition, a "
    "personality-less minimalist design, unrealistic floating food, sauce passing through food "
    "impossibly, deformed hands, incoherent packaging, random/garbled/misspelled text, fake "
    "lorem-ipsum text, deformed letters, invented logos, unrelated graphic elements, an overly "
    "clean/sterile image, plastic 3D-render look, cartoon rendering, stock-photo aesthetic, a "
    "dull palette, or an empty composition."
)


def _build_typography_section(spec: AssetSpec) -> str:
    if not spec.include_typography or not spec.product_name:
        return (
            "CRITICAL: absolutely no text, no words, no letters, no logo, no watermark anywhere "
            "in the image — a completely textless photograph."
        )
    exact_lines = [f'the product name "{spec.product_name}"']
    if spec.price_text:
        exact_lines.append(f'the price "{spec.price_text}"')
    exact_str = " and ".join(exact_lines)
    return (
        f"Typography is a major, deliberate part of the composition: render {exact_str} exactly "
        "as given, spelled correctly, letter for letter — verbatim accuracy on this text takes "
        "priority over every other instruction in this brief. Use a massive, condensed, bold/"
        "extra-bold, slightly sporty display typeface inspired by streetwear/sport posters, "
        "highly legible, strong visual presence — set as if composed by a real graphic designer "
        "(color from the brand palette, optional outline/shadow/slight perspective/overlap), not "
        "casually dropped onto the photo. NEVER invent additional text, slogans, or prices beyond "
        "exactly what was given above."
    )


def _build_logo_prompt(spec: AssetSpec) -> str:
    """Logo marks are not food photography — the _MASTER_AD_FOOD_TREATMENT/
    _MASTER_AD_COMPOSITION blocks below (crispy chicken, camera angle,
    plating...) don't apply. Separate, minimal path: an iconic brand mark
    that still respects the same palette/forbidden-list/consistency rules."""
    lock = spec.style_lock
    palette = lock.get("palette", {})
    parts = [
        "You are a senior brand identity designer. Design an ORIGINAL logo mark "
        f'for the food brand "{spec.brand_name}" — never a copy of any real '
        "brand's proprietary logo or mascot, an original design in the spirit "
        "of the brief below.",
        "Style: bold, iconic, flat/vector-friendly graphic mark that stays legible "
        "at small sizes (app icon, delivery-bag sticker, packaging seal). Can "
        "combine a simple graphic symbol with the brand wordmark, or be a strong "
        "wordmark-only treatment — whichever reads cleanest at a glance. Never "
        "photorealistic, never a 3D render, never a food photo.",
    ]
    if palette:
        parts.append(
            f"Brand palette — deep black, off-white, fuchsia/magenta, touches of red: {palette}. "
            "Use these colors, not an unrelated palette."
        )
    parts.append(
        f'Render the brand name "{spec.brand_name}" exactly as given, spelled correctly, letter '
        "for letter, if the mark includes a wordmark — never invent a different name or add a slogan."
    )
    parts.append(
        "Background: plain solid or transparent, isolated mark, no scene/props/food around it — "
        "this is a logo file, not a lifestyle shot."
    )
    parts.append(
        "Forbidden: garbled or misspelled text, generic clip-art look, stock-icon look, gradient-"
        "heavy 2010s startup style, photorealistic rendering, any real brand's actual logo/mascot."
    )
    return " ".join(parts)


def build_prompt(spec: AssetSpec) -> str:
    """Central prompt template — the ONLY place asset prompts are assembled,
    per brief section 24 ('do not scatter prompts through the code').
    Structure and priority order below follow the user's master art-
    direction brief verbatim (see _MASTER_AD_* constants)."""
    if spec.asset_type == "logo":
        return _build_logo_prompt(spec)

    lock = spec.style_lock
    parts = [_MASTER_AD_ROLE, _MASTER_AD_OBJECTIVE]

    if spec.product_name:
        parts.append(f"Subject: {spec.product_name}.")
    if spec.dish_visual_description:
        parts.append(spec.dish_visual_description)
    parts.append(_MASTER_AD_FOOD_TREATMENT)
    if spec.product_visual_profile:
        traits = ", ".join(f"{k}: {v}" for k, v in spec.product_visual_profile.items())
        parts.append(f"Product-specific styling: {traits}.")
    if spec.packaging_prompt_fragment:
        parts.append(f"Packaging/presentation: {spec.packaging_prompt_fragment}.")

    background_desc = lock.get("background", "clean brand-consistent studio surface")
    parts.append(
        f"Camera angle {lock.get('camera', '45_degree_overhead')}, "
        f"lighting {lock.get('lighting', 'soft_studio_directional')}, "
        f"color treatment {lock.get('color_treatment', 'high_contrast_saturated')}, "
        f"shadow {lock.get('shadow', 'soft_directional')}. {_MASTER_AD_COMPOSITION}"
    )
    # Real Uber Eats merchant photo guidance: every product photo for this
    # brand must use the EXACT SAME background — mixed backgrounds across a
    # menu read as unprofessional.
    parts.append(
        f"Background: {background_desc} — this exact background must be used identically on every "
        "product photo for this brand, never varied item to item."
    )
    theme_fragment = spec.theme_prompt_fragment or lock.get("theme_prompt_fragment", "")
    if theme_fragment:
        parts.append(f"Client-selected theme refinements: {theme_fragment}.")

    palette = lock.get("palette", {})
    if palette:
        parts.append(
            f"Brand palette — deep black, off-white, fuchsia/magenta, touches of red, optionally "
            f"one vivid secondary color when it serves the product; saturated and deliberately "
            f"spectacular, never pastel/corporate/minimalist: {palette}."
        )

    parts.append(_build_typography_section(spec))
    parts.append(_MASTER_AD_FORBIDDEN)
    parts.append(
        "Brand consistency is mandatory: even as product/text/composition change between visuals, "
        "keep the exact same palette, contrast level, graphic language, typographic style, "
        "product treatment, realism level, and visual energy, so multiple visuals shown side by "
        "side clearly read as the same brand."
    )
    return " ".join(parts)


def generate_asset(
    spec: AssetSpec,
    image_provider: ImageGenerationProvider,
    storage: AssetStorage,
    relative_path: str,
) -> tuple[str, ImageGenerationResult]:
    fmt = ASSET_FORMATS.get(spec.asset_type, {"size": "1024x1024", "background": "opaque"})
    background = spec.background or fmt["background"]
    prompt = build_prompt(spec)

    result = image_provider.generate_image(prompt, size=fmt["size"], background=background, quality=spec.quality)
    saved_path = storage.save(relative_path, result.image_bytes)
    return saved_path, result
