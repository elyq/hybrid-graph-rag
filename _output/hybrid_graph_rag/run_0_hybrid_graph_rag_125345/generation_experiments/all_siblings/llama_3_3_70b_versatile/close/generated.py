# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: All
# Valid: True

class CloseAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing the object
        """
        grasp: str
        """
        The grasp that should be used for closing. For example, 'left' or 'right'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.gripper, motion="close"
            ).resolve().perform()
        def to_sql(self):
            return ORMCloseAction(self.arm)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator_description: ObjectPart, arms: List[str], resolver=None):
        super(CloseAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.arms[0], 'grasp', None)

    def __iter__(self):
        yield self