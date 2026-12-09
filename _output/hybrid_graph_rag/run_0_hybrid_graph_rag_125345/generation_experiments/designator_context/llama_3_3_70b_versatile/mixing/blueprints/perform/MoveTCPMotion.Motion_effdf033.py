# Node: MoveTCPMotion.Motion
# ID: MoveTCPMotion.Motion_effdf033
# Score: 0.7701405605451632
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        target: Pose
        """
        Target pose to which the TCP should be moved
        """
        arm: str
        """
        Arm with the TCP that should be moved to the target
        """

    {:METHOD:MoveTCPMotion.Motion.perform_effdf033}