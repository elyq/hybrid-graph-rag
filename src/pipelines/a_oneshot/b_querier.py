"""
Querier for One-Shot Pipeline

Uses LLM to generate ActionDesignators from pairwise examples.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
import time
import random
from pathlib import Path


from src._global.llm.service import LLMService
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.constants.prompt_templates import BASELINE_ONESHOT_PROMPT
from src._global.base_classes.query import Query
from src._global.base_classes.metadata import ComponentMetadata
from src.pipelines.a_oneshot.a_preprocessor import (
    OneShotPreprocessResult,
    ActionDesignatorPair,
)
from src.pipelines.a_oneshot._config import OneShotConfig


@dataclass
class GenerationResult:
    """Result of a single generation task."""

    source_name: str
    target_name: str
    generated_code: str
    ground_truth_code: str
    prompt: str
    generation_time_ms: float
    model_used: str


@dataclass
class OneShotQueryResult(PipelineResult):
    """Result of querying LLM for all one-shot generations."""

    generation_results: List[GenerationResult] = field(default_factory=list)
    total_generations: int = 0
    total_time_seconds: float = 0.0
    model_used: str = ""

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_generations": self.total_generations,
            "total_time_seconds": round(self.total_time_seconds, 2),
            "average_time_per_generation_ms": (
                round(self.total_time_seconds * 1000 / self.total_generations, 2)
                if self.total_generations > 0
                else 0
            ),
            "model_used": self.model_used,
        }

    def save(self, path: str) -> None:
        """Save generation results to files in the results/ subdirectory."""
        import json

        path_obj = Path(path)
        # Save everything in results/ subdirectory
        results_dir = path_obj.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Save summary
        summary_path = results_dir / "generation_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(self.body, f, indent=2)

        # Save individual generations
        generations_dir = results_dir / "generations"
        generations_dir.mkdir(exist_ok=True)

        for result in self.generation_results:
            gen_file = (
                generations_dir / f"{result.source_name}_to_{result.target_name}.json"
            )
            with open(gen_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "source_name": result.source_name,
                        "target_name": result.target_name,
                        "generated_code": result.generated_code,
                        "ground_truth_code": result.ground_truth_code,
                        "generation_time_ms": result.generation_time_ms,
                        "model_used": result.model_used,
                    },
                    f,
                    indent=2,
                )

        # Save prompts separately for inspection
        prompts_dir = results_dir / "prompts"
        prompts_dir.mkdir(exist_ok=True)

        for result in self.generation_results:
            prompt_file = (
                prompts_dir / f"{result.source_name}_to_{result.target_name}.txt"
            )
            with open(prompt_file, "w", encoding="utf-8") as f:
                f.write(result.prompt)

        print(f"Saved {self.total_generations} generation results to {results_dir}")


class OneShotQuerier(Query):
    """
    Querier that generates ActionDesignators using one-shot learning.

    For each pair (source, target), creates a prompt with the source as example
    and asks the LLM to generate the target.
    """

    def __init__(
        self,
        config: OneShotConfig,
    ):
        self.config = config
        self.model = config.model
        self.limit_pairs = config.limit_pairs
        self.llm = LLMService.from_model(
            model=config.model, temperature=config.temperature
        )

    def run(self, input: OneShotPreprocessResult) -> OneShotQueryResult:
        """
        Generate ActionDesignators for all pairs using one-shot learning.

        Args:
            input: Preprocessed pairs of action designators

        Returns:
            OneShotQueryResult with all generation results
        """
        pairs = input.pairs

        # Randomly sample pairs if limit is specified
        if self.limit_pairs and self.limit_pairs < len(pairs):
            random.seed(self.config.random_seed)  # For reproducibility
            pairs = random.sample(pairs, self.limit_pairs)
            print(
                f"Randomly sampled {self.limit_pairs} pairs from {len(input.pairs)} total pairs"
            )

        generation_results = []
        total_start = time.time()

        print(f"Generating {len(pairs)} ActionDesignators using {self.model.value}")

        for i, pair in enumerate(pairs, 1):
            print(
                f"  [{i}/{len(pairs)}] Generating {pair.target_name} from {pair.source_name}..."
            )

            # Create prompt
            prompt = self._create_prompt(pair)

            # Generate code
            try:
                response, gen_time = self.llm.generate_simple(prompt)
                generated_code = LLMService.extract_code(response)

                generation_results.append(
                    GenerationResult(
                        source_name=pair.source_name,
                        target_name=pair.target_name,
                        generated_code=generated_code,
                        ground_truth_code=pair.target_code,
                        prompt=prompt,
                        generation_time_ms=gen_time,
                        model_used=self.model.value,
                    )
                )

            except Exception as e:
                print(f"    ERROR: {e}")
                # Store failed generation
                generation_results.append(
                    GenerationResult(
                        source_name=pair.source_name,
                        target_name=pair.target_name,
                        generated_code=f"# GENERATION FAILED: {str(e)}",
                        ground_truth_code=pair.target_code,
                        prompt=prompt,
                        generation_time_ms=0.0,
                        model_used=self.model.value,
                    )
                )

        total_time = time.time() - total_start

        result = OneShotQueryResult(
            generation_results=generation_results,
            total_generations=len(generation_results),
            total_time_seconds=total_time,
            model_used=self.model.value,
        )

        print(f"Completed {result.total_generations} generations in {total_time:.2f}s")
        return result

    def _create_prompt(self, pair: ActionDesignatorPair) -> str:
        """Create one-shot prompt for generating target from source."""
        # Extract action names (remove common suffixes if present)
        source_action = self._extract_action_name(pair.source_name)
        target_action = self._extract_action_name(pair.target_name)

        prompt = BASELINE_ONESHOT_PROMPT.format(
            SOURCE_ACTION=source_action,
            SOURCE_CODE=pair.source_code,
            TARGET_ACTION=target_action,
        )

        return prompt

    @staticmethod
    def _extract_action_name(filename: str) -> str:
        """Extract action name from filename (e.g., 'movetorso' -> 'MoveTorso')."""
        # Convert to title case and remove common suffixes
        name = filename.replace("_", " ").title().replace(" ", "")
        # Remove 'Action' suffix if present
        if name.endswith("Action"):
            name = name[:-6]
        return name

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about querying."""
        metadata = ComponentMetadata(
            component_name="OneShotQuerier",
            component_type="querier",
            config=self.config.to_dict(),
        )
        return metadata
