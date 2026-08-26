"""Packaging engine (brief section 33): deterministic packaging
recommendations based on the concept's actual needs — transport, heat,
condensation, stacking, cost, branding, recyclability — not a generic
"here's a box" answer. Data-driven so new categories are one dict entry.
"""

from dataclasses import dataclass

# Per-category packaging needs. `condensation_risk` drives vented-lid
# recommendations; `stack_height` drives rigid vs. flexible container choice.
CATEGORY_PACKAGING_PROFILES: dict[str, dict] = {
    "asian_street_food": {
        "primary_container": "kraft_bowl_rigid",
        "lid": "vented_clear_lid",  # crispy elements need airflow or they steam and go soggy
        "condensation_risk": "high",
        "condensation_mitigation": "vented lid + sauce served separately or drizzled just before sealing",
        "bag": "kraft_delivery_bag_with_brand_sticker_seal",
        "recyclability": "kraft board + PLA window, home-compostable where locally supported",
    },
    "burger": {
        "primary_container": "clamshell_box",
        "lid": "integrated",
        "condensation_risk": "medium",
        "condensation_mitigation": "vented clamshell to stop bun sogginess",
        "bag": "kraft_delivery_bag",
        "recyclability": "recycled board clamshell",
    },
    "poke": {
        "primary_container": "clear_rigid_bowl",
        "lid": "clear_flat_lid",
        "condensation_risk": "low",
        "condensation_mitigation": "chilled item, minimal condensation risk; clear lid supports the visual-freshness brand cue",
        "bag": "insulated_delivery_bag_recommended",
        "recyclability": "rPET bowl where locally recyclable",
    },
    "kebab": {
        "primary_container": "wrap_paper_or_box",
        "lid": "n/a",
        "condensation_risk": "medium",
        "condensation_mitigation": "grease-resistant paper liner, box for the boxed version",
        "bag": "kraft_delivery_bag",
        "recyclability": "grease-resistant paper, recyclable board box",
    },
}

DEFAULT_PROFILE = "asian_street_food"


@dataclass
class PackagingRecommendation:
    item_type: str
    material: str
    reason: str
    cost_estimate: float


# Rough per-unit EUR cost estimates — same "seed_estimate" transparency
# rule as ingredient pricing: not a real supplier quote until replaced.
COST_ESTIMATES_EUR = {
    "kraft_bowl_rigid": 0.28,
    "vented_clear_lid": 0.09,
    "kraft_delivery_bag_with_brand_sticker_seal": 0.22,
    "clamshell_box": 0.32,
    "kraft_delivery_bag": 0.18,
    "clear_rigid_bowl": 0.30,
    "clear_flat_lid": 0.08,
    "insulated_delivery_bag_recommended": 0.0,  # operational asset, not per-order
    "wrap_paper_or_box": 0.15,
}


def recommend_packaging(food_category: str) -> list[PackagingRecommendation]:
    profile = CATEGORY_PACKAGING_PROFILES.get(food_category, CATEGORY_PACKAGING_PROFILES[DEFAULT_PROFILE])
    recs: list[PackagingRecommendation] = []

    recs.append(
        PackagingRecommendation(
            item_type="primary_container",
            material=profile["primary_container"],
            reason=f"Condensation risk is {profile['condensation_risk']}: {profile['condensation_mitigation']}.",
            cost_estimate=COST_ESTIMATES_EUR.get(profile["primary_container"], 0.0),
        )
    )
    if profile["lid"] != "n/a":
        recs.append(
            PackagingRecommendation(
                item_type="lid",
                material=profile["lid"],
                reason="Matched to the primary container's condensation/stacking profile.",
                cost_estimate=COST_ESTIMATES_EUR.get(profile["lid"], 0.0),
            )
        )
    recs.append(
        PackagingRecommendation(
            item_type="bag",
            material=profile["bag"],
            reason="Delivery/click&collect carrier, brand-stickered for tamper-evidence and recognition.",
            cost_estimate=COST_ESTIMATES_EUR.get(profile["bag"], 0.0),
        )
    )
    recs.append(
        PackagingRecommendation(
            item_type="sticker",
            material="brand_seal_sticker",
            reason="Tamper-evident seal doubling as a low-cost branding touchpoint on every order.",
            cost_estimate=0.03,
        )
    )
    return recs


