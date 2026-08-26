import base64
import json

from openai import OpenAI

from app.config import get_settings
from app.providers.ai import (
    ImageGenerationProvider,
    ImageGenerationResult,
    StructuredGenerationResult,
    TextGenerationProvider,
    TextGenerationResult,
)

# Rough public per-image cost used only for internal AI-cost dashboards.
# Not billed to the client, purely a spend-tracking estimate — deliberately
# padded on the high side (better to under-promise budget than over-promise
# it: an under-estimate here is exactly what let real spend exceed the
# user's 1€/project cap on 2026-08-24). Verify against the account's real
# OpenAI invoice periodically; this is an estimate, not ground truth.
_IMAGE_COST_ESTIMATE_USD = {
    "gpt-image-1": 0.03,  # at quality="low" (the default for every routine generation)
}

# Per-quality-tier estimates — "low" is the default for all standard menu
# generation; "medium"/"high" are only used for deliberate one-off tests
# (explicit user request), never as the silent default, since real cost
# scales steeply with quality (this is what burned the account's original
# balance: "auto" quality defaulted to something far pricier than assumed).
IMAGE_COST_ESTIMATE_BY_QUALITY_USD = {
    "low": 0.03,
    "medium": 0.09,
    "high": 0.19,
}

# Rough per-call estimate for text generations (gpt-4.1-mini, a few hundred
# tokens in/out) — genuinely tiny (~$0.0005), but every AI call must still
# flow through the same spend ledger with NO exceptions (brief section 50 /
# explicit user instruction after the budget cap was broken by untracked calls).
TEXT_GENERATION_COST_ESTIMATE_USD = 0.001


class OpenAITextProvider(TextGenerationProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        settings = get_settings()
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = model or settings.ai_text_model

    def generate_text(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.8) -> TextGenerationResult:
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = resp.choices[0].message.content or ""
        return TextGenerationResult(content=content, provider="openai", model=self.model, raw=resp.model_dump())

    def generate_structured(
        self, system_prompt: str, user_prompt: str, *, json_schema: dict, temperature: float = 0.7
    ) -> StructuredGenerationResult:
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                    + "\n\nRespond ONLY with a JSON object matching this schema:\n"
                    + json.dumps(json_schema),
                },
                {"role": "user", "content": user_prompt},
            ],
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
        return StructuredGenerationResult(data=data, provider="openai", model=self.model, raw=resp.model_dump())


class OpenAIImageProvider(ImageGenerationProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        settings = get_settings()
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = model or settings.ai_image_model

    def generate_image(
        self, prompt: str, *, size: str = "1024x1024", background: str = "transparent", quality: str = "low"
    ) -> ImageGenerationResult:
        resp = self.client.images.generate(
            model=self.model,
            prompt=prompt,
            size=size,
            background=background if background in ("transparent", "opaque") else "opaque",
            quality=quality,  # explicit, always — "low" by default; never silently "auto"
            n=1,
        )
        b64 = resp.data[0].b64_json
        image_bytes = base64.b64decode(b64)
        cost = IMAGE_COST_ESTIMATE_BY_QUALITY_USD.get(quality, _IMAGE_COST_ESTIMATE_USD.get(self.model, 0.0))
        return ImageGenerationResult(
            image_bytes=image_bytes, provider="openai", model=self.model, cost_estimate_usd=cost
        )
