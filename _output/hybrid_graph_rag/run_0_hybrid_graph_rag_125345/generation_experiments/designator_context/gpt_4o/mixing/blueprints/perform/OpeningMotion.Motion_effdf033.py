# Node: OpeningMotion.Motion
# ID: OpeningMotion.Motion_effdf033
# Score: 0.7698887090804745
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

    {:METHOD:OpeningMotion.Motion.perform_effdf033}