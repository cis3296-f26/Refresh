from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize

RANDOM_STATE = 42
LSA_THRESHOLD = 400       # decks up to this size cluster on raw TF-IDF
LSA_COMPONENTS = 100
MIN_CARDS_TO_SPLIT = 20   # clusters at or above this size are recursively sub-clustered
MAX_K = 8


@dataclass
class ClusterNode:
    name: str
    card_ids: list[int]
    keywords: list[str]
    children: list[ClusterNode] = field(default_factory=list)


def _card_text(card) -> str:
    q = (_get(card, "question") or "").strip()
    a = (_get(card, "answer") or "").strip()
    return f"{q} {q} {a}".strip()


def _vectorize(texts: Sequence[str]):
    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        sublinear_tf=True,
        max_df=0.85,
        max_features=3000,
    )
    matrix = vectorizer.fit_transform(texts)
    return matrix, vectorizer.get_feature_names_out()


def _embed(matrix) -> np.ndarray:

    n_samples, n_features = matrix.shape
    if n_samples <= LSA_THRESHOLD or n_features <= 3:
        return normalize(matrix.toarray())

    n_components = min(LSA_COMPONENTS, n_features - 1, n_samples - 1)
    svd = TruncatedSVD(n_components=n_components, random_state=RANDOM_STATE)
    return normalize(svd.fit_transform(matrix))


def _best_partition(vectors: np.ndarray, min_k: int = 2, max_k: int = MAX_K) -> np.ndarray:
    n_samples = len(vectors)
    upper_k = min(max_k, n_samples - 1)
    if upper_k < min_k:
        return np.zeros(n_samples, dtype=int)

    # Guard against all-zero rows (e.g. cards containing only stop words)
    norms = np.linalg.norm(vectors, axis=1)
    if np.any(norms == 0):
        vectors = vectors.copy()
        vectors[norms == 0] = 1e-9

    use_agglomerative = n_samples <= LSA_THRESHOLD
    best_labels = None
    best_score = -1.0

    for k in range(min_k, upper_k + 1):
        if use_agglomerative:
            model = AgglomerativeClustering(
                n_clusters=k,
                metric="cosine",
                linkage="average",
            )
            labels = model.fit_predict(vectors)
        else:
            model = KMeans(n_clusters=k, n_init="auto", random_state=RANDOM_STATE)
            labels = model.fit_predict(vectors)

        # Silhouette requires at least 2 distinct clusters
        if len(set(labels)) < 2:
            continue

        score = silhouette_score(vectors, labels, metric="cosine")
        if score > best_score:
            best_score = score
            best_labels = labels

    if best_labels is None:
        return np.zeros(n_samples, dtype=int)
    return best_labels


def _extract_keywords(
    tfidf_matrix,
    feature_names: np.ndarray,
    indices: Sequence[int],
    top_n: int = 3,
) -> list[str]:
    """Top TF-IDF terms for a cluster, preferring clean unigrams/bigrams."""
    if len(indices) == 0 or tfidf_matrix.shape[1] == 0:
        return []
    mean_scores = np.asarray(tfidf_matrix[indices].mean(axis=0)).ravel()
    top_idx = mean_scores.argsort()[::-1][:top_n]
    return [str(feature_names[i]) for i in top_idx if mean_scores[i] > 0]


def _format_name(keywords: Sequence[str]) -> str:
    if not keywords:
        return "General"
    return " · ".join(word.title() for word in keywords[:2])


def _build_nodes(
    card_ids: list[int],
    vectors: np.ndarray,
    tfidf_matrix,
    feature_names: np.ndarray,
    indices: np.ndarray,
    depth: int = 0,
    max_depth: int = 2,
) -> list[ClusterNode]:
    labels = _best_partition(vectors[indices])
    nodes: list[ClusterNode] = []

    for label in sorted(set(labels)):
        member_indices = indices[labels == label]
        member_ids = [card_ids[i] for i in member_indices]
        keywords = _extract_keywords(tfidf_matrix, feature_names, member_indices)
        name = _format_name(keywords)

        children: list[ClusterNode] = []
        if depth < max_depth and len(member_indices) >= MIN_CARDS_TO_SPLIT:
            children = _build_nodes(
                card_ids,
                vectors,
                tfidf_matrix,
                feature_names,
                member_indices,
                depth=depth + 1,
                max_depth=max_depth,
            )

        nodes.append(
            ClusterNode(
                name=name,
                card_ids=member_ids,
                keywords=keywords,
                children=children,
            )
        )

    nodes.sort(key=lambda n: len(n.card_ids), reverse=True)
    return nodes

def _get(card, key: str, default=""):
    if isinstance(card, dict):
        return card.get(key, default)
    return getattr(card, key, default)



def cluster_cards(cards: Sequence) -> list[ClusterNode]:
    if not cards:
        return []

    card_ids = [_get(c, "id", i) for i, c in enumerate(cards)]
    texts = [_card_text(c) for c in cards]

    try:
        tfidf_matrix, feature_names = _vectorize(texts)

        if len(cards) < 4:
            keywords = _extract_keywords(tfidf_matrix, feature_names, list(range(len(cards))))
            return [ClusterNode(name=_format_name(keywords), card_ids=card_ids, keywords=keywords)]

        vectors = _embed(tfidf_matrix)
        all_indices = np.arange(len(cards))
        return _build_nodes(card_ids, vectors, tfidf_matrix, feature_names, all_indices)
    except ValueError:
        # No usable words (e.g. cards with only stop words or single characters), or the cards can't be
        # grouped, so put every card in one group instead of failing
        return [ClusterNode(name="General", card_ids=card_ids, keywords=[])]