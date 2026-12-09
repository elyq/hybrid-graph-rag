# Node: MoveMotion.Motion
# ID: MoveMotion.Motion_effdf033
# Score: 0.6776243292640041
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        target: Pose
        """
        Location to which the robot should be moved
        """

    {:METHOD:MoveMotion.Motion.perform_effdf033}