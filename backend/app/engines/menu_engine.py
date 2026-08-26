"""Menu engine: category-specific component libraries that favor ingredient
mutualisation (few references, high perceived variety, good margins — brief
section 27), plus deterministic menu-building helpers.

Creative naming/description of dishes can come from the AI layer; the
component library and mutualisation logic here is deterministic data/code.

STANDING RULE (explicit user instruction, applies to EVERY concept, not
just crousty): before shipping a hero-dish spec function like
urban_crousty_bowl_specs() for burger/kebab/poke/tacos/etc., verify the
real composition of that format against actual current references (real
brands' own recipes/menus), the same way "riz crousty" was corrected here
— rice+crispy CHICKEN (never beef, never noodles/salad base). The
COMPONENT_LIBRARIES entries for burger/poke/kebab below were NOT yet put
through that verification pass and should be treated as a starting
structure, not confirmed-accurate content, until someone does the same
research pass for them.
"""

from dataclasses import dataclass, field

# One library per food_category. Keys are stable so recipe_engine and the
# frontend wizard can reference them regardless of language/copy changes.
COMPONENT_LIBRARIES: dict[str, dict[str, list[str]]] = {
    # Verified against real "riz crousty" market leaders (Tasty Crousty,
    # Crousty Game — see menu_engine module docstring): the variant driver
    # is the breaded/fried PROTEIN FORMAT + the SAUCE, on a rice (or
    # coquillettes) base — never beef, never a noodle/salad base.
    "asian_street_food": {
        "proteins": ["tenders", "nuggets", "cordon_bleu", "fish_pane", "tofu"],
        "bases": ["rice", "coquillettes"],
        "crunch": ["crispy_onion"],
        "sauces": ["sweet_chili", "bbq", "soy_sucree", "spicy", "algerienne", "boursin"],
        "toppings": ["jalapenos", "alloco", "persil"],
    },
    "burger": {
        "proteins": ["beef_patty", "chicken_patty", "smash_beef", "plant_based_patty"],
        "bases": ["brioche_bun", "potato_bun", "sesame_bun"],
        "crunch": ["crispy_onion", "pickles", "lettuce"],
        "sauces": ["burger_sauce", "bbq", "spicy_mayo", "ketchup", "mustard"],
        "toppings": ["cheddar", "bacon", "tomato", "onion", "lettuce"],
    },
    "poke": {
        "proteins": ["salmon", "tuna", "chicken", "tofu", "shrimp"],
        "bases": ["rice", "quinoa", "salad"],
        "crunch": ["sesame", "crispy_onion", "wonton_chips"],
        "sauces": ["soy_ginger", "spicy_mayo", "ponzu", "sesame_dressing"],
        "toppings": ["edamame", "avocado", "mango", "cucumber", "seaweed"],
    },
    "kebab": {
        "proteins": ["chicken", "beef", "lamb", "falafel"],
        "bases": ["pita", "flatbread", "rice_box", "salad_box"],
        "crunch": ["crispy_onion", "pickles"],
        "sauces": ["garlic", "spicy", "yogurt", "bbq"],
        "toppings": ["cabbage", "tomato", "onion", "lettuce"],
    },
}

# Default category used when a client picks a concept without an exact match
# yet — keeps the pipeline generic/extensible per brief section 2.
DEFAULT_CATEGORY = "asian_street_food"

# Sides, drinks and desserts are near-universal across French fast-food/
# street-food concepts (burger, kebab, tacos, crousty...) — only the main
# dish actually varies by concept (explicit user instruction). This is a
# WIDE, real catalog — actual brands a French QSR genuinely stocks and
# resells (that's normal retail practice, not brand-identity copying,
# which stays banned per brief section 13). The CLIENT picks from this
# catalog (see /component-options + /menu/customize-extras); the system
# never silently decides the final sides/drinks/desserts lineup for them.
# Each entry: (display_name, unit_item_component_key).
UNIVERSAL_SIDES_CATALOG: list[tuple[str, str]] = [
    ("Nems (x4)", "nems_x4"),
    ("Nems (x6)", "nems_x6"),
    ("Samoussas (x4)", "samoussas_x4"),
    ("Bricks à l'œuf (x2)", "bricks_oeuf_x2"),
    ("Tenders (x2)", "tenders_x2"),
    ("Tenders (x4)", "tenders_x4"),
    ("Nuggets (x6)", "nuggets_x6"),
    ("Wings (x6)", "wings_x6"),
    ("Mozza Sticks (x4)", "mozza_sticks_x4"),
    ("Onion Rings", "onion_rings"),
    ("Frites", "frites_nature"),
    ("Frites Cheddar", "frites_cheddar"),
    ("Frites Cheddar Bacon", "frites_cheddar_bacon"),
]

