# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: MoveTorsoAction
# Valid: True

class PickUpAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_id: str
        """
        ID of the object to pick up
        """
        object_type: str
        """
        Type of the object to pick up
        """
        grip_type: str
        """
        Type of grip to use for picking up the object
        """
        target_position: float
        """
        Target position of the end effector for picking up the object
        """
        orientation: float
        """
        Target orientation of the end effector for picking up the object
        """
        @with_tree
        def perform(self) -> None:
            GripObjectMotion(self.object_id).resolve().perform()
        def to_sql(self):
            return ORMPickUpAction(self.object_id)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_id: str, resolver=None):
        super().__init__(resolver)
        self.object_id: str = object_id

    def ground(self) -> Action:
        return self.Action(self.object_id, "object_type", "grip_type", 0.0, 0.0)

    def __iter__(self):
        yield self.ground()