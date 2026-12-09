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
        arm: str
        """
        Arm that should be used for detection
        """
        target_location: Pose
        """
        Target Location where the object should be detected
        """
        @with_tree
        def perform(self) -> None:
            DetectMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.target_location,
            ).resolve().perform()
        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction()
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator_description: ObjectDesignatorDescription, arms: List[str], resolver=None):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description, self.arms[0], Pose())

    def __iter__(self):
        # implement iteration logic here
        pass