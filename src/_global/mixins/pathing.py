class WithPath:
    """An interface for objects that have an associated folder location for outputs.
    Used for each experiment type to define where outputs should be stored.

    Exposes method: `path() -> str` (Has no default implementation, must be overridden)
    """

    @classmethod
    def path() -> str:
        """Returns the location associated with this class/type for outputs."""
        pass

    @classmethod
    def __div__(self, other: str) -> str:
        """Overloads the division operator to allow easy path concatenation,
        similar to pathlib.Path."""
        return f"{self.path()}/{other}"
