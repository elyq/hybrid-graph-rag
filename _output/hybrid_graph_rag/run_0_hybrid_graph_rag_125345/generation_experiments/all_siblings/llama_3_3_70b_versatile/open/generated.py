# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: All
# Valid: True

class OpenAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be opened
        """
        arm: str
        """
        Arm that should be used for opening
        """
        grasp: str
        """
        The grasp that should be used for opening. For example, 'left' or 'right'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        position: float
        """
        Target position of the torso joint
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion="open", gripper=self.gripper).resolve().perform()
        def to_sql(self):
            return ORMOpenAction(self.arm)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self, 
        object_designator_description: ObjectDesignatorDescription, 
        arms: List[str], 
        resolver=None
    ):
        super(OpenAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve())

    def __iter__(self):
        pass