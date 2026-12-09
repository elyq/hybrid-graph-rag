"""
Generation Experiment: Long Context (S2)

Use an 'Framework API Enumerator' to extract exhaustive lists of available
classes/functions from knowledge graph for use as explicit constraints in generation prompts.

All API lists are extracted from the knowledge graph at runtime.
"""

from typing import List
from functools import lru_cache
from neo4j import Driver
import logging

logger = logging.getLogger(__name__)


class PyCRMA_API_Provider:
    """Extracts and caches framework API lists from knowledge graph."""

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database

    @lru_cache(maxsize=1)
    def list_motion_classes(self) -> List[str]:
        """
        Get exhaustive list of Motion designator classes.

        Returns: Sorted list of all classes inheriting from MotionDesignatorDescription
        """

        cypher = """
        MATCH (parent:CLASS {name: 'MotionDesignatorDescription'})
              <-[:INHERITS_FROM]-(motion:CLASS)
        WHERE motion.type = 'class'
        RETURN motion.name AS name
        ORDER BY name
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher)
            classes = [record["name"] for record in result]

        if not classes:
            logger.warning("No Motion classes found in graph! Check graph structure.")
        else:
            logger.info(f"Loaded {len(classes)} Motion classes from graph")

        return classes

    @lru_cache(maxsize=1)
    def list_orm_classes(self) -> List[str]:
        """
        Get exhaustive list of ORM Action classes.

        Returns: Sorted list of all ORM*Action classes (with ORM prefix added)
        """

        cypher = """
        MATCH (orm:CLASS)
        WHERE orm.file_path CONTAINS 'orm/action_designator.py'
          AND orm.name ENDS WITH 'Action'
          AND orm.name <> 'Action'
        RETURN orm.name AS name
        ORDER BY name
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher)
            # Add 'ORM' prefix to match import alias pattern
            classes = [f"ORM{record['name']}" for record in result]

        if not classes:
            logger.warning(
                "No ORM Action classes found in graph! Check graph structure."
            )
        else:
            logger.info(f"Loaded {len(classes)} ORM Action classes from graph")

        return classes

    def format_for_prompt(self, category: str = "motion") -> str:
        """
        Format API list for inclusion in generation prompts.

        Args:
            category: "motion", "orm", or "utilities"

        Returns: Formatted string for prompt template
        """
        if category == "motion":
            classes = self.list_motion_classes()
            if not classes:
                return "(!)  WARNING: No Motion classes found in graph!"

            return f"""
=== AVAILABLE MOTION CLASSES (EXHAUSTIVE) ===

PyCRAM provides EXACTLY these {len(classes)} Motion designator classes:
{', '.join(classes)}

ONLY use Motion classes from this list.
"""
        elif category == "orm":
            classes = self.list_orm_classes()
            if not classes:
                return "(!)  WARNING: No ORM Action classes found in graph!"

            return f"""

=== AVAILABLE ORM ACTION CLASSES (EXHAUSTIVE) ===
PyCRAM provides EXACTLY these {len(classes)} ORM classes:
{', '.join(classes)}

ONLY use ORM classes from this list.
"""
        else:
            raise ValueError(f"Unknown category: {category}")

    def ensure_non_empty_queries(self) -> bool:
        """
        Validate that all queries return non-empty results.

        Should be called before each experiment run.

        Returns: True if all queries succeed, False otherwise
        """
        motion_classes = self.list_motion_classes()
        orm_classes = self.list_orm_classes()

        success = True

        if not motion_classes:
            logger.error(" Motion class query returned empty!")
            success = False
        else:
            logger.info(f" Motion classes: {len(motion_classes)}")

        if not orm_classes:
            logger.error(" ORM class query returned empty!")
            success = False
        else:
            logger.info(f" ORM classes: {len(orm_classes)}")

        return success
