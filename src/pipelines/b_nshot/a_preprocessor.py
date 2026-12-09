"""
Preprocessor for Long Context Pipeline

Loads all ActionDesignators and creates leave-one-out sets for generation.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional
import random

from src._global.base_classes.preprocessor import Preprocessor
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.base_classes.metadata import ComponentMetadata


@dataclass
class NShotTask:
    """Represents a generation task with all other ADs as context."""

    target_name: str
    target_code: str  # Ground truth
    context_examples: Dict[str, str]  # name -> code for all other ADs


@dataclass
class NShotPreprocessResult(PipelineResult):
    """Result of preprocessing action designators for long context generation."""

    tasks: List[NShotTask] = field(default_factory=list)
    total_tasks: int = 0
    action_designator_names: List[str] = field(default_factory=list)

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_tasks": self.total_tasks,
            "action_designators": self.action_designator_names,
            "context_size_per_task": (
                len(self.tasks[0].context_examples) if self.tasks else 0
            ),
        }


class NShotPreprocessor(Preprocessor):
    """
    Preprocessor for long context generation.

    For each action designator, creates a task with all OTHER ADs as context.
    This is essentially leave-one-out: for target AD, provide all n-1 others.

    With take_k parameter, can create subset of siblings for ablation studies.
    """

    def __init__(
        self,
        ad_dir: str = "inputs/action_designators",
        take_k: Optional[int] = None,
        random_seed: int = 42,
    ):
        """
        Initialize preprocessor.

        Args:
            ad_dir: Directory containing action designators
            take_k: Take only k siblings (subset selection for ablation)
            random_seed: Seed for reproducible random selection
        """
        self.ad_dir = Path(ad_dir)
        self.take_k = take_k
        self.random_seed = random_seed
        self.config = {
            "ad_directory": str(ad_dir),
            "take_k": take_k,
            "random_seed": random_seed,
        }

    def run(self, data: Any = None) -> NShotPreprocessResult:
        """
        Load all action designators and create long context tasks.

        Returns:
            NShotPreprocessResult with tasks ready for generation.
        """
        # Load all action designators
        ad_files = self._get_ad_files()
        ad_codes = self._load_ad_codes(ad_files)

        # Apply take_k if specified
        if self.take_k and self.take_k < len(ad_codes):
            ad_codes = self._take_subset(ad_codes, self.take_k)
            print(f"Applied take_k={self.take_k}: Using {len(ad_codes)} siblings")

        # Create tasks: for each AD, use all others as context
        tasks = []
        for target_name, target_code in ad_codes.items():
            context = {
                name: code for name, code in ad_codes.items() if name != target_name
            }

            tasks.append(
                NShotTask(
                    target_name=target_name,
                    target_code=target_code,
                    context_examples=context,
                )
            )

        result = NShotPreprocessResult(
            tasks=tasks,
            total_tasks=len(tasks),
            action_designator_names=list(ad_codes.keys()),
        )

        print(f"Loaded {len(ad_codes)} action designators")
        print(f"Created {len(tasks)} long context tasks")
        print(
            f"Context size per task: {len(tasks[0].context_examples) if tasks else 0} examples"
        )

        return result

    def _take_subset(self, ad_codes: Dict[str, str], k: int) -> Dict[str, str]:
        """
        Take random subset of k action designators.

        Args:
            ad_codes: Dictionary of all AD codes
            k: Number to select

        Returns:
            Subset dictionary with k entries
        """
        random.seed(self.random_seed)
        selected_names = random.sample(list(ad_codes.keys()), k)
        return {name: ad_codes[name] for name in selected_names}

        return result

    def _get_ad_files(self) -> List[str]:
        """Get all Python files in the action designator directory."""
        if not self.ad_dir.exists():
            raise FileNotFoundError(
                f"Action designator directory not found: {self.ad_dir}"
            )

        ad_files = [
            f.stem
            for f in self.ad_dir.iterdir()
            if f.suffix == ".py" and not f.name.startswith("_")
        ]

        if not ad_files:
            raise ValueError(f"No action designators found in {self.ad_dir}")

        return sorted(ad_files)

    def _load_ad_codes(self, ad_names: List[str]) -> Dict[str, str]:
        """Load the code for each action designator."""
        ad_codes = {}

        for ad_name in ad_names:
            ad_path = self.ad_dir / f"{ad_name}.py"
            with open(ad_path, "r", encoding="utf-8") as f:
                ad_codes[ad_name] = f.read()

        return ad_codes

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about preprocessing."""
        metadata = ComponentMetadata(
            component_name="NShotPreprocessor",
            component_type="preprocessor",
            config=self.config,
        )
        return metadata
