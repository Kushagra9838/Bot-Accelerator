"""Knowledge profiles: presets that tune retrieval for what a bot is used for.

Choosing a profile fills in the bot's RAG settings; admins can still adjust each value.
The index strategy (exact vs HNSW) is NOT part of a profile: it's chosen automatically
from the bot's actual size in app.services.retrieval.

Similarity thresholds are starting points; confirm them with Test search for the
embedding model in use.
"""

from typing import TypedDict


class ProfileSettings(TypedDict):
    chunk_size: int
    chunk_overlap: int
    top_k: int
    min_similarity: float
    hybrid_search: bool
    context_window: int


class Profile(TypedDict):
    id: str
    label: str
    description: str
    best_for: str
    settings: ProfileSettings


PROFILES: list[Profile] = [
    {
        "id": "general",
        "label": "General",
        "description": "Balanced settings for mixed content.",
        "best_for": "Websites, company info, a mix of documents",
        "settings": {
            "chunk_size": 1200,
            "chunk_overlap": 200,
            "top_k": 5,
            "min_similarity": 0.25,
            "hybrid_search": False,
            "context_window": 0,
        },
    },
    {
        "id": "faq",
        "label": "FAQ & support",
        "description": "Small, precise chunks and a stricter threshold, so each answer comes from the right entry.",
        "best_for": "FAQs, policies, return and warranty rules, opening hours",
        "settings": {
            "chunk_size": 600,
            "chunk_overlap": 100,
            "top_k": 4,
            "min_similarity": 0.35,
            "hybrid_search": False,
            "context_window": 0,
        },
    },
    {
        "id": "catalog",
        "label": "Product catalog",
        "description": "Hybrid search finds exact model names, trims and stock numbers; more results for comparisons.",
        "best_for": "Model lineups, price lists, specs, inventory",
        "settings": {
            "chunk_size": 800,
            "chunk_overlap": 100,
            "top_k": 8,
            "min_similarity": 0.2,
            "hybrid_search": True,
            "context_window": 0,
        },
    },
    {
        "id": "manuals",
        "label": "Manuals & long documents",
        "description": "Larger chunks plus the passages around each match, so step-by-step explanations stay intact.",
        "best_for": "Owner's manuals, handbooks, technical guides",
        "settings": {
            "chunk_size": 1500,
            "chunk_overlap": 250,
            "top_k": 6,
            "min_similarity": 0.25,
            "hybrid_search": False,
            "context_window": 1,
        },
    },
]

PROFILE_IDS = {p["id"] for p in PROFILES}
