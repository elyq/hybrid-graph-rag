#! pylint: skip-file
# type: ignore


class PickupAction(ActionDesignatorDescription):
    """
    Picks up an object using a specified arm.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up.
        """
        arm: str
        """
        Arm that should be used for picking up the object.
        """
        grasp: str
        """
        The grasp that should be used for picking up the object.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the pickup action using the specified object, arm, and grasp.
            """
            # Move the arm to the pre-grasp position
            PreGraspMotion(self.object_designator, self.arm, self.grasp).resolve().perform()
            # Execute the grasp
            GraspMotion(self.object_designator, self.arm, self.grasp).resolve().perform()
            # Lift the object
            LiftMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        """
        Initialize the PickupAction with object designators, arms, and grasps.

        :param object_designator_description: Object designator for the object to be picked up.
        :param arms: List of possible arms that could be used.
        :param grasps: List of possible grasps for the pickup action.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(PickupAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameters.

        :return: A performable designator
        """
        return self.Action(
            self.object_designator_description.resolve(),
            self.arms[0],
            self.grasps[0]
        )