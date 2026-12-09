# Node: MoveGripperMotion.Motion
# ID: MoveGripperMotion.Motion_effdf033
# Score: 0.6734217553817565
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        motion: str
        """
        Motion that should be performed, either 'open' or 'close'
        """
        gripper: str
        """
        Name of the gripper that should be moved
        """

    {:METHOD:MoveGripperMotion.Motion.perform_effdf033}