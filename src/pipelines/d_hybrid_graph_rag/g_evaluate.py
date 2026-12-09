from pathlib import Path
from src._global.base_classes.evaluator import EvaluationResult, Evaluator


# Not needed here, since every individual components evaluates itself separately.
# The HybridGraph-Pipelne is too complex to one single evaluation step in the end.
# Keeping this for completeness.


class HybridGraphRAGEvalResult(EvaluationResult):
    def __init__(self):
        pass

    def show(self):
        pass

    def to_dict(self) -> dict:
        return {}

    def save(self, path: Path = None) -> None:
        pass


class HybridGraphRAGEvaluator(Evaluator):

    def __init__(self):
        pass

    def run(self) -> HybridGraphRAGEvalResult:
        return HybridGraphRAGEvalResult()
