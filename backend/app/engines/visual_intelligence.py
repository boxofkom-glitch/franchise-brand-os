"""Visual Intelligence engine.

Per brief sections 11-21: category-specific visual DNA profiles, three
creative directions, a trend score to compare them, and a Style Lock that
keeps every generated asset consistent. This module holds the deterministic
*structure* (profiles, scoring, style lock shape); the actual creative
copy (direction names, descriptions) is produced by the AI text provider
using these profiles as grounding — never invented from nothing, and never
copying a specific real brand (see build_direction_prompt).
"""

from dataclasses import dataclass, field

# Food-category visual DNA seeds — brief section 15. Modifiable data, not
# hardcoded into the generation logic.
CATEGORY_VISUAL_PROFILES: dict[str, dict] = {
    # Verified against multiple real current French "crousty"-format
    # operators (Breaking Rice, Krusty Gang, My Khao — user-provided
    # reference photos, 2026-08): bold thick-outline "comic" display
    # typography (often paired with a contrasting cursive/script accent
    # word), warm amber/orange OR dark neon purple-magenta color fields,
    # white foam clamshell packaging, visible steam on hot dishes, a small
    # side dip-sauce bowl + fresh herb sprig as a near-universal staging
    # prop, and — critically — the exact same background reused on every
    # single product photo for a given brand (My Khao: solid black for all
    # thumbnails).
    "asian_street_food": {
        "keywords": [
            "bold thick-outline comic-style display typography", "tactile", "high contrast",
            "food close-ups", "crispy textures", "urban", "visible steam on hot dishes",
            "small dip-sauce bowl with herb garnish as a staging prop", "warm amber/orange or neon purple-magenta fields",
        ],
        "avoid": ["generic asian clipart", "chopstick cliches", "decorative characters with no meaning", "generic mascot"],
    },
    "burger": {
        "keywords": ["macro food photography", "dramatic lighting", "texture", "cheese melt", "bold typography"],
        "avoid": ["stock fast-food look", "cheap gradients"],
    },
    "kebab": {
        "keywords": ["urban", "street culture", "typography driven", "raw materials", "night references"],
        "avoid": ["dated fast-food aesthetic"],
    },
    "poke": {
        "keywords": ["clean", "fresh", "bright", "editorial", "ingredient visibility", "premium minimalism"],
        "avoid": ["neon gradients", "clutter"],
    },
    "pizza": {
        "keywords": ["craft", "texture", "oven/fire", "contemporary italian references", "tactile photography"],
        "avoid": ["cartoon chef mascots"],
    },
    "chicken": {
        "keywords": ["crispy macro", "texture", "energetic", "bold colors", "appetite appeal"],
        "avoid": ["cheap neon"],
    },
}

DEFAULT_PROFILE_KEY = "asian_street_food"

MARKETPLACE_VISUAL_PROFILE = {
    "framing": "45-degree hero angle, product fills 70-80% of frame (top-down works well specifically for bowls/plates)",
    "background": "one single consistent background, IDENTICAL across every product photo for the brand — never varied per item",
    "contrast": "high, must read clearly as a thumbnail at 200px",
    "text_on_image": "none — platform UI already carries the name/price",
    # Grounded in Uber Eats' own merchant photo guidelines: consistent
    # angle/lighting/background across the whole menu reads as professional;
    # mixed styles erode trust, even if no single photo is exceptional.
    "source": "Uber Eats merchant photo guidelines (help.uber.com)",
}

# Theme refinement funnel — click-only (no typing), each step narrows the
# image prompt further so generated photos match what the client actually
# has in mind, without them writing a single word (explicit user request:
# "je veux vraiment une expérience client au top", "menu déroulant,
# entonnoir, pour que plus le thème choisi est précis, plus les photos
# seront comme il le veut"). Selections are stored on the locked
# VisualDNA.style_lock (see project_engine) so every future generation for
# the project uses them, not just one asset.
# Each entry: (display_name, key, image_prompt_fragment).
THEME_FUNNEL: dict[str, list[tuple[str, str, str]]] = {
    "ambiance": [
        ("Studio épuré", "studio_clean", "clean seamless studio backdrop, no props, editorial product photography"),
        ("Rue urbaine", "urban_street", "gritty urban street backdrop, concrete/asphalt texture, moody"),
        ("Chaleureux & convivial", "warm_cozy", "warm wooden table, soft ambient restaurant lighting, inviting"),
        ("Nuit néon", "neon_night", "dark background, saturated neon rim lighting, night-market energy"),
    ],
    "cadrage": [
        ("Vue du dessus", "top_down", "top-down flat-lay framing"),
        ("45° héros", "hero_45", "45-degree hero angle framing, product filling most of the frame"),
        ("Gros plan macro", "macro_close", "extreme macro close-up, texture-focused framing"),
    ],
    "fond": [
        ("Transparent", "transparent_bg", "transparent background, isolated product cutout"),
        ("Couleur de marque", "brand_color_bg", "solid brand-color background"),
        ("Surface réelle", "real_surface_bg", "realistic table/counter surface background, shallow depth of field"),
    ],
    "mise_en_scene": [
        ("Minimaliste", "minimal_styling", "minimal styling, product only, no extra props"),
        ("Stylisé", "styled_props", "styled with sauce drizzle, fresh garnish, subtle steam"),
        ("Lifestyle complet", "lifestyle_full", "full lifestyle scene, hands interacting with the product, in-context setting"),
    ],
    "lumiere": [
        ("Douce & diffuse", "soft_diffused", "soft diffused studio lighting, minimal shadow"),
        ("Dramatique", "dramatic_contrast", "hard directional dramatic lighting, strong shadow"),
        ("Golden hour", "golden_hour", "warm golden-hour natural light"),
        ("Néon coloré", "colored_neon", "colored neon directional lighting"),
    ],
}


