"""
deduplicator.py

Semantic news deduplication adapted from Stock News Feed's Deduplicator.

Two-stage pipeline:
1. Exact article_id deduplication (against both batch and DB).
2. Bucket-scoped cosine similarity deduplication using all-MiniLM-L6-v2
   (threshold default 0.82):
   - Intra-batch pairwise check (tie-breaker: keep longer/more descriptive title).
   - Against-DB check using stored 384-d normalized vectors (never re-encodes DB rows).
"""

import logging
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.config import settings
from app.news.schemas import NewsArticle

logger = logging.getLogger(__name__)

MODEL_NAME = "all-MiniLM-L6-v2"

# Lazy singleton so FastAPI boots in <1s instead of loading torch at import time.
_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading sentence-transformer model: %s", MODEL_NAME)
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def bucket_key(article: NewsArticle) -> Tuple[str, str]:
    """Scope semantic similarity comparisons to the same stock/sector/market bucket."""
    entity = article.symbol or article.sector or "NIFTY"
    return (article.category, entity)


class SemanticDeduplicator:
    """Executes exact + semantic deduplication and returns articles with embeddings."""

    def __init__(self, similarity_threshold: Optional[float] = None) -> None:
        self.threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.NEWS_SIMILARITY_THRESHOLD
        )

    @staticmethod
    def exact_dedup(
        candidates: List[NewsArticle],
        existing_ids: set[str],
    ) -> List[NewsArticle]:
        """Eliminate exact article_id duplicates within batch and against DB."""
        seen = set(existing_ids)
        unique: List[NewsArticle] = []
        for article in candidates:
            if article.article_id in seen:
                continue
            seen.add(article.article_id)
            unique.append(article)
        return unique

    def deduplicate_with_embeddings(
        self,
        candidates: List[NewsArticle],
        existing_ids: set[str],
        existing_bucket_embeddings: Dict[Tuple[str, str], List[List[float]]],
    ) -> List[Tuple[NewsArticle, List[float]]]:
        """
        Return list of (unique_article, normalized_384d_embedding) ready for DB insert.
        """
        # Stage 1: Exact ID deduplication
        unique_candidates = self.exact_dedup(candidates, existing_ids)
        if not unique_candidates:
            return []

        # Partition by (category, symbol or sector or "NIFTY")
        buckets: Dict[Tuple[str, str], List[NewsArticle]] = {}
        for article in unique_candidates:
            buckets.setdefault(bucket_key(article), []).append(article)

        model = _get_model()
        kept: List[Tuple[NewsArticle, List[float]]] = []

        # Stage 2: Bucket-scoped semantic similarity deduplication
        for key, group in buckets.items():
            titles = [a.title for a in group]
            embeddings = model.encode(titles, normalize_embeddings=True)
            embeddings = np.asarray(embeddings, dtype=np.float32)

            # 2a. Intra-batch pairwise deduplication (keep longer title on tie)
            dropped_indices: set[int] = set()
            if len(group) > 1:
                sim_matrix = np.dot(embeddings, embeddings.T)
                for i in range(len(group)):
                    if i in dropped_indices:
                        continue
                    for j in range(i + 1, len(group)):
                        if j in dropped_indices:
                            continue
                        if sim_matrix[i][j] >= self.threshold:
                            if len(group[i].title) < len(group[j].title):
                                dropped_indices.add(i)
                                break
                            else:
                                dropped_indices.add(j)

            # 2b. Against-DB deduplication using pre-stored embeddings
            db_vecs_raw = existing_bucket_embeddings.get(key, [])
            db_matrix = (
                np.asarray(db_vecs_raw, dtype=np.float32)
                if db_vecs_raw
                else None
            )

            for i, article in enumerate(group):
                if i in dropped_indices:
                    continue

                vec = embeddings[i]
                if db_matrix is not None and db_matrix.size > 0:
                    sims = np.dot(db_matrix, vec)
                    if float(np.max(sims)) >= self.threshold:
                        continue

                kept.append((article, vec.tolist()))

        logger.info(
            "Semantic dedup: %d candidates -> %d exact-unique -> %d semantic-unique (threshold=%.2f)",
            len(candidates),
            len(unique_candidates),
            len(kept),
            self.threshold,
        )
        return kept
