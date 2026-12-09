"""Standardized file paths and suffixes used throughout the project.

DOES NOT define any logic for the pipelines themselves, only where to read/write files.
"""

from enum import Enum
from pathlib import Path


# ==============================================================================
# FILE NAMES COLLECTION

# Parsed Data Files (Nodes and Relations from documents)
NODES_RELATIONS_FILE = "nodes_relations.json"
# saved code embeddings and description embeddings + metadata
CODE_EMBEDDINGS = "code_embeddings.npy"
DESCRIPTION_EMBEDDINGS = "description_embeddings.npy"
EMBEDDINGS_METADATA = "embedding_metadata.json"

# Graph Metadata and Metrics
GRAPH_METADATA = "graph_metadata.json"
GRAPH_METRICS = "graph_metrics.json"
GRAPH_REPORT = "graph_report.md"

# Results and Evaluation Files
RETRIEVAL_STRATEGY_COMPARISON = "retrieval_strategy_comparison.json"
RECONSTRUCT_DET_DIR = "deterministic_reconstruction"
RECON_RESULTS_JSON = "_reconstruction_results.json"
EVAL_FILE = "evaluation_results.json"

FIND_AD_PL_STEP_DIR = "retrieval_analysis"
RETRIEVAL_STRATEGIES_OUT = "retrieval_strategy_comparison.json"
RETRIEVAL_SUMMARY_OUT = "retrieval_summary.json"
RETRIEVAL_RESULT_VIZ = "retrieval_result_visualization.csv"

# for Step 4: Retrieval Experiments
RETRIEVAL_EXPERIMENTS_DIR = "retrieval_experiments"
RETRIEVAL_EXP_RESULTS = "experiment_results.json"
RETRIEVAL_EXP_SUMMARY = "experiment_summary.json"

# for Step 6: Generation Experiments
GENERATION_EXPERIMENTS_DIR = "generation_experiments"
GENERATION_EXP_SUMMARY = "generation_experiment_summary.json"


# ==============================================================================
# PATHS


class Paths(Enum):
    """
    Standardized paths used throughout the project.
    """

    # Root directory of the project - should be 'src' parent
    ROOT_DIR = Path(__file__).parent.parent.parent.parent
    DATA = ROOT_DIR / "data"
    RUNNER_TOOLS = ROOT_DIR / "runner_tools"
    ENV = ROOT_DIR / ".env"

    # DATA SOURCES SUB DIRECTORIES
    DATA_SOURCE_DIR = DATA / "src"
    DATA_CONCEPTS_DIR = DATA / "concepts"
    DATA_EXAMPLES_DIR = DATA / "examples"

    # PIPELINE ARTIFACTS DIRECTORIES
    INPUT = ROOT_DIR / "_input"
    INPUT_QUERY = ROOT_DIR / "inputs"
    OUTPUT = ROOT_DIR / "_output"
    VECTORS = ROOT_DIR / "_vectorstore"
    QUERIES = ROOT_DIR / "_queries"
    EVALS = ROOT_DIR / "_evaluations"
    TEMP = ROOT_DIR / "_temp"  # Temporary files (auto-cleaned)

    # contains imports, blueprint, parent class files (3 files)
    CONTEXT_IN = INPUT / "_context"

    def into(self) -> Path:
        """Return the path from this enum-value : `str`
        ```python
        return Path(self.value)
        ```
        """
        return Path(self.value)


# ==============================================================================
# Paths


INPUT_DIR = Paths.INPUT_QUERY.into() / "action_designators"
IMPORTS_FILE = INPUT_DIR / "_imports.py"
