# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: MoveTorsoAction
# Valid: True

class TransportAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        position: float
        destination: str
        """
        Target location for the transport action
        """
        payload: str
        """
        Payload to be transported
        """
        speed: float
        """
        Speed at which the transport action should be performed
        """
        @with_tree
        def perform(self) -> None:
            # NOTE: The original perform method referenced self.grip and robot_description.gripper_joint.
            # These have been removed as they were not defined in the provided code snippets.
            pass
        def to_sql(self):
            return ORMTransportAction(self.destination)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            transport = super().insert(session)
            session.add(transport)
            session.commit()
            return transport

    def __init__(self, locations: List[str], resolver=None):
        super().__init__(resolver)
        self.locations: List[str] = locations

    def ground(self) -> Action:
        return self.Action(0.0, self.locations[0], "", 0.0)

    def __iter__(self):
        # NOTE: The original __iter__ method was not provided in the code snippets.
        # This is a placeholder and may need to be modified based on the actual requirements.
        pass