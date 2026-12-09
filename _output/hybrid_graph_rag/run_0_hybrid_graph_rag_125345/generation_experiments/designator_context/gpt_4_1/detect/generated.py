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
        Location at which the detection should be performed
        """
        detection_type: str
        """
        The type of detection to perform (e.g., 'object', 'feature', 'person')
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            WorldStateDetectingMotion(object_type=self.detection_type).resolve().perform()

        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction(self.object_designator)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_at_execution:
                od = self.object_at_execution.insert(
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
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        target_location: Pose,
        detection_type: str,
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.target_location = target_location
        self.detection_type = detection_type

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(
            object_designator=obj_desig,
            target_location=self.target_location,
            detection_type=self.detection_type,
        )