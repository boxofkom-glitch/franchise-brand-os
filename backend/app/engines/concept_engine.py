"""Concept engine: turns the 4-question client brief into a full concept
(positioning, target audience, promise, differentiation, tone, range
architecture). Uses the AI text provider when configured; otherwise falls
back to a deterministic template so the pipeline still runs end-to-end
without an OPENAI_API_KEY (useful for local dev/tests/CI)."""

from dataclasses import dataclass, field

from app.providers.ai import TextGenerationProvider


@dataclass
class ConceptResult:
    positioning: str
    target_audience: str
    promise: str
    differentiation: str
    brand_tone: str
    range_architecture: dict = field(default_factory=dict)


def generate_concept(
    brand_name: str,
    food_category: str,
    ambiance: str,
    text_provider: TextGenerationProvider | None,
) -> ConceptResult:
    if text_provider is None:
        return _fallback_concept(brand_name, food_category, ambiance)

    system_prompt = (
        "You are a restaurant brand strategist working for the French market. Given a minimal "
        "client brief, produce an original, specific concept — never generic filler, never "
        "copying a real competitor's brand identity. Write ALL output text in French."
    )
    user_prompt = (
        f"Brand name: {brand_name}\nFood category: {food_category}\nAmbiance/positioning: {ambiance}\n\n"
        "Return a JSON object with keys: positioning, target_audience, promise, "
        "differentiation, brand_tone (all short paragraphs), and range_architecture "
        "(object describing how the menu range is structured, e.g. hero/core/limited-time)."
    )
    result = text_provider.generate_structured(
        system_prompt,
        user_prompt,
        json_schema={
            "positioning": "string",
            "target_audience": "string",
            "promise": "string",
            "differentiation": "string",
            "brand_tone": "string",
            "range_architecture": "object",
        },
    )
    data = result.data
    return ConceptResult(
        positioning=data.get("positioning", ""),
        target_audience=data.get("target_audience", ""),
        promise=data.get("promise", ""),
        differentiation=data.get("differentiation", ""),
        brand_tone=data.get("brand_tone", ""),
        range_architecture=data.get("range_architecture", {}),
    )


def _fallback_concept(brand_name: str, food_category: str, ambiance: str) -> ConceptResult:
    category_label = food_category.replace("_", " ")
    return ConceptResult(
        positioning=f"{brand_name} est un concept {category_label} accessible-premium pensé pour une "
        f"clientèle urbaine {ambiance}, taillé pour la livraison, le click & collect et la salle.",
        target_audience=f"Urbains de 20 à 40 ans qui veulent du {category_label} qui a l'air actuel, rapide, "
        "et qui donne envie d'être partagé — sans payer le prix d'un restaurant traditionnel.",
        promise=f"Chaque commande {category_label} a le goût et l'allure de la photo, à chaque fois.",
        differentiation="Une carte resserrée et fortement mutualisée, construite autour d'une technique "
        "signature, exécutée avec constance plutôt qu'une carte large exécutée de façon inégale.",
        brand_tone="Direct, confiant, un peu joueur — phrases courtes, zéro discours corporate.",
        range_architecture={
            "hero": "1 produit signature qui définit la marque",
            "core": "4 à 6 produits permanents partageant la même bibliothèque de composants",
            "sides_and_drinks": "accompagnements et boissons, petits boosters de panier moyen",
            "limited_time": "un emplacement carte en rotation saisonnière pour garder la carte vivante",
        },
    )
