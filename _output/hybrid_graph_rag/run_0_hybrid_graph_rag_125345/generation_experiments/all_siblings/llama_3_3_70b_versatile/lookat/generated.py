# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: All
# Valid: True

class LookAtAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be looked at
        """
        target_location: Pose
        """
        Target Location to which the robot should look
        """
        arm: str
        """
        Arm that should be used for looking
        """
        @with_tree
        def perform(self) -> None:
            LookAtMotion(
                target=self.target_location,
            ).resolve().perform()
        def to_sql(self):
            return ORMLookAtAction(self.target_location)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_locations: List[Pose], arms: List[str], resolver=None):
        super(LookAtAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.target_locations[0], self.arms[0])

    def __iter__(self):
        pass