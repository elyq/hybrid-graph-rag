# Node: DetectingMotion.Motion
# ID: DetectingMotion.Motion_effdf033
# Score: 0.8281240688368658
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        object_type: str
        """
        Type of the object that should be detected
        """

    {:METHOD:DetectingMotion.Motion.perform_effdf033}