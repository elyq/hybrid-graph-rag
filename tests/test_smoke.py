"""Smoke tests for the thesis pipelines.

They need no API key and no GPU. The last test needs a running Neo4j (see the
README) and is skipped when none answers.
"""

import ast
from pathlib import Path

import pytest

from src._global.constants.paths import INPUT_DIR, Paths
from src._global.constants.pipeline_types import PipelineType
from src.metrics.code_similarity import compute_code_similarity


def test_corpus_present():
    """The PyCRAM corpus the knowledge graph is built from is in the repo."""
    for d in (Paths.DATA_SOURCE_DIR, Paths.DATA_CONCEPTS_DIR, Paths.DATA_EXAMPLES_DIR):
        assert d.into().is_dir(), d
    assert any(Paths.DATA_SOURCE_DIR.into().rglob("*.py"))


def test_ground_truth_designators_parse():
    """Every ground-truth ActionDesignator the pipelines try to regenerate is valid Python."""
    files = sorted(p for p in Path(INPUT_DIR).glob("*.py") if not p.name.startswith("_"))
    assert len(files) >= 10
    for f in files:
        ast.parse(f.read_text(), filename=str(f))


def test_pipeline_flags():
    """The four pipelines of the thesis are all selectable."""
    names = {p.value for p in PipelineType}
    assert {"one_shot", "n_shot", "naive_rag", "hybrid_graph_rag"} <= names


def test_code_similarity_identity_and_difference():
    code = "class A:\n    def perform(self):\n        return 1\n"
    same = compute_code_similarity(code, code)
    assert same.exact_match and same.char_similarity == pytest.approx(1.0)
    assert same.ast_similarity == pytest.approx(1.0)

    other = "class A:\n    def perform(self):\n        for i in range(3):\n            print(i)\n"
    diff = compute_code_similarity(code, other)
    assert not diff.exact_match
    assert diff.ast_similarity < 1.0


def test_neo4j_reachable():
    """Needs a local Neo4j 5 (NEO4J_URI / NEO4J_PASSWORD); skipped otherwise."""
    from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_store import (
        Neo4jConfig,
        Neo4jGraphStore,
    )

    store = Neo4jGraphStore(Neo4jConfig.from_env())
    try:
        store.connect()
    except Exception as e:  # no server, wrong password, ...
        pytest.skip(f"Neo4j not available: {e}")
    try:
        stats = store.get_statistics()
        assert "total_nodes" in stats
    finally:
        store.close()
