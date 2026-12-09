# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: SetGripperAction
# Valid: True

class NavigateAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: str
        """
        The location to which the robot should navigate
        """
        navigation_mode: str
        """
        The mode or strategy to use for navigation
        """

        @with_tree
        def perform(self) -> None:
            NavigateMotion(
                robot=self.robot, target=self.target_location
            ).resolve().perform()

        def to_sql(self) -> Base:
            return ORMNavigateAction(self.target_location, self.navigation_mode)

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_location: str, navigation_mode: str, resolver=None):
        super(NavigateAction, self).__init__(resolver)
        self.target_location: str = target_location
        self.navigation_mode: str = navigation_mode

    def ground(self) -> Action:
        return self.Action(self.target_location, self.navigation_mode)

    def __iter__(self):
        yield self