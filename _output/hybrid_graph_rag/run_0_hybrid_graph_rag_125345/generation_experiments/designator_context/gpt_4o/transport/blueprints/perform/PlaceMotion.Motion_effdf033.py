# Node: PlaceMotion.Motion
# ID: PlaceMotion.Motion_effdf033
# Score: 0.7911619890098882
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        object: ObjectDesignatorDescription.Object
        """
        Object designator of the object to be placed
        """
        target: Pose
        """
        Pose at which the object should be placed
        """
        arm: str
        """
        Arm that is currently holding the object
        """

    {:METHOD:PlaceMotion.Motion.perform_effdf033}