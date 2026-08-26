"""Recipe engine: turns a MenuItemSpec + component library into a structured
recipe with real grammages, then hands off to cost_engine for the
business-critical numbers. Default grammages are deterministic starting
points a chef/coach can override — never invented per-request by an LLM.
"""

from dataclasses import dataclass, field

from app.engines.menu_engine import MenuItemSpec

# Default grammage (g) per component slot for a single bowl-style portion.
# Deliberately conservative/realistic starting values for a crispy-rice-bowl
# style menu; recipe_engine callers can override per item.
DEFAULT_GRAMMAGE = {
    "proteins": 130,
    "bases": 160,
    "crunch": 20,
    "sauces": 25,
    "toppings": 30,
    "unit_item": 1,  # pre-made/bottled items (drinks, desserts) priced and portioned per unit, not per gram
}

# Slots whose quantity is a count of whole units rather than grams.
UNIT_BASED_SLOTS = {"unit_item"}

ALLERGEN_MAP = {
    "chicken": [],
    "beef": [],
    "pork": [],
    "shrimp": ["crustaceans"],
    "tofu": ["soy"],
    "rice": [],
    "noodles": ["gluten"],
    "salad": [],
    "panko": ["gluten"],
    "crispy_onion": ["gluten"],
    "crispy_rice": [],
    "seeds": ["sesame"],
    "spicy_mayo": ["egg"],
    "teriyaki": ["soy", "gluten"],
    "sweet_chili": [],
    "curry": [],
    "garlic": [],
    "cabbage": [],
    "carrot": [],
    "onion": [],
    "coriander": [],
    "pickles": [],
    "bbq": [],
    "spicy": [],
    "yogurt": ["milk"],
    # real crousty protein formats (Tasty Crousty / Crousty Game — see menu_engine)
    "tenders": ["gluten"],
    "nuggets": ["gluten"],
    "cordon_bleu": ["gluten", "milk"],
    "fish_pane": ["gluten", "fish"],
    "coquillettes": ["gluten"],
    "soy_sucree": ["soy", "gluten"],
    "algerienne": ["egg"],
    "boursin": ["milk"],
    "jalapenos": [],
    "alloco": [],
    "persil": [],
    "mochi_duo": [],
    "matcha_bar_base": ["gluten"],
    "yuzu_tea_can": [],
    "lychee_soda_can": [],
    "cold_brew_can": [],
    "still_water_bottle": [],
    # universal sides/drinks catalog (see menu_engine.UNIVERSAL_SIDES_CATALOG / UNIVERSAL_DRINKS_CATALOG)
    "nems_x4": ["gluten", "soy"],
    "nems_x6": ["gluten", "soy"],
    "tenders_x2": ["gluten"],
    "tenders_x4": ["gluten"],
    "mozza_sticks_x4": ["gluten", "milk"],
    "onion_rings": ["gluten"],
    "frites_nature": [],
    "frites_cheddar": ["milk"],
    "frites_cheddar_bacon": ["milk"],
    "soda_cola_33cl": [],
    "soda_cola_zero_33cl": [],
    "soda_orange_33cl": [],
    "soda_citron_33cl": [],
    "ice_tea_peche_33cl": [],
    "eau_plate_50cl": [],
    "eau_petillante_50cl": [],
    # extended sides catalog
    "samoussas_x4": ["gluten"],
    "bricks_oeuf_x2": ["gluten", "egg"],
    "nuggets_x6": ["gluten"],
    "wings_x6": [],
    # real-brand drinks catalog
    "coca_cola_33cl": [],
    "coca_cola_zero_33cl": [],
    "fanta_orange_33cl": [],
    "fanta_citron_33cl": [],
    "sprite_33cl": [],
    "lipton_ice_tea_33cl": [],
    "oasis_tropical_33cl": [],
    "oasis_pomme_cassis_33cl": [],
    "schweppes_agrum_33cl": [],
    "schweppes_tonic_33cl": [],
    "red_bull_25cl": [],
    "perrier_33cl": [],
    "san_pellegrino_50cl": [],
    "evian_50cl": [],
    "cristaline_50cl": [],
    # desserts catalog
    "tiramisu_pot": ["milk", "egg", "gluten"],
    "cookie": ["gluten", "egg", "milk"],
    "brownie": ["gluten", "egg", "milk"],
    "donut": ["gluten", "egg", "milk"],
    "churros_x5": ["gluten", "egg"],
    "fondant_chocolat": ["gluten", "egg", "milk"],
    "cheesecake_part": ["gluten", "egg", "milk"],
}


