# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: All
# Valid: True

class PlaceAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed.
        """
        arm: str
        """
        The arm that should be used for placing the object.
        """
        target_location: Pose
        """
        Target location where the object should be placed.
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            PlaceMotion(
                object_designator=self.object_designator,
                arm=self.arm,
                target_location=self.target_location
            ).resolve().perform()

        def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(self.arm, self.target_location)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting place action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        target_locations: List[Pose],
        resolver=None,
    ):
        super(PlaceAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], self.target_locations[0])

    def __iter__(self):
        ...