def get_theme_funnel_catalog() -> dict[str, list[dict[str, str]]]:
    return {
        step: [{"name": name, "key": key} for name, key, _fragment in options]
        for step, options in THEME_FUNNEL.items()
    }


def build_theme_prompt_fragment(selections: dict[str, str]) -> str:
    """selections: {funnel_step: chosen_key}. Returns the combined prompt
    fragment for whatever the client actually picked — steps left unset are
    simply omitted, never guessed."""
    fragments = []
    for step, chosen_key in selections.items():
        options = THEME_FUNNEL.get(step, [])
        match = next((fragment for _name, key, fragment in options if key == chosen_key), None)
        if match:
            fragments.append(match)
    return ", ".join(fragments)


@dataclass
class TrendScore:
    relevance: int
    modernity: int
    category_fit: int
    distinctiveness: int
    premium_perception: int

    @property
    def average(self) -> float:
        vals = [self.relevance, self.modernity, self.category_fit, self.distinctiveness, self.premium_perception]
        return round(sum(vals) / len(vals), 1)


@dataclass
class CreativeDirection:
    code: str
    name: str
    description: str
    palette: dict
    typography: dict
    photography: dict
    trend_score: TrendScore


def get_visual_profile(food_category: str) -> dict:
    return CATEGORY_VISUAL_PROFILES.get(food_category, CATEGORY_VISUAL_PROFILES[DEFAULT_PROFILE_KEY])


def build_trend_research_queries(food_category: str, brand_name: str) -> list[str]:
    """Category-specific search queries — brief section 9. Deterministic
    query construction; the actual fetching happens in market_intelligence.py
    via whatever search provider is configured."""
    base_terms = {
        "asian_street_food": [
            "crispy rice bowl branding",
            "asian street food restaurant identity",
            "crispy chicken rice bowl packaging",
            "asian fast casual branding",
        ],
        "burger": ["modern burger branding", "smash burger branding", "burger packaging design"],
        "kebab": ["modern kebab branding", "premium kebab restaurant identity", "kebab packaging"],
        "poke": ["poke bowl branding", "poke restaurant identity"],
        "pizza": ["modern pizza branding", "craft pizza restaurant identity"],
        "chicken": ["fried chicken branding", "crispy chicken restaurant identity"],
    }
    queries = base_terms.get(food_category, base_terms[DEFAULT_PROFILE_KEY])
    return queries


def score_direction(relevance: int, modernity: int, category_fit: int, distinctiveness: int, premium_perception: int) -> TrendScore:
    for v in (relevance, modernity, category_fit, distinctiveness, premium_perception):
        if not 0 <= v <= 100:
            raise ValueError("trend score components must be 0-100")
    return TrendScore(relevance, modernity, category_fit, distinctiveness, premium_perception)


def rank_directions(directions: list[CreativeDirection]) -> list[CreativeDirection]:
    return sorted(directions, key=lambda d: d.trend_score.average, reverse=True)


def build_style_lock(direction: CreativeDirection) -> dict:
    """Every asset for the project must be generated against this same
    lock (brief section 21) so the whole visual system stays coherent."""
    return {
        "camera": direction.photography.get("camera", "45_degree_overhead"),
        "lens": direction.photography.get("lens", "macro_85mm_equivalent"),
        "lighting": direction.photography.get("lighting", "soft_studio_directional"),
        "background": direction.photography.get("background", "brand_background_or_transparent"),
        "color_treatment": direction.photography.get("color_treatment", "high_contrast_saturated"),
        "shadow": direction.photography.get("shadow", "soft_directional"),
        "composition": direction.photography.get("composition", "product_fills_70pct_frame"),
        "texture_emphasis": True,
        "palette": direction.palette,
        "typography": direction.typography,
    }
