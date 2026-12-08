from dataclasses import dataclass

import pytest

from app import clustering
from app.clustering import ClusterNode, cluster_cards


@dataclass
class FakeCard:
    id: int
    question: str
    answer: str


def _make_sample_deck() -> list[FakeCard]:
    bio = [
        ("What is osmosis?", "Movement of water across a cell membrane"),
        ("What is mitosis?", "Cell division producing two identical daughter cells"),
        ("What is meiosis?", "Cell division producing gametes with half the chromosomes"),
        ("What does mitochondria do?", "Produces ATP energy inside the cell"),
        ("What is a ribosome?", "Synthesizes proteins in the cell"),
        ("What is photosynthesis?", "Plant cells convert light energy into glucose"),
    ]
    py = [
        ("What is a Python tuple?", "An immutable sequence in Python"),
        ("What is a Python list comprehension?", "Compact syntax to build a list in Python"),
        ("What does the def keyword do in Python?", "Defines a function in Python"),
        ("What is a Python dictionary?", "A key-value mapping in Python"),
        ("What is a Python decorator?", "A function wrapping another function in Python"),
        ("What does yield do in Python?", "Turns a Python function into a generator"),
    ]
    hist = [
        ("When did World War II start?", "World War II started in 1939"),
        ("When did World War II end?", "World War II ended in 1945"),
        ("What caused World War I?", "Assassination and alliances triggered World War I"),
        ("What was the Treaty of Versailles?", "Peace treaty ending World War I"),
        ("What was the Cold War?", "Geopolitical tension after World War II"),
        ("What was D-Day in World War II?", "Allied invasion of Normandy during World War II"),
    ]
    cards = []
    cid = 0
    for group in (bio, py, hist):
        for q, a in group:
            cards.append(FakeCard(id=cid, question=q, answer=a))
            cid += 1
    return cards


def test_empty_deck():
    assert cluster_cards([]) == []


def test_tiny_deck_returns_single_cluster():
    cards = [
        FakeCard(0, "What is osmosis?", "Water movement across a membrane"),
        FakeCard(1, "What is mitosis?", "Cell division"),
        FakeCard(2, "What is ATP?", "Cellular energy"),
    ]
    nodes = cluster_cards(cards)
    assert len(nodes) == 1
    assert isinstance(nodes[0], ClusterNode)
    assert set(nodes[0].card_ids) == {0, 1, 2}
    assert nodes[0].name != ""
    assert nodes[0].children == []


def test_stopword_and_blank_cards_do_not_crash():
    cards = [
        FakeCard(0, "the and or", "is a to"),
        FakeCard(1, "", ""),
        FakeCard(2, "Python tuple", "immutable Python sequence"),
        FakeCard(3, "Python list", "mutable Python sequence"),
        FakeCard(4, "Cell mitosis", "cell division"),
    ]
    nodes = cluster_cards(cards)
    all_ids = [cid for n in nodes for cid in n.card_ids]
    assert sorted(all_ids) == [0, 1, 2, 3, 4]


def test_distinct_topics_partition_cleanly():
    cards = _make_sample_deck()
    nodes = cluster_cards(cards)

    # Every card is assigned to exactly one top-level cluster
    assigned = [cid for n in nodes for cid in n.card_ids]
    assert sorted(assigned) == list(range(len(cards)))
    assert len(nodes) >= 2

    # Sorted largest cluster first, each with a name and keywords
    sizes = [len(n.card_ids) for n in nodes]
    assert sizes == sorted(sizes, reverse=True)
    for n in nodes:
        assert n.name
        assert len(n.keywords) > 0


def test_recursive_subclustering(monkeypatch):
    monkeypatch.setattr(clustering, "MIN_CARDS_TO_SPLIT", 5)
    cards = _make_sample_deck()
    nodes = cluster_cards(cards)

    # At least one cluster of size >= 5 should be split into children
    split_nodes = [n for n in nodes if len(n.card_ids) >= 5]
    assert len(split_nodes) > 0
    for parent in split_nodes:
        assert len(parent.children) >= 1
        child_ids = [cid for c in parent.children for cid in c.card_ids]
        assert sorted(child_ids) == sorted(parent.card_ids)


def test_large_deck_lsa_kmeans_path(monkeypatch):
    # Lower threshold so the LSA + KMeans branch runs quickly in tests
    monkeypatch.setattr(clustering, "LSA_THRESHOLD", 10)
    monkeypatch.setattr(clustering, "LSA_COMPONENTS", 5)

    cards = _make_sample_deck()
    nodes = cluster_cards(cards)

    assigned = [cid for n in nodes for cid in n.card_ids]
    assert sorted(assigned) == list(range(len(cards)))
    assert len(nodes) >= 2


def test_clustering_is_deterministic():
    cards = _make_sample_deck()
    first = cluster_cards(cards)
    second = cluster_cards(cards)

    assert [(n.name, n.card_ids) for n in first] == [
        (n.name, n.card_ids) for n in second
    ]

def test_cards_with_only_stop_words_go_in_one_general_group():
    cards = [FakeCard(id=i, question="it is", answer="a 1") for i in range(5)]
    nodes = cluster_cards(cards)

    assert len(nodes) == 1
    assert nodes[0].name == "General"
    assert sorted(nodes[0].card_ids) == [0, 1, 2, 3, 4]
