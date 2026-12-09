"""
Enums for all supported LLM and embedding models used across the project.
"""

from enum import Enum

from src._global.mixins.casting import WithFlags, WithKey


class ExtractionModel(WithKey, Enum):
    """
    The model used for creating `Concept`-Nodes from all input documents.
    Performs Entity-Relation extraction to augment the graph with central concepts.
    Main function is graph connectivity and conceptual understanding.

    With preference to GROQ models via its dedicated API...
    default model: llama-3.3-70b-versatile
    """

    LLAMA_33_70B = "llama-3.3-70b-versatile"
    LLAMA_4_17B = "meta-llama/llama-4-maverick-17b-128e-instruct"


class EmbeddingModel(WithKey, Enum):
    """
    For `HuggingFace` API:
    Enum for different 'code' embedding models used to embedded PyCRAM source code
    - codebertscore 125M doc (for python): https://github.com/neulab/code-bert-score

    Use with `InferenceClient` from `huggingface_hub` for inference.
    """

    # CODE EMBEDDING MODELS (HuggingFace only)
    CODEBERT_PY = "neulab/codebert-python"

    # TEXT EMBEDDING MODELS (HuggingFace only)
    SENTENCE_MINI = "sentence-transformers/all-MiniLM-L6-v2"  # 384 dims, 6 layers
    SENTENCE_MPNET = (
        "sentence-transformers/all-mpnet-base-v2"  # 768 dims, better quality
    )

    @classmethod
    def dictkey(cls) -> str:
        return "embedding_model"

    def get_dimensions(self) -> int:
        match self:
            case EmbeddingModel.CODEBERT_PY:
                return 768
            case EmbeddingModel.SENTENCE_MINI:
                return 384
            case EmbeddingModel.SENTENCE_MPNET:
                return 768
            case _:
                raise ValueError(f"Unknown embedding model: {self.value}")


class ADGenerationModel(WithKey, WithFlags, Enum):

    GPT_35_TURBO = "gpt-3.5-turbo"
    GPT_4 = "gpt-4"
    GPT_4_TURBO = "gpt-4-turbo"
    GPT_4O = "gpt-4o"
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_41 = "gpt-4.1"
    # o3 - reasoning
    GPT_O3 = "o3"
    # 5 -reasoning
    GPT_5 = "gpt-5"
    GPT_5_NANO = "gpt-5-nano"

    # Groq
    LLAMA_3 = "llama-3.3-70b-versatile"
    OAI_OSS = "openai/gpt-oss-120b"

    @classmethod
    def ablation_set(cls) -> list["ADGenerationModel"]:
        """Standard model set used for ablation studies across all pipelines."""
        return [cls.GPT_41, cls.GPT_4O, cls.LLAMA_3]

    @classmethod
    def resolve_models(
        cls,
        single_flag: str | None,
        multi_flags: list[str] | None,
    ) -> tuple[list["ADGenerationModel"], "ADGenerationModel"]:
        """Resolve CLI model flags to (models_list, default_model).

        Returns:
            (models, default_model) where models is always a list (len >= 1).
        """
        if multi_flags:
            if "all" in multi_flags:
                models = cls.ablation_set()
            else:
                models = [
                    cls.from_flag(m) if m in cls.flag_map() else cls(m)
                    for m in multi_flags
                ]
            return models, models[0]

        model = cls.from_flag(single_flag) if single_flag else cls.LLAMA_3
        return [model], model

    @classmethod
    def flag_map(cls) -> dict[str, "ADGenerationModel"]:
        """
        Get the mapping of command-line flags to ADGenerationModel enum members.
        """
        return {
            "groq": cls.LLAMA_3,
            "l3": cls.LLAMA_3,
            "oss": cls.OAI_OSS,
            "4o": cls.GPT_4O,
            "4o-m": cls.GPT_4O_MINI,
            "4": cls.GPT_4,
            "41": cls.GPT_41,
            "3.5": cls.GPT_35_TURBO,
            "o3": cls.GPT_O3,
            "5": cls.GPT_5,
            "5-n": cls.GPT_5_NANO,
        }

    @classmethod
    def get_flags(cls) -> list[str]:
        """
        Get a list of all command-line flags for the model.
        """
        return list(cls.flag_map().keys())

    @classmethod
    def from_flag(cls, flag: str) -> "ADGenerationModel":
        """
        Get the ADGenerationModel enum member from a command-line flag.
        """
        flag_map = cls.flag_map()
        if flag not in flag_map:
            return cls.LLAMA_3  # Default to Groq model as its cheap for testing

        return flag_map[flag]

    @classmethod
    def dictkey(cls) -> str:
        return "llm_model"

    def is_groq_model(self) -> bool:
        """
        Check if the model is a Groq model.
        """
        groq_models = {
            ADGenerationModel.LLAMA_3,
            ADGenerationModel.OAI_OSS,
        }
        return self in groq_models
