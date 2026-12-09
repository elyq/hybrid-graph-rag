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
        Target location to which the robot should navigate, given as a 6D pose.
        """
        path: List[Pose]
        """
        The path that the robot should follow to reach the target location.
        """
        speed: float
        """
        The speed at which the robot should navigate.
        """

        @with_tree
        def perform(self) -> None:
            NavigateMotion(
                target=self.target_location
            ).resolve().perform()

        def to_sql(self) -> ORMNavigateAction:
            return ORMNavigateAction(self.target_location)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting navigate action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_location: Pose, path: List[Pose], resolver=None):
        super(NavigateAction, self).__init__(resolver)
        self.target_location: Pose = target_location
        self.path: List[Pose] = path

    def ground(self) -> Action:
        return self.Action(self.target_location, self.path, 0.0)

    def __iter__(self):
        ...