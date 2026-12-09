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
        Object designator describing the object that should be detected.
        """
        sensor: str
        """
        The sensor that should be used for detection.
        """
        
        @with_tree
        def perform(self) -> None:
            DetectMotion(
                target=self.object_designator, sensor=self.sensor
            ).resolve().perform()

        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction(self.sensor, self.object_designator)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting detect action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_locations: List[Pose],
        sensors: List[str],
        resolver=None,
    ):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.sensors: List[str] = sensors

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.sensors[0])

    def __iter__(self):
        ...