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
        Target pose in the world to which the robot should navigate
        """
        orientation: Optional[float] = None
        """
        Optional orientation (yaw in radians) the robot should have at the target location
        """
        navigation_mode: Optional[str] = None
        """
        Optional navigation mode to use (e.g., 'default', 'safe', 'fast')
        """

        @with_tree
        def perform(self) -> None:
            NavigateMotion(targets=[self.target_location]).resolve().perform()

        def to_sql(self):
            return ORMNavigateAction(self.target_location)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting navigation action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        target_locations: List[Pose],
        resolver=None,
    ):
        super(NavigateAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        return self.Action(self.target_locations[0])

    def __iter__(self):
        return iter(self.target_locations)