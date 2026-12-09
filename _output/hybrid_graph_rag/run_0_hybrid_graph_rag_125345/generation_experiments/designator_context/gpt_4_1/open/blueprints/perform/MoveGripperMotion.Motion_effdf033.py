# Node: MoveGripperMotion.Motion
# ID: MoveGripperMotion.Motion_effdf033
# Score: 0.759382053132643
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