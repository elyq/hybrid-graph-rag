# Generated skeleton for MoveTorsoAction
# Method: Blueprint-based (no LLM)

class MoveTorsoAction(ActionDesignatorDescription):
    def __init__(self, arms: List[Arms], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        """
        
        Entry from the enum for which arm should be parked
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> ORMMoveTorsoAction:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            ...

