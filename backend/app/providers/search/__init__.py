"""Web/search provider abstraction (brief section 59: research must be
sourced, dated, and confidence-rated — never invented).

No concrete implementation ships in the MVP because it requires a paid
search API key (Bing/Serp/Tavily/etc, distinct from OPENAI_API_KEY). Add one
by implementing SearchProvider and wiring it in market_intelligence.py —
no other engine code needs to change.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    source: str
    retrieved_at: str


class SearchProvider(ABC):
    @abstractmethod
    def search(self, query: str, *, max_results: int = 5) -> list[SearchResult]:
        ...


class NullSearchProvider(SearchProvider):
    """Returns no results. Used until a real search API key is configured,
    so the pipeline degrades to AI-reasoning-only market signal (clearly
    flagged as such) instead of crashing or fabricating sources."""

    def search(self, query: str, *, max_results: int = 5) -> list[SearchResult]:
        return []
