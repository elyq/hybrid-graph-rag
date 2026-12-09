# Node: ClosingMotion.Motion
# ID: ClosingMotion.Motion_effdf033
# Score: 0.6613339793829723
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        object_part: ObjectPart.Object
        """
        Object designator for the drawer handle
        """
        arm: str
        """
        Arm that should be used
        """

    {:METHOD:ClosingMotion.Motion.perform_effdf033}