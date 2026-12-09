"""
Preprocessor for One-Shot Pipeline

Loads all ActionDesignators and creates pairwise combinations for generation tasks.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any
from src._global.base_classes.preprocessor import Preprocessor
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.base_classes.metadata import ComponentMetadata


@dataclass
class ActionDesignatorPair:
    """Represents a source-target pair for one-shot generation."""

    source_name: str
    target_name: str
    source_code: str
    target_code: str


@dataclass
class OneShotPreprocessResult(PipelineResult):
    """Result of preprocessing action designators into pairwise combinations."""

    pairs: List[ActionDesignatorPair] = field(default_factory=list)
    total_pairs: int = 0
    action_designator_names: List[str] = field(default_factory=list)

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_pairs": self.total_pairs,
            "action_designators": self.action_designator_names,
            "sample_pairs": [
                f"{p.source_name} -> {p.target_name}" for p in self.pairs[:5]
            ],
        }


class OneShotPreprocessor(Preprocessor):
    """
    Preprocessor that loads all action designators and creates pairwise combinations.

    For n action designators, creates n * (n-1) pairs where each AD is used as a source
    to generate all other ADs.
    """

    def __init__(self, ad_dir: str = "inputs/action_designators"):
        self.ad_dir = Path(ad_dir)
        self.config = {"ad_directory": str(ad_dir)}

    def run(self, data: Any = None) -> OneShotPreprocessResult:
        """
        Load all action designators and create pairwise combinations.

        Returns:
            OneShotPreprocessResult with all pairs ready for generation.
        """
        # Load all action designators
        ad_files = self._get_ad_files()
        ad_codes = self._load_ad_codes(ad_files)

        # Create all pairs (source -> target where source != target)
        pairs = []
        for source_name, source_code in ad_codes.items():
            for target_name, target_code in ad_codes.items():
                if source_name != target_name:
                    pairs.append(
                        ActionDesignatorPair(
                            source_name=source_name,
                            target_name=target_name,
                            source_code=source_code,
                            target_code=target_code,
                        )
                    )

        result = OneShotPreprocessResult(
            pairs=pairs,
            total_pairs=len(pairs),
            action_designator_names=list(ad_codes.keys()),
        )

        print(f"Loaded {len(ad_codes)} action designators")
        print(f"Created {len(pairs)} pairwise combinations")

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
            component_name="OneShotPreprocessor",
            component_type="preprocessor",
            config=self.config,
        )
        return metadata
