class TransportAction(ActionDesignatorDescription):
    """
    Transports an object from one location to another.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported
        """
        source_location: Pose
        """
        Location where the object is initially located
        """
        target_location: Pose
        """
        Location where the object should be transported to
        """
        arm: str
        """
        Arm that should be used for transportation
        """

        @with_tree
        def perform(self) -> None:
            # Pick up the object at the source location
            PickUpAction(
                self.object_designator, [self.arm], ["left", "right"]
            ).ground().perform()
            # Navigate to the target location
            NavigateAction([self.target_location]).ground().perform()
            # Place the object at the target location
            PlaceAction(
                self.object_designator, [self.target_location], [self.arm]
            ).ground().perform()

        def to_sql(self) -> ORMTransportAction:
            return ORMTransportAction(self.arm)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting transport action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        source_locations: List[Pose],
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        """
        Initialize the TransportAction with object designators, source and target locations, and arms.

        :param object_designator_description: Object designator for the object to be transported.
        :param source_locations: List of possible source locations.
        :param target_locations: List of possible target locations.
        :param arms: List of possible arms that could be used.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.source_locations: List[Pose] = source_locations
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(
            obj_desig, self.source_locations[0], self.target_locations[0], self.arms[0]
        )

    def __iter__(self):
        """
        Iterates over all possible combinations of object designators, source locations, target locations, and arms.

        :return: A performable designator with a combination of parameters.
        """
        for (
            obj_desig,
            source_location,
            target_location,
            arm,
        ) in itertools.product(
            iter(self.object_designator_description),
            self.source_locations,
            self.target_locations,
            self.arms,
        ):
            yield self.Action(obj_desig, source_location, target_location, arm)