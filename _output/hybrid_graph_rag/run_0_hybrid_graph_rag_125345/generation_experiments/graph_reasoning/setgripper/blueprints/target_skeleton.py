# Generated skeleton for SetGripperAction
# Method: Blueprint-based (no LLM)
# Derived from: ParkArmsAction (ref_idx=0)
# Structure preserved, implementations stripped to '...'

class SetGripperAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        """
        Entry from the enum for which arm should be parked
        """

    @with_tree
    def perform(self) -> None:
        ...
    def to_sql(self) -> ORMParkArmsAction:
    def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
    def __init__(self, arms: List[Arms], resolver=None):
        ...
    def ground(self) -> Action: