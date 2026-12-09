from typing import Dict


class WithKey:
    """An interface for objects that have an associated dictionary key for a unifying way to access them.

    Exposes methods:
        `dictkey() -> str`
        `plural_key() -> str`

    Note: Does not inherit from ABC to avoid metaclass conflicts with Enum.
    """

    @classmethod
    def dictkey(cls) -> str:
        """Returns the *key-name* associated with this class/type as a means if standardized access."""
        raise NotImplementedError

    @classmethod
    def plural_key(cls) -> str:
        """Returns the plural form of the dictionary key associated with this class/type."""
        raise NotImplementedError

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(key={self.dictkey})"


class FromStr:
    """An interface for objects that can be created from a string representation."""

    @classmethod
    def from_str(cls, value: str) -> "FromStr":
        """Creates an instance of the class from a string representation."""
        raise NotImplementedError


class WithFields:
    """An unifying interface for objects and enums to retrieve variants or attribute names and types."""

    @classmethod
    def get_fields(cls) -> Dict[str, str]:
        """Return a JSON-serializable mapping of dataclass field name -> type (as string)."""
        fields: Dict[str, str] = {}
        for name, f in cls.__dataclass_fields__.items():
            t = f.type
            type_name = getattr(t, "__name__", None) or str(t)
            fields[name] = type_name
        return fields


class WithFlags:
    """An interface for objects that have associated command-line flags for
    every variant or instance."""

    @classmethod
    def flag_map(cls) -> Dict[str, "WithFlags"]:
        """Returns a mapping of command-line flags to enum members or class instances."""
        raise NotImplementedError

    @classmethod
    def get_flags(cls) -> list[str]:
        """Returns a list of all command-line flags for the class/enum."""
        return list(cls.flag_map().keys())
