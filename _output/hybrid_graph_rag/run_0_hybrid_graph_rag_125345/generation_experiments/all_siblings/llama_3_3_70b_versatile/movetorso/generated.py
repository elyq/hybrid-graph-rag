# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Location to which the torso should be moved
        """
        target_height: float
        """
        Target height of the torso
        """
        @with_tree
        def perform(self) -> None:
            MoveTorsoMotion(torso=self.target_location).resolve().perform()
        def to_sql(self) -> Base:
            return ORMMoveTorsoAction(self.target_location, self.target_height)
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_locations: List[Pose], resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        return self.Action(self.target_locations[0], 0.0)

    def __iter__(self):
        pass