@dataclass
class RecipeLineDraft:
    component_key: str  # e.g. "chicken"
    quantity: float
    unit: str = "g"
    slot: str = ""  # component_library slot this line fills (proteins/bases/...)


@dataclass
class RecipeDraft:
    menu_item_name: str
    yield_portions: int
    lines: list[RecipeLineDraft] = field(default_factory=list)
    procedure_steps: list[str] = field(default_factory=list)
    allergens: list[str] = field(default_factory=list)


def build_recipe_draft(spec: MenuItemSpec, grammage_overrides: dict[str, float] | None = None) -> RecipeDraft:
    grammage = {**DEFAULT_GRAMMAGE, **(grammage_overrides or {})}
    lines: list[RecipeLineDraft] = []
    allergens: set[str] = set()

    for slot, component in spec.components.items():
        qty = grammage.get(slot, 20)
        unit = "unit" if slot in UNIT_BASED_SLOTS else "g"
        lines.append(RecipeLineDraft(component_key=component, quantity=qty, unit=unit, slot=slot))
        allergens.update(ALLERGEN_MAP.get(component, []))

    procedure = _default_procedure(spec)

    return RecipeDraft(
        menu_item_name=spec.name,
        yield_portions=1,
        lines=lines,
        procedure_steps=procedure,
        allergens=sorted(allergens),
    )


def _default_procedure(spec: MenuItemSpec) -> list[str]:
    protein_step = "Cook/reheat protein to standard internal temperature."
    if spec.category == "bowls":
        # The house format is rice + crispy breaded/fried protein — the
        # crispy texture is the defining trait, not optional.
        protein_step = "Fry/oven-crisp the breaded protein until golden and audibly crispy; drain excess oil before plating."
    steps = ["Portion base component to spec.", protein_step]
    if "crunch" in spec.components:
        steps.append(f"Add {spec.components['crunch']} for crunch just before service (never pre-soak).")
    if "sauces" in spec.components:
        steps.append(f"Dress with {spec.components['sauces']} — measured portion, not free-poured.")
    if "toppings" in spec.components:
        steps.append(f"Top with {spec.components['toppings']}.")
    steps.append("Plate, check visual standard against reference photo, serve immediately.")
    return steps


# Human-readable names for the image prompt — component keys are snake_case
# identifiers (DB/code stable keys), never what should reach a photo prompt.
INGREDIENT_DISPLAY_NAMES: dict[str, str] = {
    "tenders": "breaded crispy chicken tenders",
    "nuggets": "breaded crispy chicken nuggets",
    "cordon_bleu": "breaded crispy chicken cordon bleu, cheese visible inside",
    "fish_pane": "breaded crispy fish fillet pieces",
    "tofu": "breaded crispy tofu pieces",
    "rice": "steamed white rice",
    "coquillettes": "small pasta shells",
    "crispy_onion": "crispy fried onion bits",
    "sweet_chili": "sweet chili sauce",
    "bbq": "BBQ sauce",
    "soy_sucree": "sweet soy glaze",
    "spicy": "spicy sauce",
    "algerienne": "creamy algerienne sauce",
    "boursin": "creamy boursin cheese sauce",
    "jalapenos": "sliced pickled jalapeños",
    "alloco": "fried plantain pieces",
    "persil": "fresh chopped parsley",
}


def _display_name(component_key: str) -> str:
    return INGREDIENT_DISPLAY_NAMES.get(component_key, component_key.replace("_", " "))


