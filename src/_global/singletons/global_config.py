"""
Global Configuration Management

Singleton pattern to store and access application-wide settings including:
- CLI arguments (model, run name, limits, etc.)
- Pipeline-specific configurations
- Component-specific configurations

Uses WithKey interface for hierarchical config access.
"""

from typing import Any, Dict, Optional, TYPE_CHECKING
from threading import Lock

from src._global.base_classes.config import BaseConfig
from src._global.mixins.casting import WithKey


class GlobalConfig(WithKey):
    """
    Singleton class to hold global configuration settings.

    Stores CLI arguments and provides hierarchical access to
    pipeline and component-specific configs via WithKey interface.

    Usage:
        config = GlobalConfig.get_instance()
        config.set("pipeline", "hybrid_graph_rag")
        config.set("ad_limit", 5)

        pipeline_config = config.get_config("pipeline_config")
    """

    _instance: Optional["GlobalConfig"] = None
    _lock: Lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        # Only initialize once
        if not hasattr(self, "_initialized"):
            self._settings: Dict[str, Any] = {}
            self._configs: Dict[str, "BaseConfig"] = {}
            self._initialized = True

    @classmethod
    def get_instance(cls) -> "GlobalConfig":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls):
        """Reset singleton (useful for testing)."""
        with cls._lock:
            cls._instance = None

    # --------------------------------------------------------------------------
    # Main Arguments Storage

    def set(self, key: str, value: Any):
        """Set a configuration setting."""
        self._settings[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration setting."""
        return self._settings.get(key, default)

    def set_all(self, settings: Dict[str, Any]):
        """Bulk set multiple settings."""
        self._settings.update(settings)

    def get_all(self) -> Dict[str, Any]:
        """Get all settings."""
        return self._settings.copy()

    # --- Hierarchical Config Management ---

    def register_config(self, config: "BaseConfig"):
        """Register a pipeline or component-specific config."""
        key = config.dictkey()
        self._configs[key] = config

    def get_config(self, key: str) -> Optional["BaseConfig"]:
        """Retrieve a registered config by its dictionary key."""
        return self._configs.get(key)

    # --------------------------------------------------------------------------
    # WithKey Interface

    @staticmethod
    def dictkey() -> str:
        return "global"

    @staticmethod
    def plural_key() -> str:
        raise NotImplementedError("GlobalConfig does not have a plural_key!")

    # --------------------------------------------------------------------------
    # Convenience Accessors

    @property
    def pipeline(self) -> Optional[str]:
        """Get selected pipeline."""
        return self.get("pipeline")

    @property
    def model(self) -> Optional[str]:
        """Get selected model."""
        return self.get("model")

    @property
    def run_name(self) -> Optional[str]:
        """Get custom run name."""
        return self.get("run_name")

    @property
    def ad_limit(self) -> Optional[int]:
        """Get action designator limit."""
        return self.get("ad_limit")

    @property
    def run_id(self) -> Optional[str]:
        """Get current run ID."""
        return self.get("run_id")

    @property
    def output_base_dir(self) -> Optional[str]:
        """Get base output directory for current run."""
        return self.get("output_base_dir")

    @property
    def model(self) -> Optional[str]:
        """Get selected llm model for generation."""
        return self.get("model")
