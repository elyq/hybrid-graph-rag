class PickupAction(ActionDesignatorDescription):
    """
    Picks up an object using an arm
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up
        """
        arm: str
        """
        Arm that should be used for picking up the object
        """
        grasp: str
        """
        The grasp that should be used for picking up the object
        """

        @with_tree
        def perform(self) -> None:
            PickUpMotion(
                object_desig=self.object_designator, arm=self.arm, grasp=self.grasp
            ).resolve().perform()

        def to_sql(self) -> ORMPickupAction:
            return ORMPickupAction(self.arm, self.grasp)

        def insert(
            self, session: sqlalchemy.orm.session.Session, **kwargs
        ) -> ORMPickupAction:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        """
        Picks up an object using an arm

        :param object_designator_description: Object designator description or a specified Object designator that should be picked up
        :param arms: A list of possible arms that could be used for picking up
        :param grasps: A list of possible grasps for the picking up action
        :param resolver: An alternative resolver that returns a performable designator for the list of possible parameter
        """
        super(PickupAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], self.grasps[0])

    def __iter__(self):
        """
        Iterates over all possible combinations of arms and grasps

        :return: A performable designator with a combination of arm and grasp
        """
        for arm, grasp in itertools.product(self.arms, self.grasps):
            obj_desig = (
                self.object_designator_description
                if isinstance(
                    self.object_designator_description, ObjectDesignatorDescription.Object
                )
                else self.object_designator_description.resolve()
            )
            yield self.Action(obj_desig, arm, grasp)