# slot -> role phrase used to build the plain-language dish description.
# Sauce/protein phrasing grounded in a real reference photo (Breaking Rice
# brand's crousty product, user-provided): the protein is cut into bite-size
# pieces and heavily coated/glazed in glossy sauce that pools visibly around
# the food — not a light drizzle over distinct whole pieces.
_SLOT_ROLE = {
    "bases": "a base layer of",
    "proteins": "cut into bite-size pieces and generously coated with",
    "sauces": "",  # the sauce phrase is folded into the protein line, see below
    "crunch": "finished with a scatter of",
    "toppings": "garnished with",
}


def build_dish_visual_description(ingredient_lines: list[dict]) -> str:
    """Turns a recipe's actual ingredient lines into a plain-language
    description of what the plated dish really looks like, for the image
    prompt (asset_engine.build_prompt). Without this, an image model has no
    idea the dish is a rice bowl at all — it was generating generic fried
    food shots. `ingredient_lines`: [{"slot": ..., "ingredient_name": ...}].

    Deterministic composition text; the AI only paints the picture, it
    never decides what's actually in the bowl (brief section 4)."""
    by_slot = {line["slot"]: line["ingredient_name"] for line in ingredient_lines}

    if set(by_slot.keys()) <= {"unit_item"}:
        # Pre-made/bottled item (a side, drink, or dessert) — no bowl composition.
        name = by_slot.get("unit_item", "")
        return f"A single serving of {_display_name(name)}, shown as it's actually served — no plate composition needed."

    parts = [
        "A rice bowl dish, styled EXACTLY like a professional food-delivery hero shot, viewed so "
        "every component is clearly visible — NOT a homogeneous mushy/boiled-looking mass, every "
        "element must read as distinct and freshly assembled:"
    ]
    if "bases" in by_slot:
        parts.append(
            f"{_SLOT_ROLE['bases']} {_display_name(by_slot['bases'])}, generously filling the container "
            "as a fluffy, visibly grainy white bed — individual grains must stay distinct (not mashed), "
            "with a few flecks of chopped fresh herbs scattered directly on the rice itself, and the rice "
            "must remain VISIBLE at the front edge and sides of the container, never fully hidden,"
        )
    if "proteins" in by_slot:
        protein_line = (
            f"{_SLOT_ROLE['proteins']} {_display_name(by_slot['proteins'])} — SLICED ON THE BIAS into "
            "diagonal cutlet pieces (like a katsu cutlet cut into strips), so each piece clearly shows "
            "BOTH the golden-brown crispy breaded crust on one edge AND the tender white meat cross-"
            "section where it was sliced. Cut by hand, NOT by machine: the pieces MUST be irregular — "
            "visibly varying in width, length, and slicing angle from one piece to the next, some thicker "
            "or shorter than others, a couple slightly ragged or uneven at the crust edge. Do not repeat "
            "the same piece shape/size in a uniform row or fan — that reads as fake, artificial, computer-"
            "generated. The pieces are arranged cascading loosely and asymmetrically across the top-"
            "center of the rice, overlapping unevenly at slightly different angles, not scattered randomly "
            "and not a neat repeating pattern"
        )
        if "sauces" in by_slot:
            protein_line += (
                f", finished with a thin, glossy {_display_name(by_slot['sauces'])} drizzled in a loose "
                "zigzag pattern over the sliced pieces — some sauce visibly dripping down the sides of "
                "the pieces onto the rice below. The sauce is a light glaze, never a thick pool that "
                "drowns the crispy crust or blurs the meat's cross-section"
            )
        parts.append(protein_line + ",")
    elif "sauces" in by_slot:
        parts.append(f"lightly tossed in a thin, glossy glaze of {_display_name(by_slot['sauces'])} — not pooled or stewed,")
    for slot in ("crunch", "toppings"):
        if slot in by_slot:
            parts.append(f"{_SLOT_ROLE[slot]} {_display_name(by_slot[slot])},")
    parts.append(
        "portion fills the container generously to the brim, sauce glistening under the light. "
        "Visible wisps of steam rising off the hot food. A small side dip-sauce bowl and a fresh "
        "herb garnish sprig are placed next to the container as a staging prop — this exact staging "
        "recipe (steam + side dip bowl + herb sprig) is reused identically for every product photo, "
        "matching how real current French crispy-rice-bowl brands are actually plated and photographed."
    )
    return " ".join(parts)
