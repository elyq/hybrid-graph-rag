"""
Convenience mixins for common functionality, such as associating keys or Paths
with classes directly providing a standardized interface.
"""

from .casting import WithKey, FromStr, WithFields
from .pathing import WithPath

__all__ = ["WithKey", "FromStr", "WithFields", "WithPath"]
