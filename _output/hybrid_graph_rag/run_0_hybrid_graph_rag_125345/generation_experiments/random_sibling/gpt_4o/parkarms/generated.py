# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: NavigateAction
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Location to which the robot should be navigated
        """
        left_arm_position: JointConfiguration
        """
        Desired position for the robot's left arm
        """
        right_arm_position: JointConfiguration
        """
        Desired position for the robot's right arm
        """

        @with_tree
        def perform(self) -> None:
            ParkArmsMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction()

        def insert(self, session, *args, **kwargs) -> ORMParkArmsAction:
            # initialize arm positions
            left_arm_position = ArmPosition(*self.left_arm_position_as_list())
            right_arm_position = ArmPosition(*self.right_arm_position_as_list())

            # add those to the database and get the primary keys
            session.add(left_arm_position)
            session.add(right_arm_position)
            session.commit()

            # create the park arms action orm object
            action = super().insert(session)

            # set foreign keys
            action.left_arm_position = left_arm_position.id
            action.right_arm_position = right_arm_position.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, arm_positions: List[Pose], resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arm_positions: List[Pose] = arm_positions

    def ground(self) -> Action:
        return self.Action(self.arm_positions[0])