# Generated skeleton for TransportAction
# Method: Blueprint-based (no LLM)

class TransportAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], arms: List[str], grasps: List[str], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        
        Object designator describing the object that should be picked up
        
        """
        arm: str
        """
        
        The arm that should be used for pick up
        
        """
        grasp: str
        """
        
        The grasp that should be used. For example, 'left' or 'right'
        
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> ORMTransportAction:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            ...

