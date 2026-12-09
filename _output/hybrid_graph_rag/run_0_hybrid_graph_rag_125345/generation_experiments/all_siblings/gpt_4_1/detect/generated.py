# pylint: skip-file
# type: ignore

# Generated: DetectAction
# Exemplar: All
# Valid: True

class DetectAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be detected
        """
        target_location: Pose
        """
        Location at which the object should be detected
        """

        @with_tree
        def perform(self) -> None:
            DetectMotion(
                object_designator=self.object_designator,
                target=self.target_location,
                detector=None,
            ).resolve().perform()

        def to_sql(self):
            return ORMDetectAction(self.object_designator)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_locations: List[Pose],
        resolver=None,
    ):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.target_locations[0])

    def __iter__(self):
        for target_location in self.target_locations:
            obj_desig = (
                self.object_designator_description
                if isinstance(
                    self.object_designator_description, ObjectDesignatorDescription.Object
                )
                else self.object_designator_description.resolve()
            )
            yield self.Action(obj_desig, target_location)