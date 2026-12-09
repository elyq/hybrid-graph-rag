# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: ParkArmsAction
# Valid: True

class OpenAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        door: Doors
        gripper: Grippers
        valve: Valves
        """
        
        Entry from the enum for which arm should be parked
        
        """
        @with_tree
        def perform(self) -> None:
            # Create the keyword arguments
            kwargs = {}

            # Add open left gripper if wanted
            if self.gripper in [Grippers.LEFT, Grippers.BOTH]:
                kwargs["left_gripper_config"] = "open"

            # Add open right gripper if wanted
            if self.gripper in [Grippers.RIGHT, Grippers.BOTH]:
                kwargs["right_gripper_config"] = "open"

            MoveGripperJointsMotion(**kwargs).resolve().perform()
        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.gripper.name, action_type="open")
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            action.status = "open"
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[Arms], resolver=None):
        super().__init__(resolver)
        self.arms: List[Arms] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], Doors.FRONT, Grippers.BOTH, Valves.OFF)