UNIVERSAL_DRINKS_CATALOG: list[tuple[str, str]] = [
    ("Coca-Cola 33cl", "coca_cola_33cl"),
    ("Coca-Cola Zero 33cl", "coca_cola_zero_33cl"),
    ("Fanta Orange 33cl", "fanta_orange_33cl"),
    ("Fanta Citron 33cl", "fanta_citron_33cl"),
    ("Sprite 33cl", "sprite_33cl"),
    ("Ice Tea (Lipton) 33cl", "lipton_ice_tea_33cl"),
    ("Oasis Tropical 33cl", "oasis_tropical_33cl"),
    ("Oasis Pomme-Cassis 33cl", "oasis_pomme_cassis_33cl"),
    ("Schweppes Agrum' 33cl", "schweppes_agrum_33cl"),
    ("Schweppes Indian Tonic 33cl", "schweppes_tonic_33cl"),
    ("Red Bull 25cl", "red_bull_25cl"),
    ("Perrier 33cl", "perrier_33cl"),
    ("San Pellegrino 50cl", "san_pellegrino_50cl"),
    ("Evian 50cl", "evian_50cl"),
    ("Cristaline 50cl", "cristaline_50cl"),
]

UNIVERSAL_DESSERTS_CATALOG: list[tuple[str, str]] = [
    ("Tiramisu (pot)", "tiramisu_pot"),
    ("Cookie", "cookie"),
    ("Brownie", "brownie"),
    ("Donut", "donut"),
    ("Churros (x5)", "churros_x5"),
    ("Fondant au chocolat", "fondant_chocolat"),
    ("Cheesecake (part)", "cheesecake_part"),
    ("Mochi Duo", "mochi_duo"),
]


@dataclass
class MenuItemSpec:
    name: str
    category: str  # bowls | sides | desserts | drinks
    components: dict[str, str] = field(default_factory=dict)  # slot -> chosen component
    description_hint: str = ""


def get_component_library(food_category: str) -> dict[str, list[str]]:
    return COMPONENT_LIBRARIES.get(food_category, COMPONENT_LIBRARIES[DEFAULT_CATEGORY])


def get_universal_catalogs() -> dict[str, list[dict[str, str]]]:
    """Full pick-list for the client-facing picker UI — 'plein plein de
    produits' to choose from by clicking, not by typing a recipe. The client
    picks which ones go on their menu (see /menu/customize-extras) — the
    system never silently decides the final sides/drinks/desserts lineup."""
    return {
        "sides": [{"name": name, "component_key": key} for name, key in UNIVERSAL_SIDES_CATALOG],
        "drinks": [{"name": name, "component_key": key} for name, key in UNIVERSAL_DRINKS_CATALOG],
        "desserts": [{"name": name, "component_key": key} for name, key in UNIVERSAL_DESSERTS_CATALOG],
    }


def build_catalog_item_spec(category: str, name: str, component_key: str) -> MenuItemSpec:
    """Turns one client-picked catalog entry into a MenuItemSpec — same
    shape as a concept-specific dish, so it flows through the same
    recipe/cost engine without special-casing."""
    return MenuItemSpec(name=name, category=category, components={"unit_item": component_key}, description_hint="")


def mutualisation_score(menu_item_specs: list[MenuItemSpec]) -> float:
    """unique_components_used / total_component_slots_filled — lower is more
    mutualised (fewer distinct SKUs to stock for the same menu breadth)."""
    total_slots = 0
    unique_components: set[str] = set()
    for spec in menu_item_specs:
        for component in spec.components.values():
            total_slots += 1
            unique_components.add(component)
    if total_slots == 0:
        return 0.0
    return round(len(unique_components) / total_slots, 3)


