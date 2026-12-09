# Generated skeleton for SetGripperAction
# Method: Blueprint-based (no LLM)

class SetGripperAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: ObjectDesignatorDescription, arms: List[str], grasps: List[str], resolver=None):
        ...
    def __iter__(self):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        
        Object designator describing the object that should be cut.
        
        """
        arm: str
        """
        
        The arm that should be used for cutting.
        
        """
        grasp: str
        """
        
        The grasp that should be used for cutting. For example, 'left' or 'right'.
        
        """
        slice_thickness: float
        """
        
        The upper bound thickness of the slices.
        
        """
        tool: str
        """
        
        The tool to cut with.
        
        """
        technique: str
        """
        
        Technique used to cut the object.
        
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, repr=False)
        """
        
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> ORMSetGripperAction:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            ...

