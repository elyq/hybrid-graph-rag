# Node: WorldStateDetectingMotion.Motion
# ID: WorldStateDetectingMotion.Motion_effdf033
# Score: 0.8746213912963867
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        object_type: str
        """
        Object type that should be detected
        """

    {:METHOD:WorldStateDetectingMotion.Motion.perform_effdf033}