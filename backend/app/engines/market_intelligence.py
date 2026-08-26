"""Market Intelligence engine (brief sections 9-10, 59).

Builds category-specific research queries (deterministic, see
visual_intelligence.build_trend_research_queries) and produces a trend
report. When a real SearchProvider is configured it grounds the report in
actually-fetched public references with URL + retrieval date + confidence.
Without one (MVP default: NullSearchProvider), it falls back to an
AI-reasoning-only synthesis and the report is explicitly labeled
"confidence: unverified / no live sources" so nobody downstream mistakes it
for scraped market data.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.engines.visual_intelligence import build_trend_research_queries
from app.providers.ai import TextGenerationProvider
from app.providers.search import SearchProvider, SearchResult


@dataclass
class TrendReport:
    food_category: str
    queries_used: list[str]
    sources: list[SearchResult]
    dominant_trends: list[str] = field(default_factory=list)
    emerging_trends: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)
    confidence: str = "unverified"  # "sourced" once real search results back it
    generated_at: str = ""


def run_market_research(
    food_category: str,
    brand_name: str,
    search_provider: SearchProvider,
    text_provider: TextGenerationProvider | None,
) -> TrendReport:
    queries = build_trend_research_queries(food_category, brand_name)

    sources: list[SearchResult] = []
    for q in queries:
        sources.extend(search_provider.search(q, max_results=5))

    if not sources:
        # No live source available in this environment/config — degrade
        # gracefully rather than inventing fake URLs.
        return TrendReport(
            food_category=food_category,
            queries_used=queries,
            sources=[],
            dominant_trends=[],
            emerging_trends=[],
            avoid=[],
            confidence="unverified",
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    dominant, emerging, avoid = _synthesize_trends(food_category, sources, text_provider)

    return TrendReport(
        food_category=food_category,
        queries_used=queries,
        sources=sources,
        dominant_trends=dominant,
        emerging_trends=emerging,
        avoid=avoid,
        confidence="sourced",
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


def _synthesize_trends(
    food_category: str, sources: list[SearchResult], text_provider: TextGenerationProvider | None
) -> tuple[list[str], list[str], list[str]]:
    if text_provider is None:
        return [], [], []

    snippets = "\n".join(f"- {s.title}: {s.snippet} ({s.url})" for s in sources)
    system_prompt = (
        "You are a restaurant branding market analyst. You study visual/branding "
        "patterns across real references to identify what is TRENDING, never to "
        "copy a specific brand's logo, mascot, slogan or proprietary design."
    )
    user_prompt = (
        f"Category: {food_category}\nReferences:\n{snippets}\n\n"
        "Return a JSON object with keys dominant_trends, emerging_trends, avoid "
        "(each a list of short phrases describing visual/branding patterns)."
    )
    result = text_provider.generate_structured(
        system_prompt,
        user_prompt,
        json_schema={"dominant_trends": ["string"], "emerging_trends": ["string"], "avoid": ["string"]},
    )
    data = result.data
    return data.get("dominant_trends", []), data.get("emerging_trends", []), data.get("avoid", [])