def urban_crousty_bowl_specs() -> list[MenuItemSpec]:
    """The demo brand's 6 signature bowls — brief section 28. Built from the
    asian_street_food component library so every bowl shares proteins/
    bases/crunch, maximizing mutualisation.

    Grounded in the REAL French "riz crousty" format (viral since ~2023-2024
    via Krousty Sabaïdi/Bordeaux and Tasty Crousty/Paris, #CroustyChallenge
    on TikTok): rice + crispy breaded/fried protein + a generous sauce, in a
    single box — never a noodle or salad base. All 6 bowls below are
    rice-based for that reason; variety comes from protein/sauce/crunch, not
    from swapping the base, matching how real "crousty" menus are actually
    structured (this was previously wrong for 2 of the 6 items — noodles/
    salad bases are a different format, not "crousty"). Same correction for
    protein: real "crousty" is always a breaded/fried protein FORMAT
    (tenders, nuggets, cordon bleu, fish pané...) — never beef.

    Verified twice against real operators: Tasty Crousty's own published
    recipe (rice + panko chicken tenders, cream-mayo + sweet&sour sauce,
    fried onions), and Crousty Game's actual build-your-own menu (rice or
    coquillettes base; tenders/nuggets/cordon bleu/fish pané/onion rings as
    protein; Sweet Chilli/BBQ/Soja Sucrée/Spicy/Algérienne/Boursin as sauce;
    jalapeños/crispy onions/alloco as extras) — confirming the exact
    mutualisation pattern this engine is built around (brief section 27):
    a handful of shared components, the PROTEIN FORMAT and SAUCE are what
    actually create the perceived variety, not the base or a long topping
    list. Applies to every concept, not just this one — see the module
    docstring above.

    Sides/drinks/desserts are NOT hardcoded here — the client picks them
    from the real, wide UNIVERSAL_*_CATALOG lists (explicit user
    instruction: don't decide for them) via /menu/customize-extras."""
    bowls = [
        MenuItemSpec(
            "The Original",
            "bowls",
            {"proteins": "tenders", "bases": "rice", "crunch": "crispy_onion", "sauces": "boursin", "toppings": "persil"},
            "Le signature maison : tenders croustillants, riz, sauce boursin.",
        ),
        MenuItemSpec(
            "Fire Crispy",
            "bowls",
            {"proteins": "tenders", "bases": "rice", "crunch": "crispy_onion", "sauces": "spicy", "toppings": "jalapenos"},
            "Tenders croustillants, sauce spicy, jalapeños — pour les amateurs de sensations fortes.",
        ),
        MenuItemSpec(
            "Soja Crunch",
            "bowls",
            {"proteins": "nuggets", "bases": "rice", "crunch": "crispy_onion", "sauces": "soy_sucree", "toppings": "persil"},
            "Nuggets croustillants, riz, sauce soja sucrée.",
        ),
        MenuItemSpec(
            "BBQ Cordon",
            "bowls",
            {"proteins": "cordon_bleu", "bases": "rice", "crunch": "crispy_onion", "sauces": "bbq", "toppings": "persil"},
            "Cordon bleu croustillant, riz, sauce BBQ.",
        ),
        MenuItemSpec(
            "Fish Algérienne",
            "bowls",
            {"proteins": "fish_pane", "bases": "rice", "crunch": "crispy_onion", "sauces": "algerienne", "toppings": "persil"},
            "Poisson pané croustillant, riz, sauce algérienne.",
        ),
        MenuItemSpec(
            "Crispy Veggie",
            "bowls",
            {"proteins": "tofu", "bases": "rice", "crunch": "crispy_onion", "sauces": "sweet_chili", "toppings": "alloco"},
            "Tofu croustillant sur riz, sauce sweet chili, alloco — version végé du signature maison.",
        ),
    ]
    return bowls


# Backward-compatible alias — historical name used by early seed scripts.
def urban_crousty_menu_specs() -> list[MenuItemSpec]:
    return urban_crousty_bowl_specs()
