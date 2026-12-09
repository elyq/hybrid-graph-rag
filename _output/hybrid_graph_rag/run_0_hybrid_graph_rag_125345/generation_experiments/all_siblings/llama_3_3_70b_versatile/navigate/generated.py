# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: All
# Valid: True

class NavigateAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Target location to which the robot should navigate
        """
        target_pose: Pose
        """
        Target pose of the robot at the target location
        """
        @with_tree
        def perform(self) -> None:
            NavigateMotion(target=self.target_location).resolve().perform()
        def to_sql(self):
            return ORMNavigateAction(self.target_location)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_locations: List[Pose], resolver=None):
        super().__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        return self.Action(self.target_locations[0], self.target_locations[0])

    def __iter__(self):
        for target in self.target_locations:
            yield self.Action(target, target)