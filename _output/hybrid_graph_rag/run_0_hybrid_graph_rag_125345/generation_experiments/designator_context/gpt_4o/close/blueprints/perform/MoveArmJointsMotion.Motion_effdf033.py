# Node: MoveArmJointsMotion.Motion
# ID: MoveArmJointsMotion.Motion_effdf033
# Score: 0.7943017746053977
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        left_arm_poses: Dict[str, float]
        """
        Target positions for the left arm joints
        """
        right_arm_poses: Dict[str, float]
        """
        Target positions for the right arm joints
        """

    {:METHOD:MoveArmJointsMotion.Motion.perform_effdf033}