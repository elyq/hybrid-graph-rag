from abc import ABC


class Arguments(ABC):
    """
    Abstract base class for handling arguments.

    To be inherited by specific argument classes across all modules.
    """

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs

    def get_args(self):
        return self.args

    def get_kwargs(self):
        return self.kwargs

    def parse(self):
        raise NotImplementedError("Subclasses should implement this method")
