# Generated skeleton for NavigateAction
# Method: Blueprint-based (no LLM)
# Derived from: MoveTorsoAction (ref_idx=0)
# Structure preserved, implementations stripped to '...'

class NavigateAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        position: float
        """
        Target position of the torso joint
        """

    @with_tree
    def perform(self) -> None:
        ...
    def to_sql(self):
    def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
    def __init__(self, positions: List[float], resolver=None):
        ...
    def ground(self) -> Action:
    def __iter__(self):