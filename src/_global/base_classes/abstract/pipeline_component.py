from abc import ABC
from typing import Any
import json
from pathlib import Path


class PipelineResult(ABC):
    """
    Abstract base class for pipeline results.

    To be inherited by specific result types across all pipelines and all pipeline components.
    """

    body: dict[str, Any]

    def show(self):
        """Display the result body."""
        for key, value in getattr(self, "body", {}).items():
            print(f"{key}: {value}")

    def save(self, path: str) -> None:
        """Save the result body to a file.

        Default implementation writes the `body` dict to JSON. Subclasses
        overriding this may persist multiple artifacts and should ensure
        existing files are removed or overwritten to avoid duplication.
        """

        path_obj = Path(path)
        path_obj.parent.mkdir(parents=True, exist_ok=True)
        with open(path_obj, "w", encoding="utf-8") as f:
            json.dump(getattr(self, "body", {}), f, indent=4)
        print(f"Results saved to {path}")

    @classmethod
    def load(cls, path: str) -> "PipelineResult":
        """Load the result body from a file.

        This base method is not generic enough for all result types.
        Subclasses should implement a custom `load` that reconstructs
        their own dataclass instances.
        """
        raise NotImplementedError("Subclasses must implement load()")


class PipelineComponent(ABC):
    """
    Abstract base class for pipeline components.

    To be inherited by specific components across all pipelines.
    """

    config: dict

    # pylint: disable=signature-differs, redefined-builtin
    def run(self, input: PipelineResult) -> PipelineResult:
        """Run the component with the given data."""
        raise NotImplementedError("Subclasses must implement this method.")

    def get_metadata(self):
        """
        Return metadata about this component's execution.

        Subclasses should override this to provide specific metrics.
        Returns a ComponentMetadata subclass instance.
        """
        # Import here to avoid circular imports
        from src._global.base_classes.metadata import ComponentMetadata

        return ComponentMetadata(
            component_name=self.__class__.__name__,
            component_type=self.__class__.__name__.lower(),
            config=getattr(self, "config", {}),
        )

    def print(self) -> None:
        """Print the component's configuration."""
        print(f"Component: {self.__class__.__name__}")
        pass
