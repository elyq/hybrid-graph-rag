from enum import Enum


class FieldKey(Enum):
    """
    Unified field names for nodes (replaces NodeKey).
    Uses consistent naming: always 'content' instead of 'code' or 'documentation'.

    Not completly exhaustive, nor fully consistent.
    Main function 'was' consistent renaming during refactoring.
    """

    ID = "id"
    TITLE = "title"
    NAME = "name"
    QUALIFIED_NAME = "qualified_name"  # Fully qualified name with module (e.g., 'src.designators.action_designator.CuttingAction')
    CONTENT = "content"
    DESCRIPTION = "description"
    FILE_PATH = "file_path"
    LINE_RANGE = "line_range"
