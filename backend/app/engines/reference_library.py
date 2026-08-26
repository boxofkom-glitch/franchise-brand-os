"""Curated internal reference library for the "game mode" builder.

Explicit user decision (2026-08-25): rather than wiring a paid live search
API (Bing/Serp/Tavily — a new subscription beyond OpenAI) to fetch a
reference photo on every client click, this module ships a small, free,
hand-curated library instead. Captions are grounded in the real-market
research already done this session (Crousty Game, Breaking Rice, My Khao,
a real katsu reference photo) — never invented. New categories/concepts get
their own research pass and their own entries here, the same standing rule
already documented in menu_engine.py.

Each entry pairs a short, human, CLIENT-facing caption (what the game-mode
card shows) with the existing AI-prompt fragment already used elsewhere
(packaging_engine, visual_intelligence, menu_engine) — this module adds the
caption/photo layer on top, it does not duplicate the prompt logic.
"""

from dataclasses import dataclass

from app.engines import menu_engine, packaging_engine, visual_intelligence


@dataclass
class ReferenceEntry:
    key: str
    name: str
    client_caption: str
    reference_image_url: str | None = None


# Only breaded proteins actually get the katsu-style bias-slice treatment
# (recipe_engine.build_dish_visual_description) — the one real reference
# photo in the library applies to all of them.
_KATSU_REFERENCE_IMAGE = "/static/reference/katsu_slice_reference.png"
_KATSU_PROTEINS = {"tenders", "nuggets", "cordon_bleu", "fish_pane"}

# component_key -> short client-facing caption. Grounded in this session's
# market research (see menu_engine.py docstring for sourcing); not yet
# researched categories fall back to the raw display name (no invented claim).
_COMPONENT_CAPTIONS: dict[str, str] = {
    "tenders": "Tenders de poulet pané et frits, le format le plus vendu sur les riz crousty en France.",
    "nuggets": "Nuggets de poulet pané, même panure que les tenders — un seul stock, deux formats.",
    "cordon_bleu": "Cordon bleu pané (poulet + fromage fondant), variante premium sur la même base panée.",
    "fish_pane": "Poisson pané (colin/cabillaud), variante pêcheur sur la même panure.",
    "tofu": "Tofu pané croustillant, alternative végé sur la même base panée.",
    "rice": "Riz blanc vapeur légèrement collant — la base historique du riz crousty.",
    "coquillettes": "Coquillettes en base alternative, vue chez certaines enseignes crousty (variante gourmande).",
    "crispy_onion": "Oignons frits croustillants — l'élément croquant signature du riz crousty.",
    "sweet_chili": "Sauce sucrée-pimentée (sweet chili), la plus demandée sur les bols asiatiques.",
    "bbq": "Sauce BBQ fumée, un classique universel toutes cuisines confondues.",
    "soy_sucree": "Sauce soja sucrée façon teriyaki, très demandée sur les formats riz + poulet pané.",
    "spicy": "Sauce pimentée type sriracha/spicy mayo, pour une version relevée.",
    "algerienne": "Sauce algérienne (mayo + harissa), classique fast-food français, twist local.",
    "boursin": "Sauce fromagère type boursin/ail-fines herbes, très demandée en France.",
    "jalapenos": "Jalapeños tranchés, pour le peps et le visuel piquant.",
    "alloco": "Alloco (banane plantain frite), touche street-food de plus en plus vue en France.",
    "persil": "Persil frais ciselé, garniture fraîcheur finale.",
}

