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
        Object designator describing the object that should be transported
        """
        arm: str
        """
        The arm that should be used for transporting
        """
        source_location: Pose
        """
        The source location of the object
        """
        target_location: Pose
        """
        The target location of the object
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        @with_tree
        def perform(self) -> None:
            TransportMotion(
                object_designator=self.object_designator,
                source=self.source_location,
                target=self.target_location,
                arm=self.arm,
            ).resolve().perform()
        def to_sql(self):
            return ORMTransportAction(self.arm, self.source_location, self.target_location)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms
        self.source_locations: List[Pose] = []

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0], self.source_locations[0], self.target_locations[0])

    def __iter__(self):
        pass