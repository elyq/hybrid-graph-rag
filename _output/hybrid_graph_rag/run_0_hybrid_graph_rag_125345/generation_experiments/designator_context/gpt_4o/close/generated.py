# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: All
# Valid: True

class CloseAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        
        Location to which the robot should be navigated
        
        """
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing the container
        """
        
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(gripper=self.arm, motion="close").resolve().perform()

        def to_sql(self) -> ORMCloseAction:
            raise NotImplementedError()

        def insert(self, session, *args, **kwargs) -> ORMCloseAction:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_part: ObjectPart, arm: str, resolver=None):
        super(CloseAction, self).__init__(resolver)
        self.object_part: ObjectPart = object_part
        self.arm: str = arm

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.arms[0])