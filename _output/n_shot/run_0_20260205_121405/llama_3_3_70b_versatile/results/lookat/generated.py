class LookatAction(ActionDesignatorDescription):
    """
    Makes the robot look at a target location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Target location to look at
        """

        @with_tree
        def perform(self) -> None:
            LookAtMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMLookatAction:
            return ORMLookatAction()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMLookatAction:
            action = super().insert(session)

            position = Position(*self.target_location.position_as_list())
            orientation = Quaternion(*self.target_location.orientation_as_list())
            session.add(position)
            session.add(orientation)
            session.commit()
            action.position = position.id
            action.orientation = orientation.id

            session.add(action)
            session.commit()
            return action

    def __init__(self, target_locations: List[Pose], resolver=None):
        """
        Makes the robot look at a target location.

        :param target_locations: A list of possible target locations for the robot to look at.
        :param resolver: An alternative resolver that creates a performable designator from the list of possible parameter
        """
        super(LookatAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry of possible target locations.

        :return: A performable designator
        """
        return self.Action(self.target_locations[0])