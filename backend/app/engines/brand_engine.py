"""Brand engine: produces the naming rationale, logo concept brief, voice &
tone, and brand guideline structure from the concept + selected Visual DNA.
The actual logo *image* is produced by asset_engine via the image provider;
this module produces the creative brief that asset_engine's prompt builder
consumes, plus the textual brand guideline content."""

from dataclasses import dataclass, field

from app.providers.ai import TextGenerationProvider


@dataclass
class BrandGuideline:
    logo_concept: str
    naming_rationale: str
    voice_and_tone: dict = field(default_factory=dict)
    guidelines: dict = field(default_factory=dict)


def generate_brand_guideline(
    brand_name: str,
    positioning: str,
    visual_dna: dict,
    text_provider: TextGenerationProvider | None,
) -> BrandGuideline:
    if text_provider is None:
        return _fallback_guideline(brand_name, positioning, visual_dna)

    system_prompt = (
        "You are a senior brand designer working for the French market. Produce a logo concept "
        "BRIEF (a description for an image generator, not an actual image) and brand guideline "
        "text, grounded in the given Visual DNA. Never describe a logo that copies a specific "
        "real company's mark. Write ALL output text in French."
    )
    user_prompt = (
        f"Brand: {brand_name}\nPositioning: {positioning}\nVisual DNA: {visual_dna}\n\n"
        "Return JSON with keys: logo_concept, naming_rationale, voice_and_tone "
        "(object with tone_words, writing_rules), guidelines (object with "
        "logo_usage, clear_space, color_usage, typography_usage)."
    )
    result = text_provider.generate_structured(
        system_prompt,
        user_prompt,
        json_schema={
            "logo_concept": "string",
            "naming_rationale": "string",
            "voice_and_tone": "object",
            "guidelines": "object",
        },
    )
    data = result.data
    return BrandGuideline(
        logo_concept=data.get("logo_concept", ""),
        naming_rationale=data.get("naming_rationale", ""),
        voice_and_tone=data.get("voice_and_tone", {}),
        guidelines=data.get("guidelines", {}),
    )


def _fallback_guideline(brand_name: str, positioning: str, visual_dna: dict) -> BrandGuideline:
    palette = visual_dna.get("palette", {})
    return BrandGuideline(
        logo_concept=f"Logotype pour '{brand_name}' dans une typographie display condensée et forte, "
        f"associée à un pictogramme géométrique abstrait évoquant la texture croustillante/grillée — "
        f"pas de clipart, pas de mascotte, pas de script décoratif.",
        naming_rationale=f"'{brand_name}' est court, mémorisable, et lisible même réduit en icône d'app.",
        voice_and_tone={
            "tone_words": ["direct", "confiant", "urbain", "un peu joueur"],
            "writing_rules": ["phrases courtes", "aucun jargon corporate", "toujours précis plutôt que vague"],
        },
        guidelines={
            "logo_usage": "Ne jamais déformer, recolorer hors palette validée, ou placer sur fond à faible contraste.",
            "clear_space": "Espace de protection minimum = hauteur de capitale du logotype sur tous les côtés.",
            "color_usage": f"Palette principale : {palette}",
            "typography_usage": visual_dna.get("typography", {}),
        },
    )
