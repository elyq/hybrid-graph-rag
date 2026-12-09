from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


def serialize_value(value: Any) -> Any:
    """
    Recursively serialize a value for JSON output.

    Handles:
    - Dataclasses with to_dict() method
    - Enums -> .value
    - Path objects -> str
    - Lists/dicts -> recursive serialization
    - Primitives -> as-is
    """
    if value is None:
        return None

    if hasattr(value, "to_dict"):
        return value.to_dict()

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, list):
        return [serialize_value(item) for item in value]

    if isinstance(value, dict):
        return {k: serialize_value(v) for k, v in value.items()}

    # Primitives (str, int, float, bool)
    return value


def dataclass_to_dict(obj: Any, exclude: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Convert a dataclass to a dictionary, handling nested objects.

    Args:
        obj: A dataclass instance
        exclude: Field names to exclude from output

    Returns:
        Dictionary representation suitable for JSON serialization
    """
    if not is_dataclass(obj):
        raise TypeError(f"Expected dataclass, got {type(obj)}")

    exclude = exclude or []
    result = {}

    for f in fields(obj):
        if f.name in exclude:
            continue
        value = getattr(obj, f.name)
        result[f.name] = serialize_value(value)

    return result


class Serializable:
    """
    Mixin that provides automatic to_dict() for dataclasses.

    Usage:
        @dataclass
        class MyClass(SerializableMixin):
            name: str
            score: float

        obj = MyClass(name="test", score=0.5)
        obj.to_dict()  # {"name": "test", "score": 0.5}
    """

    def to_dict(self) -> Dict[str, Any]:
        """Convert this dataclass to a dictionary."""
        return dataclass_to_dict(self)
