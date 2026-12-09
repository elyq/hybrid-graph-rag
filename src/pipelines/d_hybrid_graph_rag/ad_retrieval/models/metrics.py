"""Blueprint quality and completeness metrics."""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass
from enum import Enum

from src._global.mixins.serialization import Serializable


class ExpectedBlueprintComponent(Enum):
    """Expected components in a complete ActionDesignator blueprint."""

    ROOT_CLASS = "root_class"
    INIT_METHOD = "__init__"
    GROUND_METHOD = "ground"
    INNER_ACTION_CLASS = "Action"
    PERFORM_METHOD = "perform"
    TO_SQL_METHOD = "to_sql"
    INSERT_METHOD = "insert"


REQUIRED_COMPONENTS = {
    ExpectedBlueprintComponent.ROOT_CLASS,
    ExpectedBlueprintComponent.INNER_ACTION_CLASS,
    ExpectedBlueprintComponent.INIT_METHOD,
    ExpectedBlueprintComponent.GROUND_METHOD,
    ExpectedBlueprintComponent.PERFORM_METHOD,
}

OPTIONAL_COMPONENTS = {
    ExpectedBlueprintComponent.TO_SQL_METHOD,
    ExpectedBlueprintComponent.INSERT_METHOD,
}


@dataclass
class BlueprintQualityMetrics(Serializable):
    """Metrics for evaluating blueprint structural completeness and correctness."""

    has_root_class: bool = False
    has_inner_action_class: bool = False
    has_init_method: bool = False
    has_ground_method: bool = False
    has_perform_method: bool = False
    has_to_sql_method: bool = False
    has_insert_method: bool = False
    required_components_found: int = 0
    required_components_total: int = len(REQUIRED_COMPONENTS)
    optional_components_found: int = 0
    optional_components_total: int = len(OPTIONAL_COMPONENTS)
    completeness_score: float = 0.0
    full_score: float = 0.0
    root_class_name_correct: bool = False
    inner_class_name_correct: bool = False

    def summary(self) -> str:
        checks = [
            (self.has_root_class, "Root class"),
            (self.has_inner_action_class, "Inner Action class"),
            (self.has_init_method, "__init__"),
            (self.has_ground_method, "ground()"),
            (self.has_perform_method, "perform()"),
            (self.has_to_sql_method, "to_sql() [opt]"),
            (self.has_insert_method, "insert() [opt]"),
        ]
        components = [f"{'' if ok else '✗'} {name}" for ok, name in checks]
        return (
            f"Completeness: {self.completeness_score:.0%} "
            f"({self.required_components_found}/{self.required_components_total} required)\n"
            + "\n".join(components)
        )
