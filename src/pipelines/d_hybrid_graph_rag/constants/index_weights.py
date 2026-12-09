from typing import Dict
from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy
from src._global.mixins.casting import WithKey


class ModalityWeights(WithKey):
    """
    Weight keys for different modalities in hybrid retrieval.

    Allows analysis of contributions from code embeddings, text embeddings,
    and fulltext (TF-IDF) search.

    Any descriptions are considered part of text embeddings.
    """

    CODE = "code_weight"
    TEXT = "text_weight"
    FULLTEXT = "fulltext_weight"

    @staticmethod
    def normalize(
        weights: Dict["ModalityWeights", float],
    ) -> Dict["ModalityWeights", float]:
        """
        Normalize weight configuration so weights sum to 1.0.
        """
        total = sum(weights.values())
        if total == 0:
            raise ValueError(
                "*Cannot normalize weights: sum of 'DBIndexWeights' == 0.*"
            )

        return {k: v / total for k, v in weights.items()}

    @staticmethod
    def sum(
        weights: Dict["ModalityWeights", float],
        code_sim: float,
        text_sim: float,
        fulltext_sim: float,
    ) -> float:
        """
        Compute weighted sum of similarity scores.
        """
        return (
            weights[ModalityWeights.CODE] * code_sim
            + weights[ModalityWeights.TEXT] * text_sim
            + weights[ModalityWeights.FULLTEXT] * fulltext_sim
        )

    @classmethod
    def dictkey(cls) -> str:
        return "weight"

    @classmethod
    def plural_key(cls) -> str:
        return "weights"

    @classmethod
    def querykey(cls) -> str:
        return "weight_config"

    @classmethod
    def def_from(cls, strat: QueryStrategy) -> Dict["ModalityWeights", float]:
        """
        Get default weight configuration from given query strategy.

        Returns:
            Dictionary mapping WeightKey values to float weights.
            For non-hybrid strategies, returns single-modality weights.
        """

        match strat:
            case QueryStrategy.CODE_SIMILARITY:
                return {
                    ModalityWeights.CODE: 1.0,
                    ModalityWeights.TEXT: 0.0,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            case QueryStrategy.TEXT_SIMILARITY:
                return {
                    ModalityWeights.CODE: 0.0,
                    ModalityWeights.TEXT: 1.0,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            case QueryStrategy.DESCRIPTION_SIMILARITY:
                return {
                    ModalityWeights.CODE: 0.0,
                    ModalityWeights.TEXT: 1.0,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            case QueryStrategy.KEYWORDS_FILTER:
                return {
                    ModalityWeights.CODE: 0.0,
                    ModalityWeights.TEXT: 0.0,
                    ModalityWeights.FULLTEXT: 1.0,
                }

            # Heterogeneous strategies - dense embeddings (code + text), no fulltext
            case QueryStrategy.HETEROGENEOUS:
                return {
                    ModalityWeights.CODE: 0.5,
                    ModalityWeights.TEXT: 0.5,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            case QueryStrategy.HETEROGENEOUS_CODE_HEAVY:
                return {
                    ModalityWeights.CODE: 0.75,
                    ModalityWeights.TEXT: 0.25,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            case QueryStrategy.HETEROGENEOUS_TEXT_HEAVY:
                return {
                    ModalityWeights.CODE: 0.25,
                    ModalityWeights.TEXT: 0.75,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            # True hybrid strategies - dense + fulltext (TF-IDF)
            case QueryStrategy.HYBRID_CODE:
                return {
                    ModalityWeights.CODE: 0.7,
                    ModalityWeights.TEXT: 0.0,
                    ModalityWeights.FULLTEXT: 0.3,  # Lucene TF-IDF
                }

            case QueryStrategy.HYBRID_TEXT:
                return {
                    ModalityWeights.CODE: 0.0,
                    ModalityWeights.TEXT: 0.7,
                    ModalityWeights.FULLTEXT: 0.3,  # Lucene TF-IDF
                }

            case QueryStrategy.HYBRID_HETEROGENEOUS:
                return {
                    ModalityWeights.CODE: 0.35,
                    ModalityWeights.TEXT: 0.35,
                    ModalityWeights.FULLTEXT: 0.3,  # All three combined
                }

            # Two-step strategies
            case QueryStrategy.CODE_VIA_DESCRIPTION:
                return {
                    ModalityWeights.CODE: 1.0,  # Final scoring is pure code similarity
                    ModalityWeights.TEXT: 0.0,
                    ModalityWeights.FULLTEXT: 0.0,
                }

            case _:
                return {
                    ModalityWeights.CODE: 0.5,
                    ModalityWeights.TEXT: 0.5,
                    ModalityWeights.FULLTEXT: 0.0,  # Excluded
                }
