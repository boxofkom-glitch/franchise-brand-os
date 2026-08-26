"""AI provider abstraction.

Every engine that needs creative generation (text or images) depends on the
interfaces below, never on a concrete SDK. This lets us swap OpenAI for
another provider later by writing a new class, with zero changes to the
engines that call it.

Business-critical numbers (food cost, margins, VAT, allergens, legal
compliance) must NEVER be produced by these providers — that logic lives in
deterministic engine code (see app/engines/cost_engine.py, compliance rules).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TextGenerationResult:
    content: str
    provider: str
    model: str
    raw: dict = field(default_factory=dict)


@dataclass
class StructuredGenerationResult:
    data: dict
    provider: str
    model: str
    raw: dict = field(default_factory=dict)


@dataclass
class ImageGenerationResult:
    image_bytes: bytes
    provider: str
    model: str
    cost_estimate_usd: float = 0.0
    raw: dict = field(default_factory=dict)


class TextGenerationProvider(ABC):
    @abstractmethod
    def generate_text(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.8) -> TextGenerationResult:
        ...

    @abstractmethod
    def generate_structured(
        self, system_prompt: str, user_prompt: str, *, json_schema: dict[str, Any], temperature: float = 0.7
    ) -> StructuredGenerationResult:
        ...


class ImageGenerationProvider(ABC):
    @abstractmethod
    def generate_image(
        self, prompt: str, *, size: str = "1024x1024", background: str = "transparent", quality: str = "low"
    ) -> ImageGenerationResult:
        ...
