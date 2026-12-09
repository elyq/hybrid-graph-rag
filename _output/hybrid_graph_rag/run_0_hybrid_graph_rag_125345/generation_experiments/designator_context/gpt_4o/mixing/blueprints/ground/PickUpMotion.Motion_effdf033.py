# Node: PickUpMotion.Motion
# ID: PickUpMotion.Motion_effdf033
# Score: 0.7207593953629101
# Source: framework

    @dataclasses.dataclass
    class Motion(MotionDesignatorDescription.Motion):
        # cmd: str
        object_desig: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to be picked up
        """
        arm: str
        """
        Arm that should be used for picking up the object
        """
        grasp: str
        """
        From which direction the object should be grasped, e.g. 'left', 'front', etc.
        """

    {:METHOD:PickUpMotion.Motion.perform_effdf033}