def total_packaging_cost_per_order(recommendations: list[PackagingRecommendation]) -> float:
    return round(sum(r.cost_estimate for r in recommendations), 4)


# --- Visual packaging style picker (client-facing, per product/side) ---
# Distinct from CATEGORY_PACKAGING_PROFILES above (which is the operational
# recommendation — condensation/stacking/cost). This is what the product
# actually LOOKS LIKE in a generated photo — the client picks by clicking,
# never types a description, and it becomes part of the image prompt (see
# asset_engine.build_prompt). Options reflect what's actually used across
# French QSR/street-food photography (kraft trays, clear bowls, branded
# boxes, kraft paper wraps) — not invented presentation styles.
# applicable_categories: which menu categories this presentation actually
# makes sense for (a round bowl doesn't fit fries; a paper wrap doesn't fit
# a rice bowl) — the picker is filtered per-product, never one-size-fits-all
# copy-pasted across every item (explicit user instruction).
PACKAGING_STYLE_CATALOG: list[tuple[str, str, str, tuple[str, ...]]] = [
    # (display_name, component_key, image_prompt_fragment, applicable_categories)
    ("Barquette blanche polystyrène (clamshell)", "white_clamshell",
     "served in a white polystyrene foam clamshell takeaway container — clearly ELONGATED "
     "RECTANGULAR shape (roughly 2:1 length-to-width ratio, like a small loaf-pan or hoagie "
     "container), NOT square and NOT round — hinged lid open and propped up at a dramatic angle "
     "behind the food — the dominant real-world packaging format for this dish, generic unbranded "
     "shape, not any specific brand's proprietary design",
     ("bowls",)),
    ("Barquette kraft + couvercle transparent", "kraft_tray_clear_lid",
     "served in a kraft-brown fiber takeaway tray with a clear vented plastic lid, lid on",
     ("bowls", "sides")),
    ("Bol rond transparent", "clear_round_bowl",
     "served in a clear round plastic bowl, no lid, contents fully visible from above",
     ("bowls", "desserts")),
    ("Box carton brandée, couvercle ouvert", "branded_box_open",
     "served in a branded matte cardboard takeaway box, lid open and propped behind",
     ("bowls", "desserts")),
    ("Boîte blanche", "white_box",
     "served in a plain white cardboard takeaway box, lid open, minimalist unbranded look — the dominant "
     "packaging format in this category, generic shape, not any specific brand's proprietary design",
     ("bowls",)),
    ("Cornet kraft", "kraft_cone",
     "served in a small kraft paper cone, standing upright, food visible spilling slightly over the top",
     ("sides",)),
    ("Boîte carton carrée", "cardboard_square_box",
     "served in a small square white cardboard box with open top flaps, classic nugget/finger-food box "
     "format, generic unbranded shape",
     ("sides",)),
    ("Papier kraft ouvert (wrap)", "kraft_paper_wrap",
     "wrapped in kraft paper, paper folded back open to reveal the food",
     ("sides",)),
    ("Boîte compartimentée", "compartment_box",
     "served in a compartmented black plastic takeaway box, compartments visible",
     ("bowls", "sides")),
    ("Pot / gobelet dessert", "dessert_cup",
     "served in a small clear plastic dessert cup with a flat lid",
     ("desserts",)),
    ("Sans emballage (assiette resto)", "plated_no_packaging",
     "plated on a simple ceramic plate, no takeaway packaging, dine-in presentation",
     ("bowls", "sides", "desserts")),
]


def get_packaging_style_catalog(category: str | None = None) -> list[dict[str, object]]:
    """Without `category`, returns the full catalog (each entry carries its
    own applicable_categories for client-side filtering). With `category`,
    returns only the options that actually make sense for that product
    type — never the same flat list copy-pasted for every item."""
    entries = PACKAGING_STYLE_CATALOG
    if category:
        entries = [e for e in entries if category in e[3]]
    return [
        {"name": name, "component_key": key, "applicable_categories": list(cats)}
        for name, key, _fragment, cats in entries
    ]


def get_packaging_prompt_fragment(component_key: str) -> str:
    for _name, key, fragment, _cats in PACKAGING_STYLE_CATALOG:
        if key == component_key:
            return fragment
    return ""


def is_packaging_style_valid_for_category(component_key: str, category: str) -> bool:
    for _name, key, _fragment, cats in PACKAGING_STYLE_CATALOG:
        if key == component_key:
            return category in cats
    return False
