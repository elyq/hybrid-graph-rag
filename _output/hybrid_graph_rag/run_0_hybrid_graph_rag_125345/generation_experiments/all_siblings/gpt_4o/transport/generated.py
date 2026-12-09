# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: All
# Valid: True

class TransportAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported.
        """
        start_location: Pose
        """
        Pose in the world from which the object should be transported.
        """
        target_location: Pose
        """
        Pose in the world to which the object should be transported.
        """
        arm: str
        """
        The arm that should be used for transporting the object.
        """
        transport_method: str
        """
        The method or technique used for transporting the object.
        """
        
        @with_tree
        def perform(self) -> None:
            TransportMotion(
                object=self.object_designator,
                source=self.start_location,
                destination=self.target_location,
                arm=self.arm
            ).resolve().perform()

        def to_sql(self) -> ORMTransportAction:
            return ORMTransportAction(self.start_location, self.target_location)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting transport action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(
            self.object_designator_description.resolve(),
            self.target_locations[0],
            self.arms[0],
            "default_transport_method"
        )

    def __iter__(self):
        ...