_PACKAGING_CAPTIONS: dict[str, str] = {
    "white_clamshell": "Barquette blanche rectangulaire à charnière — le format le plus vu sur les riz crousty en France.",
    "kraft_tray_clear_lid": "Barquette kraft + couvercle transparent, look traiteur premium.",
    "clear_round_bowl": "Bol rond transparent, contenu visible — look healthy/poke.",
    "branded_box_open": "Box carton brandée, couvercle ouvert et incliné — très photogénique.",
    "white_box": "Boîte blanche minimaliste, look épuré.",
    "kraft_cone": "Cornet kraft, pour grignoter un side à la main.",
    "cardboard_square_box": "Petite boîte carrée type boîte à nuggets.",
    "kraft_paper_wrap": "Papier kraft replié, format street-food à la main.",
    "compartment_box": "Boîte à compartiments, pour séparer plat et sides.",
    "dessert_cup": "Petit pot dessert avec couvercle plat.",
    "plated_no_packaging": "Assiette resto, sans emballage — présentation dine-in.",
}

_THEME_CAPTIONS: dict[str, str] = {
    "studio_clean": "Fond studio épuré, look pub premium.",
    "urban_street": "Ambiance rue urbaine, béton/asphalte, esprit street food.",
    "warm_cozy": "Ambiance chaleureuse, bois et lumière douce.",
    "neon_night": "Néon nuit, énergie night-market.",
    "top_down": "Vue du dessus (flat lay).",
    "hero_45": "Angle héros à 45°, produit qui remplit le cadre.",
    "macro_close": "Gros plan macro, texture en avant.",
    "transparent_bg": "Fond transparent, packshot détouré.",
    "brand_color_bg": "Fond uni couleur de marque.",
    "real_surface_bg": "Fond surface réelle (table/comptoir), flou d'arrière-plan.",
    "minimal_styling": "Style minimaliste, produit seul.",
    "styled_props": "Stylisé avec sauce, garniture fraîche, vapeur légère.",
    "lifestyle_full": "Scène lifestyle complète, mains qui interagissent avec le produit.",
    "soft_diffused": "Lumière douce et diffuse, ombre minimale.",
    "dramatic_contrast": "Lumière dramatique, ombres marquées.",
    "golden_hour": "Lumière dorée naturelle, golden hour.",
    "colored_neon": "Éclairage néon coloré directionnel.",
}


def _component_entry(key: str, name: str) -> ReferenceEntry:
    return ReferenceEntry(
        key=key,
        name=name,
        client_caption=_COMPONENT_CAPTIONS.get(key, name),
        reference_image_url=_KATSU_REFERENCE_IMAGE if key in _KATSU_PROTEINS else None,
    )


def get_builder_categories(food_category: str) -> dict[str, list[dict[str, object]]]:
    """Assembles every click-only category for the 'game mode' builder,
    each option enriched with a client-facing caption (and a reference
    photo where the library actually has one — never a fabricated claim
    that a photo exists). Same underlying data as the existing per-category
    endpoints (component library, packaging catalog, theme funnel) — this
    just merges them into one client-ready payload."""
    library = menu_engine.get_component_library(food_category)
    result: dict[str, list[dict[str, object]]] = {}

    for slot, keys in library.items():
        result[slot] = [
            _component_entry(key, key.replace("_", " ").title()).__dict__ for key in keys
        ]

    packaging_entries = []
    for name, key, _fragment, categories in packaging_engine.PACKAGING_STYLE_CATALOG:
        packaging_entries.append(
            {
                "key": key,
                "name": name,
                "client_caption": _PACKAGING_CAPTIONS.get(key, name),
                "reference_image_url": None,
                "applicable_categories": list(categories),
            }
        )
    result["packaging"] = packaging_entries

    theme_entries: dict[str, list[dict[str, object]]] = {}
    for step, options in visual_intelligence.THEME_FUNNEL.items():
        theme_entries[step] = [
            {
                "key": key,
                "name": name,
                "client_caption": _THEME_CAPTIONS.get(key, name),
                "reference_image_url": None,
            }
            for name, key, _fragment in options
        ]
    result["theme"] = theme_entries  # type: ignore[assignment]

    catalogs = menu_engine.get_universal_catalogs()
    for dimension in ("sides", "drinks", "desserts"):
        result[dimension] = [
            {
                "key": entry["component_key"],
                "name": entry["name"],
                "client_caption": entry["name"],
                "reference_image_url": None,
            }
            for entry in catalogs[dimension]
        ]

    return result
