import argparse
from multiprocessing.managers import Namespace
from pathlib import Path

from src._global.base_classes.abstract.arguments import Arguments
from src._global.constants.models import ADGenerationModel, EmbeddingModel
from src._global.constants.pipeline_types import PipelineType


class MainArgs(Arguments):
    """Class to hold command line arguments for 'main.py'."""

    only: Path | None
    skip: str | None
    progress: str | None
    pipeline: str
    name: str | None
    ret_exp: str | None
    exemplar_strategy: str
    model: str
    models: list[str] | None  # Multi-model ablation
    limit_n: int | None
    top_k: list[int] | None  # Multiple values for ablation
    take_k: int | None  # Subset selection for siblings
    threshold: float | None
    source_types: list[str] | None
    embedding_model: str

    @classmethod
    def parse(cls) -> Namespace:
        """Parse command line arguments inside 'main.py'."""

        parser = argparse.ArgumentParser(
            formatter_class=argparse.ArgumentDefaultsHelpFormatter,
            description="PyCRAM-RAG: Retrieval-Augmented Generation for PyCRAM",
            epilog="For Neo4j management (start, stats, browser), use neo.py.",
        )
        parser.add_argument(
            "-o",
            "--only",
            dest="o",
            type=Path,
            help="**Only** perform this pipeline step. Must be the _value_ of a Pipeline.[STEP], see enums.",
        )
        parser.add_argument(
            "-s",
            "--skip",
            dest="s",
            action="store",
            help="**Skip beyond** a certain pipeline step (preprocess, embed, recon, query)",
        )
        parser.add_argument(
            "-p",
            "--progress",
            dest="p",
            help="**Progress** stage to run **up to** that point.",
            action="store",
        )
        parser.add_argument(
            "-r",
            "--pipeline",
            dest="r",
            type=str,
            choices=PipelineType.get_flags(),
            help="Select which pipeline to run. We expect one of: [ "
            + ", ".join(PipelineType.get_flags())
            + " ]",
            default=PipelineType.HYBRID_GRAPH_RAG.value,
        )
        parser.add_argument(
            "-n",
            "--name",
            dest="n",
            type=str,
            help="Custom name for this experimental run (appended to timestamp)",
            default=None,
        )
        parser.add_argument(
            "-x",
            "--ret-exp",
            dest="x",
            type=str,
            choices=[
                # validation synonyms
                "validation",
                "v",
                "val",
                # by modality synonyms
                "modality",
                "m",
                "mod",
                # by strategy synonyms
                "strategy",
                "strat",
                "qs",  # query strategy short
                # full experiments synonyms
                "full",
                "f",
                # keyword filtering synonyms
                "keywords",
                "kw",
                # filter by node type synonyms
                "node-type",
                "nt",
                # full text sparse synonyms
                "tfidf",
                "sparse",
                "ft",
                # heterogeneous synonyms
                "heterogeneous",
                "het",
                "mm",  # 'multi-modal' short
                # hybrid synonyms
                "hybrid",
                "hyb",
            ],
            help="Type of retrieval experiments to run",
        )
        parser.add_argument(
            "-e",
            "--exemplar-strategy",
            dest="e",
            type=str,
            choices=["all", "s0", "s1", "s2", "s3", "s4"],
            default="all",
            help="Exemplar strategy for generation: all=run all strategies (default), s0=random sibling, s1=all siblings, s2=designator context, s3=graph reasoning, s4=iterative reasoning",
        )
        parser.add_argument(
            "-m",
            "--model",
            dest="m",
            type=str,
            choices=[m.value for m in ADGenerationModel]
            + list(ADGenerationModel.flag_map().keys()),
            default="l3",
            help="LLM model to use for generation. Accepts flags (l3, 4o, etc.) or full names. Default: l3 (llama-3.3-70b)",
        )
        parser.add_argument(
            "-M",
            "--models",
            dest="M",
            type=str,
            nargs="+",
            choices=[m.value for m in ADGenerationModel]
            + list(ADGenerationModel.flag_map().keys())
            + ["all"],
            default=None,
            help="Multiple LLM models for ablation study. Use 'all' for [gpt-4.1, gpt-4o, llama-3.3]. Overrides -m when specified.",
        )
        parser.add_argument(
            "-lim",
            "--limit-n",
            dest="lim",
            type=int,
            default=None,
            help="Limit number of action designators for testing. Applies to all pipelines: pairwise (n^2 pairs), siblings (n targets), naive RAG (n targets), hybrid graph RAG (n targets, varies by experiment/strategy)",
        )
        parser.add_argument(
            "-k",
            "--top-k",
            dest="k",
            type=int,
            nargs="+",
            default=None,
            help="Top-k limit: For naive RAG, specify one or more values for ablation (e.g., -k 1 5 10). Default: runs ablation over [1,2,5,8,12]. For siblings pipeline, single value for number of sibling ADs to use as context (default: all siblings)",
        )
        parser.add_argument(
            "--take-k",
            dest="take_k",
            type=int,
            default=None,
            help="Take only k siblings from the full set (subset selection before ranking). For siblings pipeline only. Useful for ablation studies comparing different context sizes.",
        )
        parser.add_argument(
            "-t",
            "--threshold",
            dest="t",
            type=float,
            default=None,
            help="Similarity threshold for retrieval (naive RAG pipeline only)",
        )
        parser.add_argument(
            "-src",
            "--source-types",
            dest="src",
            type=str,
            nargs="+",
            choices=["python", "rst", "markdown", "code_only", "docs_only", "all"],
            default=None,
            help="Source types for naive RAG: 'code_only' (Python), 'docs_only' (RST+Markdown), 'all' (all sources), or individual types. Default: run all three ablations",
        )
        parser.add_argument(
            "-emb",
            "--embedding-model",
            dest="emb",
            type=str,
            choices=[m.value for m in EmbeddingModel],
            default=EmbeddingModel.SENTENCE_MPNET.value,
            help="Embedding model for naive RAG pipeline",
        )
        parser.add_argument(
            "-qm",
            "--query-mode",
            dest="qm",
            type=str,
            nargs="+",
            choices=[
                "t",
                "c",
                "h",
                "a",
                "text_only",
                "code_anchored",
                "heterogeneous",
                "all",
            ],
            default=["t"],
            help="Query mode for naive RAG: 't'=text_only (default, pure NL→text embeddings), 'c'=code_anchored (NL+reference code→code embeddings), 'h'=heterogeneous (dual-modal), 'a'=all (run ablation over all modes)",
        )

        return parser.parse_args()
