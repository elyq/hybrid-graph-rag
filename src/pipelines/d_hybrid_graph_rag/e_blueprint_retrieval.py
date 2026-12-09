"""Blueprint runner for batch strategy experiments."""

__author__ = ["Janne Elias Gorsolke"]

import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from neo4j import Driver


from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import (
    OUTPUT_DIR,
    RetrievalExpType,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval.experiments.comparison import (
    StrategyComparisonResult,
    StrategyResult,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval.retriever import (
    ActionDesigntorRetriever,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval.retriever.base import AD_INPUT_DIR
from src.pipelines.d_hybrid_graph_rag.ad_retrieval.retriever.helpers import (
    create_implicit_concept,
)
from src._global.constants.action_designators import ActionDesignatorType
from src.metrics.code_similarity import compute_code_similarity
from src.tools.pretty_print import banner


class BlueprintRunner:
    """
    Runs blueprint retrieval for all ActionDesignators with leave-one-out evaluation.

    Now includes strategy comparison experiment with per-ActionDesignator output.
    """

    def __init__(
        self,
        driver: Driver,
        run_id: str,
        output_base_dir: Path,
        neo4j_database: str = "neo4j",
        input_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ):
        self.driver = driver
        self.run_id = run_id
        self.output_base_dir = output_base_dir
        self.database = neo4j_database
        self.input_dir = input_dir or AD_INPUT_DIR
        self.output_dir = output_dir or OUTPUT_DIR
        self.retriever = ActionDesigntorRetriever(
            driver=driver,
            run_id=run_id,
            output_base_dir=output_base_dir,
            neo4j_database=neo4j_database,
        )
        # Initialize CodeBERT embedding function for similarity computation
        self._code_embedding_fn = self.retriever.neo4j_retriever._embed_code_query

        # Cache for ground truth embeddings (computed once per action, reused across strategies)
        self._ground_truth_embedding_cache: Dict[str, Any] = {}

    def get_code_embedding_fn(self) -> callable:
        """
        Return the CodeBERT embedding function for code similarity computation.

        Returns:
            Function that takes code string and returns embedding numpy array
        """
        return self._code_embedding_fn

    def _load_ground_truth(self, ad_type: ActionDesignatorType) -> Optional[str]:
        """Load ground truth ActionDesignator source code."""
        patterns = [
            f"{ad_type.value.lower()}.py",
            f"{ad_type.class_name().lower()}.py",
            f"{ad_type.value}.py",
        ]

        for pattern in patterns:
            filepath = self.input_dir / pattern
            if filepath.exists():
                with open(filepath, "r", encoding="utf-8") as f:
                    return f.read()

        return None

    def run_strategy_experiment(
        self,
        strategies: Optional[List[RetrievalExpType]] = None,
        actions: Optional[List[ActionDesignatorType]] = None,
    ) -> StrategyComparisonResult:
        """
        Run the strategy comparison experiment with per-ActionDesignator output.

        For each ActionDesignator, creates a folder containing:
        - ground_truth.py: The original ActionDesignator code
        - {strategy_name}.py: Retrieved code for each strategy
        - results.json: JSON with metrics for this action only

        Args:
            strategies: Which strategies to test (default: all)
            actions: Which actions to test (default: all)

        Returns:
            StrategyComparisonResult with detailed metrics per strategy
        """
        import time

        strategies = strategies or list(RetrievalExpType)
        actions = actions or list(ActionDesignatorType)

        result = StrategyComparisonResult(total_actions=len(actions))

        for strategy in strategies:
            result.strategy_results[strategy] = []

        banner("STRATEGY COMPARISON EXPERIMENT")

        print(f"Strategies: {[s.value for s in strategies]}")
        print(f"Actions: {len(actions)}")
        print(f"Total combinations: {len(actions) * len(strategies)}")
        print(f"\nOptimizations enabled:")
        print(f"  ✓ Single CodeBERT model (no redundant loading)")
        print(f"  ✓ Ground truth embedding cache")

        # Create base output directory
        experiment_dir = self.output_dir / "strategy_experiment"
        experiment_dir.mkdir(parents=True, exist_ok=True)

        experiment_start = time.time()

        for action in actions:
            action_name = action.class_name()
            print(f"\n--- Testing: {action_name} ---")

            action_start = time.time()

            # Create per-ActionDesignator folder
            action_dir = experiment_dir / action_name
            action_dir.mkdir(parents=True, exist_ok=True)

            # Save ground truth
            ground_truth = self._load_ground_truth(action)
            if ground_truth:
                ground_truth_file = action_dir / "ground_truth.py"
                self._save_python_file(
                    filepath=ground_truth_file,
                    code=ground_truth,
                    header=f"# Ground Truth: {action_name}\n# Source: {self.input_dir}\n",
                )

            # Results for this action only
            action_results: Dict[str, Any] = {
                "action_name": action_name,
                "ground_truth_available": ground_truth is not None,
                "strategies": {},
            }

            for strategy in strategies:
                blueprint = self.retriever.retrieve_with_strategy(
                    target_action=action,
                    strategy=strategy,
                )

                # Extract retrieved code
                retrieved_code = ""
                if blueprint.root_class and blueprint.root_class.content:
                    retrieved_code = blueprint.get_expanded_code()

                # Capture structural features
                structural_features = {}
                if blueprint.root_class:
                    structural_features = {
                        "has_module_defines": blueprint.root_class.has_module_defines,
                        "has_valid_inheritance": blueprint.root_class.has_valid_inheritance,
                        "is_inner_class": blueprint.root_class.is_inner_class,
                        "is_orm_class": blueprint.root_class.is_orm_class,
                    }
                else:
                    # Failed retrieval - populate diagnostic info
                    structural_features = {
                        "retrieval_failed": True,
                        "candidate_found": blueprint.candidate_found,
                        "total_candidates_evaluated": len(
                            blueprint.candidates_evaluated
                        ),
                        "phases_executed": len(blueprint.phases_executed),
                        "exclusions_count": len(blueprint.exclusions_applied),
                    }

                strategy_result = StrategyResult(
                    action_name=action_name,
                    strategy=strategy,
                    success=blueprint.candidate_found,
                    correct=blueprint.candidate_correct,
                    candidate_name=(
                        blueprint.root_class.name if blueprint.root_class else None
                    ),
                    candidate_score=blueprint.candidate_score,
                    execution_time_ms=blueprint.execution_time_ms,
                    structural_features=structural_features,
                    correctness_reason=blueprint.correctness_reason,
                    name_matches=blueprint.name_matches,
                    is_valid_structure=blueprint.is_valid_structure,
                    retrieved_code=retrieved_code,
                    # Configuration metadata
                    config=blueprint.strategy_config,
                    user_query=blueprint.user_query,
                    system_query=blueprint.system_query,
                    exclusions_applied=blueprint.exclusions_applied,
                    # Retrieval metadata
                    retrieval_phase=(
                        blueprint.phases_executed[-1]
                        if blueprint.phases_executed
                        else ""
                    ),
                    candidates_evaluated_count=len(blueprint.candidates_evaluated),
                    path_k=(
                        blueprint.shortest_path_k
                        if blueprint.shortest_path_k > 1
                        else None
                    ),
                    # detailed candidate/concept info
                    candidates_evaluated=blueprint.candidates_evaluated,
                    system_concept=(
                        blueprint.system_concept.to_dict()
                        if blueprint.system_concept
                        else create_implicit_concept(
                            "system", strategy, blueprint.user_query, action.value
                        )
                    ),
                    user_concept=(
                        blueprint.user_concept.to_dict()
                        if blueprint.user_concept
                        else create_implicit_concept(
                            "user", strategy, blueprint.user_query, action.value
                        )
                    ),
                )

                # Compute code similarity metrics (thesis-critical: AST, line, CodeBERT)
                if ground_truth and retrieved_code:
                    similarity_metrics = compute_code_similarity(
                        original=ground_truth,
                        reconstructed=retrieved_code,
                        compute_embedding=True,
                        embedding_fn=self.get_code_embedding_fn(),
                        compute_codebert=False,  # Disable redundant CodeBERT (we use embedding_fn instead)
                    )
                    strategy_result.similarity_metrics = similarity_metrics
                    # Also store in blueprint for consistency
                    blueprint.similarity_metrics = similarity_metrics
                    blueprint.ground_truth_code = ground_truth

                result.strategy_results[strategy].append(strategy_result)

                # Save strategy result as Python file
                strategy_file = action_dir / f"{strategy.value}.py"
                self._save_strategy_python_file(
                    filepath=strategy_file,
                    strategy_result=strategy_result,
                    blueprint=blueprint,
                )

                # Save full blueprint as JSON for detailed analysis
                blueprint_file = action_dir / f"{strategy.value}_blueprint.json"
                self._save_blueprint_json(
                    filepath=blueprint_file,
                    blueprint=blueprint,
                )

                # Add to action-level JSON with full configuration metadata
                action_results["strategies"][strategy.value] = {
                    "success": strategy_result.success,
                    "correct": strategy_result.correct,
                    "candidate_name": strategy_result.candidate_name,
                    "candidate_score": strategy_result.candidate_score,
                    "execution_time_ms": strategy_result.execution_time_ms,
                    "correctness_reason": strategy_result.correctness_reason,
                    "structural_features": structural_features,
                    # Code similarity metrics (thesis-critical)
                    "similarity_metrics": (
                        strategy_result.similarity_metrics.to_dict()
                        if strategy_result.similarity_metrics
                        else None
                    ),
                    # Configuration metadata
                    "config": (
                        blueprint.strategy_config.to_dict()
                        if blueprint.strategy_config
                        else None
                    ),
                    "input": {
                        "user_query": blueprint.user_query,
                        "system_query": blueprint.system_query,
                        "exclusions_applied": blueprint.exclusions_applied,
                    },
                    "retrieval_metadata": {
                        "phases_executed": blueprint.phases_executed,
                        "candidates_evaluated_count": len(
                            blueprint.candidates_evaluated
                        ),
                        "shortest_path_k": (
                            blueprint.shortest_path_k
                            if blueprint.shortest_path_k > 1
                            else None
                        ),
                    },
                    # detailed candidate/concept info
                    "candidates_evaluated": [
                        c.to_dict() for c in blueprint.candidates_evaluated
                    ],
                    "anchor_concepts": {
                        "system_concept": (
                            blueprint.system_concept.to_dict()
                            if blueprint.system_concept
                            else create_implicit_concept(
                                "system", strategy, blueprint.user_query, action.value
                            )
                        ),
                        "user_concept": (
                            blueprint.user_concept.to_dict()
                            if blueprint.user_concept
                            else create_implicit_concept(
                                "user", strategy, blueprint.user_query, action.value
                            )
                        ),
                    },
                }

                # Print result
                status = (
                    ""
                    if blueprint.candidate_correct
                    else ("~" if blueprint.candidate_found else "✗")
                )
                candidate_info = strategy_result.candidate_name or "None"
                reason = ""
                if not blueprint.candidate_correct and blueprint.correctness_reason:
                    reason = f" ({blueprint.correctness_reason})"
                # Include similarity metrics in output if available
                sim_info = ""
                if strategy_result.similarity_metrics:
                    sim = strategy_result.similarity_metrics
                    sim_parts = [f"AST:{sim.ast_similarity:.0%}"]
                    if sim.embedding_similarity is not None:
                        sim_parts.append(f"CodeBERT:{sim.embedding_similarity:.0%}")
                    sim_info = f" [{', '.join(sim_parts)}]"
                print(
                    f"  {status} {strategy.value:<25} -> {candidate_info}{reason}{sim_info}"
                )

            # Save action-level JSON
            action_json = action_dir / "results.json"
            with open(action_json, "w", encoding="utf-8") as f:
                json.dump(action_results, f, indent=2)

            action_elapsed = time.time() - action_start
            print(
                f"  Action completed in {action_elapsed:.1f}s ({len(strategies)} strategies)"
            )

        # Compute and save overall metrics
        result.compute_metrics()
        result_file = experiment_dir / "strategy_comparison.json"
        result.save(result_file)

        experiment_elapsed = time.time() - experiment_start
        avg_per_combination = experiment_elapsed / (len(actions) * len(strategies))

        print(f"\n{result.summary()}")
        print(f"\n{'='*80}")
        print(f"PERFORMANCE SUMMARY")
        print(f"{'='*80}")
        print(f"Total time:        {experiment_elapsed:.1f}s")
        print(f"Avg per action:    {experiment_elapsed/len(actions):.1f}s")
        print(f"Avg per combo:     {avg_per_combination:.2f}s")
        print(f"\nResults saved to: {experiment_dir}")

        return result

    def _save_python_file(
        self,
        filepath: Path,
        code: str,
        header: str = "",
    ) -> None:
        """Save code to a Python file with optional header."""
        with open(filepath, "w", encoding="utf-8") as f:
            if header:
                f.write(header)
                f.write("\n")
            f.write(code)

    def _save_strategy_python_file(
        self,
        filepath: Path,
        strategy_result: StrategyResult,
        blueprint,  # ActionDesignatorBlueprint
    ) -> None:
        """
        Save strategy result as human-readable Python file.

        Format:
        ```python
        # Strategy: {strategy_name}
        # Target: {action_name}
        # Result: {CORRECT/WRONG/NOT_FOUND}
        # Candidate: {candidate_name} (score: {score})
        # Reason: {correctness_reason}
        # Time: {execution_time_ms}ms
        #
        # Structural Features:
        #   - has_module_defines: {True/False}
        #   - has_valid_inheritance: {True/False}
        #   - is_inner_class: {True/False}
        #   - is_orm_class: {True/False}

        {retrieved_code}
        ```
        """
        lines = [
            f"# Strategy: {strategy_result.strategy.value}",
            f"# Target: {strategy_result.action_name}",
        ]

        # Result status
        if strategy_result.correct:
            lines.append("# Result: CORRECT")
        elif strategy_result.success:
            lines.append("# Result: WRONG (found candidate, but incorrect)")
        else:
            lines.append("# Result: NOT_FOUND")

        # Candidate info
        if strategy_result.candidate_name:
            lines.append(
                f"# Candidate: {strategy_result.candidate_name} "
                f"(score: {strategy_result.candidate_score:.3f})"
            )
        else:
            lines.append("# Candidate: None")

        # Reason
        if strategy_result.correctness_reason:
            lines.append(f"# Reason: {strategy_result.correctness_reason}")

        # Timing
        lines.append(f"# Time: {strategy_result.execution_time_ms:.1f}ms")

        # Structural features
        if strategy_result.structural_features:
            lines.append("#")
            lines.append("# Structural Features:")
            for key, value in strategy_result.structural_features.items():
                lines.append(f"#   - {key}: {value}")

        lines.append("")
        lines.append("")

        # Add the retrieved code
        if strategy_result.retrieved_code:
            lines.append(strategy_result.retrieved_code)
        else:
            lines.append("# No code retrieved")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def _save_blueprint_json(
        self,
        filepath: Path,
        blueprint,  # ActionDesignatorBlueprint
    ) -> None:
        """
        Save the full blueprint as JSON for detailed analysis.
        """
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(blueprint.to_dict(), f, indent=2)
