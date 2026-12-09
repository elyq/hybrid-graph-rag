"""
Querier for Long Context Pipeline

Uses LLM with all other ActionDesignators as context to generate target.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
import time
from pathlib import Path


from src._global.llm.service import LLMService
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.constants.prompt_templates import BASELINE_LONGCONTEXT_PROMPT
from src._global.base_classes.query import Query
from src._global.base_classes.metadata import ComponentMetadata
from src.pipelines.b_nshot.a_preprocessor import (
    NShotPreprocessResult,
    NShotTask,
)
from src._global.constants.models import ADGenerationModel


@dataclass
class NShotGenerationResult:
    """Result of a single long context generation task."""

    target_name: str
    generated_code: str
    ground_truth_code: str
    prompt: str
    generation_time_ms: float
    model_used: str
    context_size: int  # Number of examples provided
    num_examples: int  # Alias for context_size for compatibility
    context_example_names: List[str] = field(default_factory=list)

    def __post_init__(self):
        # Ensure num_examples matches context_size
        if not hasattr(self, "num_examples") or self.num_examples == 0:
            self.num_examples = self.context_size


@dataclass
class NShotQueryResult(PipelineResult):
    """Result of querying LLM with long context for all targets."""

    generation_results: List[NShotGenerationResult] = field(default_factory=list)
    total_generations: int = 0
    total_time_seconds: float = 0.0
    model_used: str = ""
    avg_context_size: float = 0.0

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
            "avg_context_size": round(self.avg_context_size, 1),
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
            gen_file = generations_dir / f"{result.target_name}.json"
            with open(gen_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "target_name": result.target_name,
                        "generated_code": result.generated_code,
                        "ground_truth_code": result.ground_truth_code,
                        "generation_time_ms": result.generation_time_ms,
                        "model_used": result.model_used,
                        "context_size": result.context_size,
                        "num_examples": result.num_examples,
                        "context_example_names": result.context_example_names,
                    },
                    f,
                    indent=2,
                )

        # Save prompts separately
        prompts_dir = results_dir / "prompts"
        prompts_dir.mkdir(exist_ok=True)

        for result in self.generation_results:
            prompt_file = prompts_dir / f"{result.target_name}.txt"
            with open(prompt_file, "w", encoding="utf-8") as f:
                f.write(result.prompt)

        # Save context mapping (which examples were used for each target)
        context_mapping_path = results_dir / "context_mapping.json"
        context_mapping = {
            result.target_name: {
                "context_examples": result.context_example_names,
                "num_examples": result.num_examples,
            }
            for result in self.generation_results
        }
        with open(context_mapping_path, "w", encoding="utf-8") as f:
            json.dump(context_mapping, f, indent=2)

        print(f"Saved {self.total_generations} generation results to {results_dir}")


class NShotQuerier(Query):
    """
    Querier that generates ActionDesignators using long context.

    For each target, provides all other ADs as context in a single prompt.
    """

    def __init__(
        self,
        model: ADGenerationModel = ADGenerationModel.LLAMA_3,
        limit_tasks: int = None,
        top_k_siblings: int = None,
    ):
        self.model = model
        self.limit_tasks = limit_tasks
        self.top_k_siblings = top_k_siblings
        self.llm = LLMService.from_model(model)
        self.config = {
            "model": model.value,
            "limit_tasks": limit_tasks,
            "top_k_siblings": top_k_siblings,
        }

    def run(self, input: NShotPreprocessResult) -> NShotQueryResult:
        """
        Generate ActionDesignators using long context.

        Args:
            input: Preprocessed long context tasks

        Returns:
            NShotQueryResult with all generation results
        """
        tasks = input.tasks
        if self.limit_tasks:
            tasks = tasks[: self.limit_tasks]
            print(f"Limited to first {self.limit_tasks} tasks for testing")

        generation_results = []
        total_start = time.time()

        print(f"Generating {len(tasks)} ActionDesignators using {self.model.value}")
        if self.top_k_siblings:
            print(f"Using top-{self.top_k_siblings} siblings as context")
        else:
            print(
                f"Context size: {len(tasks[0].context_examples) if tasks else 0} examples per task"
            )

        for i, task in enumerate(tasks, 1):
            print(f"  [{i}/{len(tasks)}] Generating {task.target_name}...")

            # Determine actual context size (may be limited by top_k_siblings)
            actual_context_size = len(task.context_examples)
            if self.top_k_siblings and actual_context_size > self.top_k_siblings:
                actual_context_size = self.top_k_siblings

            # Get context example names (limited if needed)
            context_example_names = list(task.context_examples.keys())
            if self.top_k_siblings and len(context_example_names) > self.top_k_siblings:
                context_example_names = context_example_names[: self.top_k_siblings]

            # Create prompt
            prompt = self._create_prompt(task)

            # Generate code
            try:
                response, gen_time = self.llm.generate(prompt)
                generated_code = self.llm.extract_code(response)

                generation_results.append(
                    NShotGenerationResult(
                        target_name=task.target_name,
                        generated_code=generated_code,
                        ground_truth_code=task.target_code,
                        prompt=prompt,
                        generation_time_ms=gen_time,
                        model_used=self.model.value,
                        context_size=actual_context_size,
                        num_examples=actual_context_size,
                        context_example_names=context_example_names,
                    )
                )

            except Exception as e:
                print(f"    ERROR: {e}")
                generation_results.append(
                    NShotGenerationResult(
                        target_name=task.target_name,
                        generated_code=f"# GENERATION FAILED: {str(e)}",
                        ground_truth_code=task.target_code,
                        prompt=prompt,
                        generation_time_ms=0.0,
                        model_used=self.model.value,
                        context_size=actual_context_size,
                        num_examples=actual_context_size,
                        context_example_names=context_example_names,
                    )
                )

        total_time = time.time() - total_start
        avg_context = (
            sum(r.context_size for r in generation_results) / len(generation_results)
            if generation_results
            else 0
        )

        result = NShotQueryResult(
            generation_results=generation_results,
            total_generations=len(generation_results),
            total_time_seconds=total_time,
            model_used=self.model.value,
            avg_context_size=avg_context,
        )

        print(f"Completed {result.total_generations} generations in {total_time:.2f}s")
        return result

    def _create_prompt(self, task: NShotTask) -> str:
        """Create long context prompt with all examples."""
        target_action = self._extract_action_name(task.target_name)

        # Limit context examples if top_k_siblings is set
        context_examples = task.context_examples
        if self.top_k_siblings and len(context_examples) > self.top_k_siblings:
            # Take first k siblings (deterministic selection)
            context_examples = dict(
                list(context_examples.items())[: self.top_k_siblings]
            )

        # Format all context examples
        formatted_examples = []
        for name, code in context_examples.items():
            action_name = self._extract_action_name(name)
            formatted_examples.append(
                f"### {action_name}Action\n```python\n{code}\n```\n"
            )

        all_examples_text = "\n".join(formatted_examples)

        prompt = BASELINE_LONGCONTEXT_PROMPT.format(
            ALL_EXAMPLES=all_examples_text,
            TARGET_ACTION=target_action,
        )

        return prompt

    @staticmethod
    def _extract_action_name(filename: str) -> str:
        """Extract action name from filename."""
        name = filename.replace("_", " ").title().replace(" ", "")
        if name.endswith("Action"):
            name = name[:-6]
        return name

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about querying."""
        metadata = ComponentMetadata(
            component_name="NShotQuerier",
            component_type="querier",
            config=self.config,
        )
        return metadata
