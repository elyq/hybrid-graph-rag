"""
Global Runner class for any pipeline experiments.
Handles tracking of runs, output directories, and metadata.
"""

from datetime import datetime
from pathlib import Path
from typing import Optional
import shutil

from src._global.mixins.pathing import WithPath
from src._global.constants.paths import Paths
from src._global.base_classes.metadata import (
    RunMetadata,
    ComponentMetadata,
    GraphStatistics,
    ActionDesignatorResult,
)

# ==============================================================================


class PipelineRunManager(WithPath):
    """Manages output directory structure and metadata for a pipeline run."""

    def __init__(
        self,
        pipeline_name: str,  # should be be provided using 'PipelineType' enum values
        run_name: Optional[str] = None,
        base_output_dir: Optional[Path] = Paths.OUTPUT.into(),
    ):
        """
        Initialize a new pipeline run manager.

        Args:
            pipeline_name: Name of the pipeline (e.g., 'hybrid_rag' | use 'PipelineType' enum values)
            run_name: Optional custom name for this run
            base_output_dir: Base directory for outputs (defaults to Paths.OUTPUT)
        """

        self.pipeline_name = pipeline_name
        self.run_name = run_name

        self.pipeline_dir = base_output_dir / pipeline_name

        # Initialize nth run counter
        nth = 0
        if self.pipeline_dir.exists() and self.pipeline_dir.is_dir():
            nth = len(
                [entry for entry in self.pipeline_dir.iterdir() if entry.is_dir()]
            )

        # Generate run ID with timestamp
        if run_name:
            short_time = datetime.now().strftime("%H%M%S")
            self.run_id = f"run_{nth}_{run_name}_{short_time}"
        else:
            long_time = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.run_id = f"run_{nth}_{long_time}"

        self.run_dir = self.pipeline_dir / self.run_id

        # Create subdirectories
        self.metadata_dir = self.run_dir / "metadata"
        self.components_dir = self.metadata_dir / "components"
        self.results_dir = self.run_dir / "results"

        # Initialize run metadata
        self.run_metadata = RunMetadata(
            run_id=self.run_id,
            run_name=run_name,
            pipeline_name=pipeline_name,
        )

    def init_run_dir(self) -> None:
        """Lay out the directory structure for the run."""

        dirs_to_create = [
            self.run_dir,
            self.metadata_dir,
        ]

        for dir_path in dirs_to_create:
            dir_path.mkdir(parents=True, exist_ok=True)

        print(f"Initialized run directory: {self.run_dir}")

        self.save_run_metadata()

    def save_run_metadata(self) -> None:
        """Save the current run metadata."""
        self.run_metadata.save(self.metadata_dir / "run_info.json")

    def save_pipeline_config(self, config: dict) -> None:
        """Save the pipeline configuration."""
        import json

        # Handle config objects with to_dict() method
        if hasattr(config, "to_dict"):
            config = config.to_dict()

        path = self.metadata_dir / "pipeline_config.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

    def save_component_metadata(self, metadata: ComponentMetadata) -> None:
        """Save metadata for a specific pipeline component."""
        filename = f"{metadata.component_type.lower()}.json"
        metadata.save(self.components_dir / filename)

    def save_graph_statistics(self, stats: GraphStatistics) -> None:
        """Save graph structure statistics."""
        stats.save(self.metadata_dir / "graph_stats.json")

    def save_action_designator_result(self, result: ActionDesignatorResult) -> None:
        """Save results for a single action designator."""
        result.save(self.results_dir)

    def add_cli_arguments(self, args: dict) -> None:
        """Record CLI arguments used for this run."""
        self.run_metadata.cli_arguments = args
        self.save_run_metadata()

    def add_action_designators(self, action_designators: list[str]) -> None:
        """Record which action designators are being processed."""
        self.run_metadata.action_designators = action_designators
        self.save_run_metadata()

    def mark_completed(self) -> None:
        """Mark the run as completed successfully."""
        self.run_metadata.mark_completed()
        self.save_run_metadata()
        print(f" Run completed: {self.run_id}")

    def mark_failed(self, error: str) -> None:
        """Mark the run as failed with an error message."""
        self.run_metadata.mark_failed(error)
        self.save_run_metadata()
        print(f"(!) Run failed: {self.run_id}")
        print(f"   Error: {error}")

    def get_run_summary(self) -> dict:
        """Get a summary of the current run."""
        return {
            "run_id": self.run_id,
            "run_name": self.run_name,
            "pipeline_name": self.pipeline_name,
            "run_directory": str(self.run_dir),
            "status": self.run_metadata.status,
            "start_time": self.run_metadata.start_time,
            "action_designators": self.run_metadata.action_designators,
        }

    def copy_artifact(self, source: Path, dest_name: Optional[str] = None) -> None:
        """Copy an artifact file to the artifacts directory."""
        if dest_name is None:
            dest_name = source.name
        artifacts_dir = self.run_dir / "artifacts"
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        dest = artifacts_dir / dest_name
        shutil.copy2(source, dest)

    def create_child(self, subfolder_name: str) -> "PipelineRunManager":
        """Create a child run manager rooted under this run's directory.

        Eliminates the need to manually override 7 directory attributes
        and mkdir each one — previously copy-pasted across all pipelines.

        Args:
            subfolder_name: Name of the subfolder (e.g., model slug or config label).

        Returns:
            A new PipelineRunManager with directories under self.run_dir / subfolder_name.
        """
        child = PipelineRunManager.__new__(PipelineRunManager)

        child.pipeline_name = self.pipeline_name
        child.run_name = subfolder_name
        child.pipeline_dir = self.pipeline_dir
        child.run_id = self.run_id

        child_root = self.run_dir / subfolder_name
        child.run_dir = child_root
        child.metadata_dir = child_root / "metadata"
        child.components_dir = child.metadata_dir / "components"
        child.results_dir = child_root / "results"

        child.run_metadata = RunMetadata(
            run_id=self.run_id,
            run_name=subfolder_name,
            pipeline_name=self.pipeline_name,
        )

        # Create only directories that are always needed
        for d in [
            child.run_dir,
            child.metadata_dir,
        ]:
            d.mkdir(parents=True, exist_ok=True)

        return child

    def path() -> str:
        """Returns the base output path for all pipeline runs."""
        return str(Paths.OUTPUT.into())

    def __str__(self) -> str:
        """String representation of the run manager."""
        return f"RunManager(pipeline={self.pipeline_name}, run_id={self.run_id})"

    def __repr__(self) -> str:
        """Detailed representation."""
        return (
            f"RunManager(pipeline={self.pipeline_name}, "
            f"run_id={self.run_id}, "
            f"run_dir={self.run_dir})"
        )
